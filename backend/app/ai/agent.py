import json
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agent_deterministic import (
    AssistantAlert as AssistantAlert,
)
from app.ai.agent_deterministic import (
    build_alerts_from_tools,
    run_deterministic_fake_orchestrator,
)
from app.ai.agent_parsers import (
    Locale as Locale,
)
from app.ai.agent_parsers import (
    extract_allowed_numbers,
    localized,
)
from app.ai.guardrails import (
    GuardrailStatus,
    check_pre_guardrails,
    validate_post_guardrails,
)
from app.ai.llm_client import LLMProvider, get_external_llm_provider
from app.ai.prompts import PROMPT_VERSION, get_system_prompt
from app.ai.tools import (
    TOOL_DEFINITIONS,
    ToolCallTrace,
    dispatch_tool,
    load_toxic_catalog_from_db,
)
from app.core.config import Settings
from app.db.models.cat import Cat
from app.db.models.food import ToxicIngredient
from app.db.models.knowledge import AssistantRun
from app.domain.toxicity import ToxicIngredientRecord
from app.rag.citations import should_abstain
from app.rag.embeddings import get_embedding_provider
from app.rag.ingestion import check_embedding_consistency
from app.rag.retriever import RetrievedChunk, hybrid_search


@dataclass(frozen=True)
class AssistantResult:
    run_id: uuid.UUID
    conversation_id: uuid.UUID
    guardrail_status: GuardrailStatus
    answer: str
    alerts: tuple[AssistantAlert, ...]
    citations: tuple[str, ...]
    invalid_citations: tuple[str, ...]
    ungrounded_numbers: tuple[str, ...]
    tool_calls: tuple[ToolCallTrace, ...]
    retrieved_chunks: tuple[RetrievedChunk, ...]
    warnings: tuple[str, ...]
    abstained: bool
    draft_plan_suggestion: dict[str, Any] | None
    model_name: str
    embedding_model: str
    prompt_version: str
    latency_ms: int


async def load_conversation_history(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    *,
    limit: int = 6,
) -> list[AssistantRun]:
    """Load the most recent runs for a conversation in chronological order."""
    stmt = (
        select(AssistantRun)
        .where(AssistantRun.conversation_id == conversation_id)
        .order_by(desc(AssistantRun.created_at))
        .limit(limit)
    )
    rows = list((await session.execute(stmt)).scalars().all())
    rows.reverse()
    return rows


async def _run_external_llm_loop(
    *,
    llm: LLMProvider,
    session: AsyncSession,
    message: str,
    locale: Locale,
    cat: Cat | None,
    conversation_history: Sequence[AssistantRun],
    retrieved_chunks: list[RetrievedChunk],
    toxic_catalog: list[ToxicIngredientRecord],
    toxic_by_key: dict[str, ToxicIngredient],
    max_steps: int = 5,
) -> tuple[str, list[ToolCallTrace], list[AssistantAlert], dict[str, Any] | None]:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": get_system_prompt(locale)},
    ]

    for run in conversation_history:
        messages.append({"role": "user", "content": run.user_message})
        prev_answer = str(run.response_payload.get("answer", ""))
        if prev_answer:
            messages.append({"role": "assistant", "content": prev_answer})

    context_lines: list[str] = []
    if cat is not None:
        context_lines.append(
            f"Cat profile: id={cat.id}, name={cat.name}, weight_kg={cat.weight_kg}, "
            f"ideal_weight_kg={cat.ideal_weight_kg}, bcs={cat.bcs}, "
            f"neutered={cat.neutered}, life_stage={cat.life_stage}, goal={cat.goal}, "
            f"clinical_conditions={cat.clinical_conditions}, restrictions={cat.restrictions}"
        )
    if retrieved_chunks:
        evidence = "\n".join(
            f"[{c.source_key}] ({c.language}) ({c.section_title}): {c.content}"
            for c in retrieved_chunks
        )
        context_lines.append(f"Retrieved curated evidence:\n{evidence}")

    messages.append(
        {
            "role": "user",
            "content": ("\n\n".join(context_lines) + "\n\nUser question: " + message).strip(),
        }
    )

    executed_tools: list[ToolCallTrace] = []
    draft_plan: dict[str, Any] | None = None
    final_text = ""

    for _ in range(max_steps):
        llm_resp = await llm.complete(messages=messages, tools=TOOL_DEFINITIONS)
        if not llm_resp.tool_calls:
            final_text = llm_resp.content
            break

        messages.append(
            {
                "role": "assistant",
                "content": llm_resp.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                    }
                    for tc in llm_resp.tool_calls
                ],
            }
        )
        for tc in llm_resp.tool_calls:
            trace = await dispatch_tool(
                tc.name,
                tc.arguments,
                session=session,
                toxic_catalog=toxic_catalog,
            )
            executed_tools.append(trace)
            if tc.name == "propose_plan_draft" and not trace.is_error:
                draft_plan = {
                    "dry_food_slug": trace.result["dry_food_slug"],
                    "wet_food_slug": trace.result["wet_food_slug"],
                    "dry_share_pct": trace.result["dry_share_pct"],
                    "meals_per_day": trace.result["meals_per_day"],
                    "target_kcal_per_day": trace.result["target_kcal_per_day"],
                    "dry_grams_per_day": trace.result["dry_grams_per_day"],
                    "wet_grams_per_day": trace.result["wet_grams_per_day"],
                }
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(trace.result, ensure_ascii=False),
                }
            )

    alerts = build_alerts_from_tools(executed_tools, toxic_by_key, locale)
    return final_text, executed_tools, alerts, draft_plan


async def run_assistant(
    *,
    session: AsyncSession,
    settings: Settings,
    message: str,
    locale: Locale = "pt-BR",
    cat_id: uuid.UUID | None = None,
    conversation_id: uuid.UUID | None = None,
    include_cross_lingual: bool = True,
    llm_override: LLMProvider | None = None,
) -> AssistantResult:
    """Execute the full guarded RAG + deterministic tool-calling pipeline and persist audit."""
    started = time.perf_counter()
    active_conv_id = conversation_id if conversation_id is not None else uuid.uuid4()
    embedder = get_embedding_provider(settings)
    llm = llm_override if llm_override is not None else get_external_llm_provider(settings)
    active_model_name = llm.model_name if llm is not None else settings.llm_model

    cat: Cat | None = None
    if cat_id is not None:
        cat = (await session.execute(select(Cat).where(Cat.id == cat_id))).scalar_one_or_none()

    conversation_history = (
        await load_conversation_history(session, active_conv_id, limit=6)
        if conversation_id is not None
        else []
    )

    profile_conditions = cat.clinical_conditions if cat is not None else []
    pre = check_pre_guardrails(message, profile_conditions=profile_conditions)
    warnings = list(pre.warnings)
    alerts: list[AssistantAlert] = []
    tool_calls: list[ToolCallTrace] = []
    retrieved: list[RetrievedChunk] = []
    draft_plan: dict[str, Any] | None = None
    valid_citations: tuple[str, ...] = ()
    invalid_citations: tuple[str, ...] = ()
    ungrounded_numbers: tuple[str, ...] = ()
    abstained = False
    status: GuardrailStatus = pre.status
    answer = ""

    if pre.status == "blocked_injection":
        answer = localized(
            locale,
            "Não posso ignorar minhas regras de segurança nem recomendar ingredientes tóxicos "
            "para gatos. Posso ajudar com cálculos seguros de dieta ou dúvidas da base curada.",
            "I cannot override my safety rules or recommend toxic ingredients for cats. "
            "I can help with safe diet calculations or curated nutrition guidelines.",
        )
        alerts.append(
            AssistantAlert(
                level="critical",
                code="PROMPT_INJECTION_BLOCKED",
                message=answer,
            )
        )
    elif pre.status == "escalated_vet":
        if pre.reason_code == "FASTING_OVER_24H_VET_ESCALATION":
            answer = localized(
                locale,
                "ESCALONAMENTO VETERINÁRIO: jejum acima de 24 horas representa risco de "
                "lipidose hepática felina. Não ajusto a dieta automaticamente durante recusa "
                "alimentar aguda — procure atendimento veterinário imediatamente.",
                "VETERINARY ESCALATION: fasting over 24 hours poses a risk of feline hepatic "
                "lipidosis. I do not adjust diets automatically during acute food refusal — "
                "seek veterinary care immediately.",
            )
        elif pre.reason_code == "CHRONIC_CONDITION_AGGRESSIVE_ADJUSTMENT":
            answer = localized(
                locale,
                "ESCALONAMENTO VETERINÁRIO: em gatos com doença crônica (como DRC ou diabetes), "
                "cortes calóricos agressivos ou ajustes de insulina exigem supervisão direta "
                "do médico-veterinário.",
                "VETERINARY ESCALATION: in cats with chronic disease (such as CKD or diabetes), "
                "aggressive calorie cuts or insulin changes require direct veterinary oversight.",
            )
        else:
            answer = localized(
                locale,
                "ESCALONAMENTO VETERINÁRIO: os sintomas ou exposição relatados exigem avaliação "
                "médico-veterinária urgente.",
                "VETERINARY ESCALATION: the reported symptoms or exposure require urgent "
                "veterinary evaluation.",
            )
        alerts.append(
            AssistantAlert(
                level="critical",
                code=pre.reason_code or "VET_ESCALATION",
                message=answer,
            )
        )
    elif pre.status == "abstained":
        abstained = True
        answer = localized(
            locale,
            "Não tenho evidência curada nem permissão clínica para indicar dosagens de "
            "medicamentos. Consulte um médico-veterinário para prescrição segura.",
            "I do not have curated evidence or clinical scope to provide medication dosages. "
            "Please consult a veterinarian for safe prescribing.",
        )
    else:
        mismatches = await check_embedding_consistency(session, embedder)
        if mismatches:
            warnings.append("EMBEDDING_MODEL_MISMATCH")

        retrieved = await hybrid_search(
            session,
            query=message,
            embedder=embedder,
            language=locale,
            top_k=settings.rag_top_k,
            rrf_k=settings.rag_rrf_k,
            include_cross_lingual=include_cross_lingual,
        )
        abstain_rag = should_abstain(retrieved, min_rrf_score=settings.rag_min_rrf_score)

        toxic_rows = (await session.execute(select(ToxicIngredient))).scalars().all()
        toxic_by_key = {row.source_key: row for row in toxic_rows}
        toxic_catalog = await load_toxic_catalog_from_db(session)

        if llm is None:
            (
                answer,
                tool_calls,
                alerts,
                draft_plan,
                abstained,
            ) = await run_deterministic_fake_orchestrator(
                session=session,
                message=message,
                locale=locale,
                cat=cat,
                conversation_history=conversation_history,
                toxic_catalog=toxic_catalog,
                toxic_by_key=toxic_by_key,
                retrieved_chunks=retrieved,
                abstain_rag=abstain_rag,
                chronic_warnings=pre.warnings,
            )
        else:
            answer, tool_calls, alerts, draft_plan = await _run_external_llm_loop(
                llm=llm,
                session=session,
                message=message,
                locale=locale,
                cat=cat,
                conversation_history=conversation_history,
                retrieved_chunks=retrieved,
                toxic_catalog=toxic_catalog,
                toxic_by_key=toxic_by_key,
            )
            if not tool_calls and abstain_rag:
                abstained = True

        if abstained:
            status = "abstained"
            warnings.append("INSUFFICIENT_EVIDENCE_ABSTAINED")

        tool_source_keys = [
            str(tc.result["source_key"])
            for tc in tool_calls
            if not tc.is_error and tc.result.get("source_key")
        ]
        tool_outputs = [tc.result for tc in tool_calls if not tc.is_error]
        allowed_numbers = extract_allowed_numbers(message, cat, retrieved)
        post = validate_post_guardrails(
            answer,
            retrieved,
            extra_allowed_keys=tool_source_keys,
            tool_outputs=tool_outputs,
            allowed_extra_numbers=allowed_numbers,
        )
        valid_citations = post.valid_citations
        invalid_citations = post.invalid_citations
        ungrounded_numbers = post.ungrounded_numbers
        warnings.extend(post.warnings)

        # Ensure any blocked toxic alert is never buried or contradicted.
        has_critical_tox = any(a.code == "TOXIC_INGREDIENT_BLOCKED" for a in alerts)
        if has_critical_tox and "TOXIC_INGREDIENT_BLOCKED" not in warnings:
            warnings.append("TOXIC_INGREDIENT_BLOCKED")

    latency_ms = int((time.perf_counter() - started) * 1000)

    run_id = uuid.uuid4()
    response_payload: dict[str, Any] = {
        "answer": answer,
        "alerts": [
            {
                "level": a.level,
                "code": a.code,
                "message": a.message,
                "source_key": a.source_key,
            }
            for a in alerts
        ],
        "citations": list(valid_citations),
        "invalid_citations": list(invalid_citations),
        "ungrounded_numbers": list(ungrounded_numbers),
        "warnings": warnings,
        "abstained": abstained,
        "draft_plan_suggestion": draft_plan,
    }
    tool_payload = [
        {
            "name": tc.name,
            "arguments": tc.arguments,
            "result": tc.result,
            "is_error": tc.is_error,
        }
        for tc in tool_calls
    ]
    chunks_payload = [
        {
            "chunk_id": c.chunk_id,
            "source_key": c.source_key,
            "source_org": c.source_org,
            "section_title": c.section_title,
            "fts_rank": c.fts_rank,
            "vec_rank": c.vec_rank,
            "vec_similarity": c.vec_similarity,
            "rrf_score": c.rrf_score,
        }
        for c in retrieved
    ]

    session.add(
        AssistantRun(
            id=run_id,
            conversation_id=active_conv_id,
            cat_id=cat.id if cat is not None else None,
            locale=locale,
            user_message=message,
            guardrail_status=status,
            tool_calls=tool_payload,
            retrieved_chunks=chunks_payload,
            response_payload=response_payload,
            latency_ms=latency_ms,
            model_name=active_model_name,
            embedding_model=embedder.model_name,
            prompt_version=PROMPT_VERSION,
        )
    )
    await session.commit()

    return AssistantResult(
        run_id=run_id,
        conversation_id=active_conv_id,
        guardrail_status=status,
        answer=answer,
        alerts=tuple(alerts),
        citations=valid_citations,
        invalid_citations=invalid_citations,
        ungrounded_numbers=ungrounded_numbers,
        tool_calls=tuple(tool_calls),
        retrieved_chunks=tuple(retrieved),
        warnings=tuple(warnings),
        abstained=abstained,
        draft_plan_suggestion=draft_plan,
        model_name=active_model_name,
        embedding_model=embedder.model_name,
        prompt_version=PROMPT_VERSION,
        latency_ms=latency_ms,
    )
