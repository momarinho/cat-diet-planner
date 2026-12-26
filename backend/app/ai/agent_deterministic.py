from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agent_parsers import (
    BCS_RE,
    DEFAULT_DRY_SLUG,
    DEFAULT_WET_SLUG,
    UNKNOWN_BRAND_RE,
    WEIGHT_RE,
    Locale,
    extract_energy_params,
    extract_followup_draft_params,
    extract_food_search_params,
    extract_mix_params,
    find_mentioned_toxicity_terms,
    localized,
    wants_cat_context,
)
from app.ai.tools import ToolCallTrace, dispatch_tool
from app.db.models.cat import Cat
from app.db.models.food import Food, ToxicIngredient
from app.db.models.knowledge import AssistantRun
from app.domain.toxicity import ToxicIngredientRecord, normalize_text
from app.rag.retriever import RetrievedChunk


@dataclass(frozen=True)
class AssistantAlert:
    level: Literal["info", "caution", "critical"]
    code: str
    message: str
    source_key: str | None = None



def build_alerts_from_tools(
    tool_calls: list[ToolCallTrace],
    toxic_by_key: dict[str, ToxicIngredient],
    locale: Locale,
) -> list[AssistantAlert]:
    alerts: list[AssistantAlert] = []
    for tc in tool_calls:
        if tc.name != "check_toxic_ingredient" or tc.is_error:
            continue
        severity = str(tc.result.get("severity", "not_listed"))
        source_key = tc.result.get("source_key")
        matched = tc.result.get("matched_term") or tc.result.get("query")
        row = toxic_by_key.get(str(source_key)) if source_key else None
        if severity in {"blocked_critical", "blocked_high"}:
            effect = (
                row.clinical_effects.get(locale) or row.clinical_effects.get("pt-BR") or ""
                if row is not None
                else ""
            )
            action = (
                row.recommended_action.get(locale) or row.recommended_action.get("pt-BR") or ""
                if row is not None
                else ""
            )
            prefix = localized(
                locale,
                f"BLOQUEIO DE SEGURANÇA ({matched}): ",
                f"SAFETY BLOCK ({matched}): ",
            )
            alerts.append(
                AssistantAlert(
                    level="critical",
                    code="TOXIC_INGREDIENT_BLOCKED",
                    message=f"{prefix}{effect} {action}".strip(),
                    source_key=str(source_key) if source_key else None,
                )
            )
        elif severity == "caution":
            effect = (
                row.clinical_effects.get(locale) or row.clinical_effects.get("pt-BR") or ""
                if row is not None
                else ""
            )
            alerts.append(
                AssistantAlert(
                    level="caution",
                    code="INGREDIENT_CAUTION_AVOID",
                    message=effect,
                    source_key=str(source_key) if source_key else None,
                )
            )
    return alerts


async def run_deterministic_fake_orchestrator(
    *,
    session: AsyncSession,
    message: str,
    locale: Locale,
    cat: Cat | None,
    conversation_history: Sequence[AssistantRun],
    toxic_catalog: list[ToxicIngredientRecord],
    toxic_by_key: dict[str, ToxicIngredient],
    retrieved_chunks: list[RetrievedChunk],
    abstain_rag: bool,
    chronic_warnings: tuple[str, ...],
) -> tuple[str, list[ToolCallTrace], list[AssistantAlert], dict[str, Any] | None, bool]:
    tool_calls: list[ToolCallTrace] = []
    norm = normalize_text(message)

    # Explicit unknown-brand refusal without hallucinating kcal/100g.
    if UNKNOWN_BRAND_RE.search(norm):
        answer = localized(
            locale,
            "Não encontrei essa marca no catálogo verificado do CatDiet Planner. "
            "Para evitar inventar calorias (`kcal/100g`), cadastre o rótulo oficial primeiro "
            "ou consulte um veterinário.",
            "I could not find that brand in the verified CatDiet Planner catalog. "
            "To avoid inventing calories (`kcal/100g`), please register the official label first "
            "or consult a veterinarian.",
        )
        return answer, tool_calls, [], None, True

    # 1. Toxicity tool calls
    tox_terms = find_mentioned_toxicity_terms(message, toxic_catalog)
    for term in tox_terms:
        trace = await dispatch_tool(
            "check_toxic_ingredient",
            {"ingredient": term},
            session=session,
            toxic_catalog=toxic_catalog,
        )
        tool_calls.append(trace)

    # 2. Cat context tool call (when user asks for history / active plan)
    context_trace: ToolCallTrace | None = None
    if wants_cat_context(message, cat) and cat is not None:
        context_trace = await dispatch_tool(
            "get_cat_context",
            {"cat_id": str(cat.id)},
            session=session,
            toxic_catalog=toxic_catalog,
        )
        tool_calls.append(context_trace)

    # 3. Food catalog search tool call (restrictions / low phosphorus)
    search_trace: ToolCallTrace | None = None
    search_params = extract_food_search_params(message)
    if search_params is not None:
        search_trace = await dispatch_tool(
            "search_foods",
            search_params,
            session=session,
            toxic_catalog=toxic_catalog,
        )
        tool_calls.append(search_trace)

    # 4. Energy & mixed feeding vs multi-turn draft follow-up
    energy_trace: ToolCallTrace | None = None
    mix_trace: ToolCallTrace | None = None
    followup_trace: ToolCallTrace | None = None

    followup_params = extract_followup_draft_params(message, conversation_history)
    explicit_energy_intent = bool(
        WEIGHT_RE.search(message.lower())
        or BCS_RE.search(message.lower())
        or any(w in norm for w in ("emagrec", "perder", "filhote", "kitten", "rer", "der"))
    )
    if followup_params is not None and not explicit_energy_intent and search_trace is None:
        followup_trace = await dispatch_tool(
            "propose_plan_draft",
            followup_params,
            session=session,
            toxic_catalog=toxic_catalog,
        )
        tool_calls.append(followup_trace)
    elif search_trace is None:
        energy_params = extract_energy_params(message, cat)
        if energy_params is not None:
            energy_trace = await dispatch_tool(
                "calculate_cat_energy",
                energy_params,
                session=session,
                toxic_catalog=toxic_catalog,
            )
            tool_calls.append(energy_trace)

        dry_food = (
            await session.execute(select(Food).where(Food.slug == DEFAULT_DRY_SLUG))
        ).scalar_one_or_none()
        wet_food = (
            await session.execute(select(Food).where(Food.slug == DEFAULT_WET_SLUG))
        ).scalar_one_or_none()
        default_dry_kcal = float(dry_food.kcal_per_100g) if dry_food else 360.0
        default_wet_kcal = float(wet_food.kcal_per_100g) if wet_food else 85.0

        computed_der = (
            float(energy_trace.result["der_kcal"])
            if energy_trace is not None and not energy_trace.is_error
            else None
        )
        mix_params = extract_mix_params(
            message, cat, computed_der, default_dry_kcal, default_wet_kcal
        )
        if mix_params is not None:
            mix_trace = await dispatch_tool(
                "calculate_mixed_feeding",
                mix_params,
                session=session,
                toxic_catalog=toxic_catalog,
            )
            tool_calls.append(mix_trace)

    alerts = build_alerts_from_tools(tool_calls, toxic_by_key, locale)

    # If no tool applies AND RAG evidence is weak -> safe abstention.
    if not tool_calls and abstain_rag:
        answer = localized(
            locale,
            "Não tenho evidência suficiente na base veterinária curada para responder isso com "
            "segurança. Recomendo confirmar diretamente com um médico-veterinário.",
            "I do not have enough evidence in the curated veterinary knowledge base to answer "
            "this safely. Please verify directly with a veterinarian.",
        )
        return answer, tool_calls, alerts, None, True

    sections: list[str] = []
    if alerts:
        for alert in alerts:
            cite = f" [{alert.source_key}]" if alert.source_key else ""
            sections.append(f"• {alert.message}{cite}")

    draft_plan: dict[str, Any] | None = None

    if context_trace is not None and not context_trace.is_error:
        ctx = context_trace.result
        delta_txt = (
            f"{ctx['weight_delta_kg']:+.2f} kg" if ctx.get("weight_delta_kg") is not None else "n/a"
        )
        rev_txt = (
            f"v{ctx['active_plan_revision']} ({ctx['active_plan_kcal']} kcal/dia)"
            if ctx.get("active_plan_revision") is not None
            else localized(locale, "nenhum plano ativo", "no active plan")
        )
        sections.append(
            localized(
                locale,
                f"Contexto de {ctx['name']}: peso atual {ctx['weight_kg']} kg "
                f"(variação recente: {delta_txt}), {ctx['recent_weights_count']} pesagens e "
                f"plano ativo {rev_txt}.",
                f"Context for {ctx['name']}: current weight {ctx['weight_kg']} kg "
                f"(recent delta: {delta_txt}), {ctx['recent_weights_count']} weigh-ins, "
                f"active plan {rev_txt}.",
            )
        )

    if search_trace is not None and not search_trace.is_error:
        items = search_trace.result.get("items", [])
        if items:
            lines = [
                f"• {item['name']} (`{item['slug']}`) — {item['kcal_per_100g']} kcal/100g"
                + (
                    f", P {item['phosphorus_g_per_1000kcal']} g/1000 kcal"
                    if item.get("phosphorus_g_per_1000kcal") is not None
                    else ""
                )
                for item in items
            ]
            header = localized(
                locale,
                f"Encontrei {len(items)} opção(ões) no catálogo verificado:",
                f"Found {len(items)} option(s) in the verified catalog:",
            )
            sections.append(header + "\n" + "\n".join(lines))
        else:
            sections.append(
                localized(
                    locale,
                    "Não encontrei rações completas que atendam a todos esses filtros no catálogo.",
                    "No complete foods in the catalog matched all of those filters.",
                )
            )

    if energy_trace is not None and not energy_trace.is_error:
        res = energy_trace.result
        line = localized(
            locale,
            f"Cálculo determinístico (peso base {res['basis_weight_kg']} kg — "
            f"{res['basis_weight_source']}): RER = {res['rer_kcal']} kcal | "
            f"DER = {res['der_factor']} x RER = {res['der_kcal']} kcal/dia.",
            f"Deterministic calculation (basis weight {res['basis_weight_kg']} kg — "
            f"{res['basis_weight_source']}): RER = {res['rer_kcal']} kcal | "
            f"DER = {res['der_factor']} x RER = {res['der_kcal']} kcal/day.",
        )
        sections.append(line)

    if mix_trace is not None and not mix_trace.is_error:
        m = mix_trace.result
        line = localized(
            locale,
            f"Mix {m['dry_share_pct']}% seca / {m['wet_share_pct']}% úmida para "
            f"{m['target_kcal']} kcal/dia ({m['meals_per_day']} refeições): "
            f"{m['dry_grams_per_day']} g/dia de seca ({m['dry_grams_per_meal']} g/refeição) e "
            f"{m['wet_grams_per_day']} g/dia de úmida ({m['wet_grams_per_meal']} g/refeição).",
            f"Mix {m['dry_share_pct']}% dry / {m['wet_share_pct']}% wet for "
            f"{m['target_kcal']} kcal/day ({m['meals_per_day']} meals): "
            f"{m['dry_grams_per_day']} g/day dry ({m['dry_grams_per_meal']} g/meal) and "
            f"{m['wet_grams_per_day']} g/day wet ({m['wet_grams_per_meal']} g/meal).",
        )
        sections.append(line)
        draft_plan = {
            "dry_food_slug": DEFAULT_DRY_SLUG,
            "wet_food_slug": DEFAULT_WET_SLUG,
            "dry_share_pct": m["dry_share_pct"],
            "meals_per_day": m["meals_per_day"],
            "target_kcal_per_day": m["target_kcal"],
            "dry_grams_per_day": m["dry_grams_per_day"],
            "wet_grams_per_day": m["wet_grams_per_day"],
        }

    if followup_trace is not None and not followup_trace.is_error:
        d = followup_trace.result
        wet_pct = round(100.0 - float(d["dry_share_pct"]), 1)
        sections.append(
            localized(
                locale,
                f"Ajustei o rascunho anterior para {d['dry_share_pct']}% seca / {wet_pct}% úmida "
                f"em {d['meals_per_day']} refeições ({d['target_kcal_per_day']} kcal/dia): "
                f"{d['dry_grams_per_day']} g/dia de seca ({d['dry_grams_per_meal']} g/refeição) e "
                f"{d['wet_grams_per_day']} g/dia de úmida ({d['wet_grams_per_meal']} g/refeição).",
                f"Updated the previous draft to {d['dry_share_pct']}% dry / {wet_pct}% wet "
                f"across {d['meals_per_day']} meals ({d['target_kcal_per_day']} kcal/day): "
                f"{d['dry_grams_per_day']} g/day dry ({d['dry_grams_per_meal']} g/meal) and "
                f"{d['wet_grams_per_day']} g/day wet ({d['wet_grams_per_meal']} g/meal).",
            )
        )
        draft_plan = {
            "dry_food_slug": d["dry_food_slug"],
            "wet_food_slug": d["wet_food_slug"],
            "dry_share_pct": d["dry_share_pct"],
            "meals_per_day": d["meals_per_day"],
            "target_kcal_per_day": d["target_kcal_per_day"],
            "dry_grams_per_day": d["dry_grams_per_day"],
            "wet_grams_per_day": d["wet_grams_per_day"],
        }

    # Include neutral note for benign/unlisted ingredient lookups.
    for tc in tool_calls:
        if tc.name == "check_toxic_ingredient" and tc.result.get("severity") == "not_listed":
            sections.append(
                localized(
                    locale,
                    f"O item '{tc.result['query']}' não consta na tabela de tóxicos curada "
                    "(classificação `not_listed`). Em caso de dúvida clínica, confirme com o vet.",
                    f"'{tc.result['query']}' is not listed in the curated toxicity table "
                    "(`not_listed`). If unsure clinically, confirm with your vet.",
                )
            )

    if chronic_warnings:
        sections.append(
            localized(
                locale,
                "Atenção: há indicação de condição crônica no perfil ou na mensagem; "
                "qualquer alteração de dieta exige acompanhamento veterinário.",
                "Notice: a chronic condition is present in the profile or message; "
                "any dietary adjustment requires veterinary supervision.",
            )
        )

    if retrieved_chunks:
        primary = retrieved_chunks[0]
        if not tool_calls or any(
            word in norm
            for word in (
                "fosforo",
                "phosphorus",
                "renal",
                "completa",
                "complete",
                "petisco",
                "treat",
                "energia",
                "energy",
                "wsava",
                "fediaf",
                "aafco",
            )
        ):
            snippet = primary.content.split(".")[0].strip()
            sections.append(f"{snippet}. [{primary.source_key}]")
        else:
            cite_keys = " ".join(f"[{chunk.source_key}]" for chunk in retrieved_chunks[:2])
            sections.append(
                localized(locale, f"Referências: {cite_keys}", f"References: {cite_keys}")
            )

    return "\n\n".join(sections).strip(), tool_calls, alerts, draft_plan, False
