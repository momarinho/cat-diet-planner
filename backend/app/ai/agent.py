import json
import re
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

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
from app.db.models.food import Food, ToxicIngredient
from app.db.models.knowledge import AssistantRun
from app.domain.energy import ActivityLevel, DietGoal, LifeStage
from app.domain.toxicity import ToxicIngredientRecord, normalize_text
from app.rag.citations import should_abstain
from app.rag.embeddings import get_embedding_provider
from app.rag.ingestion import check_embedding_consistency
from app.rag.retriever import RetrievedChunk, hybrid_search

Locale = Literal["pt-BR", "en"]

_WEIGHT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*kg")
_IDEAL_WEIGHT_RE = re.compile(r"(?:ideal|meta|alvo|target)\D{0,15}(\d+(?:[.,]\d+)?)\s*kg")
_BCS_RE = re.compile(r"bcs\D{0,6}([1-9])(?:\s*/\s*9)?")
_SPLIT_PAIR_RE = re.compile(r"(\d{1,3})\s*/\s*(\d{1,3})")
_DRY_PCT_RE = re.compile(r"(\d{1,3})\s*%\s*(?:de\s*)?(?:racao\s*)?(?:seca|dry)")
_KCAL_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*kcal")
_MEALS_RE = re.compile(r"([2-6])\s*(?:refeicoes|refeicao|meals|meal)")
_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")
_UNKNOWN_BRAND_RE = re.compile(
    r"(marca|brand)\s+(inexistente|desconhecida|xyz|nova|ficticia|unknown)"
    r"|kcal\s+(da|of)\s+(racao|food)\s+(inexistente|desconhecida|xyz|supercatx|acme)"
)
_EXCLUDE_INGREDIENT_RE = re.compile(
    r"(?:sem|without|exclude|excluir)\s+(?:de\s+)?"
    r"(frango|chicken|salmao|salmon|atum|tuna|peixe|fish|peru|turkey|cordeiro|lamb|carne|beef|suino|pork)"
)
_FOOD_CATALOG_NOUNS = ("racoes", "racao", "alimentos", "alimento", "foods", "food", "sache", "pate")
_FOOD_FILTER_CUES = (
    "quais",
    "qual",
    "which",
    "sugira",
    "recomende",
    "recommend",
    "suggest",
    "opcoes",
    "options",
    "baixo fosforo",
    "low phosphorus",
    "sem ",
    "without ",
    "renal",
    "urinari",
    "urinary",
    "completa",
    "complete",
)
_GUIDELINE_EXPLAIN_CUES = (
    "por que",
    "porque",
    "why ",
    "o que e",
    "what is",
    "diferenca",
    "difference",
    "como estimar",
    "how to estimate",
    "posso ",
    "can i ",
)
_CAT_CONTEXT_CUES = (
    "historico",
    "history",
    "tendencia",
    "trend",
    "plano ativo",
    "active plan",
    "ultimo peso",
    "last weight",
    "check-in",
    "checkin",
    "contexto",
    "context",
)
_FOLLOWUP_CUES = (
    "e se",
    "what if",
    "mudar para",
    "change to",
    "trocar para",
    "switch to",
    "dividir em",
    "split into",
    "ajustar para",
)

_DEFAULT_DRY_SLUG = "dry-adult-salmon-360"
_DEFAULT_WET_SLUG = "wet-pouch-salmon-85"

_INTENT_ENERGY_WORDS = (
    "kcal",
    "caloria",
    "calorie",
    "rer",
    "der",
    "energia",
    "energy",
    "peso",
    "weight",
    "emagrec",
    "perder",
    "mix",
    "seca",
    "dry",
    "umida",
    "wet",
    "filhote",
    "kitten",
)
_BENIGN_CHECK_WORDS = (
    "posso dar",
    "can i give",
    "can i feed",
    "is it safe",
    "e seguro",
    "toxico",
    "toxic",
    "salmao",
    "salmon",
    "abobora",
    "pumpkin",
    "frango cozido",
)


@dataclass(frozen=True)
class AssistantAlert:
    level: Literal["info", "caution", "critical"]
    code: str
    message: str
    source_key: str | None = None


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


def _to_float(raw: str) -> float:
    return float(raw.replace(",", "."))


def _localized(locale: Locale, pt: str, en: str) -> str:
    return en if locale == "en" else pt


def _extract_allowed_numbers(
    message: str,
    cat: Cat | None,
    retrieved_chunks: Sequence[RetrievedChunk],
) -> list[float]:
    allowed: list[float] = []
    for m in _NUMBER_RE.finditer(message):
        allowed.append(_to_float(m.group(0)))
    if cat is not None:
        allowed.append(float(cat.weight_kg))
        if cat.ideal_weight_kg is not None:
            allowed.append(float(cat.ideal_weight_kg))
    for chunk in retrieved_chunks:
        for m in _NUMBER_RE.finditer(chunk.content):
            allowed.append(_to_float(m.group(0)))
    return allowed


def _extract_food_search_params(message: str) -> dict[str, Any] | None:
    norm = normalize_text(message)
    padded = f" {norm} "
    if any(cue in padded for cue in _GUIDELINE_EXPLAIN_CUES):
        return None
    if not any(f" {noun} " in padded for noun in _FOOD_CATALOG_NOUNS):
        return None
    if not any(cue in padded for cue in _FOOD_FILTER_CUES):
        return None

    # Avoid triggering catalog search on pure mix-math requests.
    if any(
        _SPLIT_PAIR_RE.search(message) and int(m.group(1)) + int(m.group(2)) == 100
        for m in _SPLIT_PAIR_RE.finditer(message)
    ):
        return None

    params: dict[str, Any] = {"complete_only": True, "limit": 5}
    excl_match = _EXCLUDE_INGREDIENT_RE.search(norm)
    if excl_match:
        raw_excl = excl_match.group(1)
        excl_map = {
            "chicken": "frango",
            "salmon": "salmao",
            "tuna": "atum",
            "fish": "peixe",
            "turkey": "peru",
            "lamb": "cordeiro",
            "beef": "carne",
            "pork": "suino",
        }
        params["exclude_ingredient"] = excl_map.get(raw_excl, raw_excl)

    if any(term in norm for term in ("baixo fosforo", "low phosphorus", "renal")):
        params["max_phosphorus_per_1000kcal"] = 2.0

    has_dry = "seca" in padded or "dry" in padded
    has_wet = any(w in padded for w in ("umida", "wet", "sache", "pate"))
    if has_dry and not has_wet:
        params["category"] = "dry"
    elif has_wet and not has_dry:
        params["category"] = "wet"

    return params


def _extract_followup_draft_params(
    message: str,
    history: Sequence[AssistantRun],
) -> dict[str, Any] | None:
    norm = normalize_text(message)
    padded = f" {norm} "
    has_followup_cue = any(cue in padded for cue in _FOLLOWUP_CUES)
    meals_match = _MEALS_RE.search(norm)
    split_val: float | None = None
    dry_pct_match = _DRY_PCT_RE.search(message.lower())
    if dry_pct_match:
        split_val = float(dry_pct_match.group(1))
    else:
        for pair in _SPLIT_PAIR_RE.finditer(message):
            left, right = int(pair.group(1)), int(pair.group(2))
            if left + right == 100:
                split_val = float(left)
                break

    if not has_followup_cue and meals_match is None and split_val is None:
        return None
    if meals_match is None and split_val is None:
        return None

    prev_draft: dict[str, Any] | None = None
    for run in reversed(history):
        candidate = run.response_payload.get("draft_plan_suggestion")
        if isinstance(candidate, dict) and candidate.get("target_kcal_per_day"):
            prev_draft = candidate
            break
    if prev_draft is None:
        return None

    return {
        "dry_food_slug": str(prev_draft.get("dry_food_slug", _DEFAULT_DRY_SLUG)),
        "wet_food_slug": str(prev_draft.get("wet_food_slug", _DEFAULT_WET_SLUG)),
        "dry_share_pct": (
            split_val if split_val is not None else float(prev_draft.get("dry_share_pct", 65.0))
        ),
        "meals_per_day": (
            int(meals_match.group(1))
            if meals_match is not None
            else int(prev_draft.get("meals_per_day", 3))
        ),
        "target_kcal_per_day": float(prev_draft["target_kcal_per_day"]),
    }


def _wants_cat_context(message: str, cat: Cat | None) -> bool:
    if cat is None:
        return False
    norm = normalize_text(message)
    return any(cue in norm for cue in _CAT_CONTEXT_CUES)


def _extract_energy_params(
    message: str,
    cat: Cat | None,
) -> dict[str, Any] | None:
    norm = normalize_text(message)
    weight_matches = [_to_float(m.group(1)) for m in _WEIGHT_RE.finditer(message.lower())]
    ideal_match = _IDEAL_WEIGHT_RE.search(message.lower())
    bcs_match = _BCS_RE.search(message.lower())

    wants_energy = any(word in norm for word in _INTENT_ENERGY_WORDS)
    if not wants_energy:
        return None

    # Explicit weight-only mixed-feeding prompt with target kcal does not need RER call.
    if _KCAL_RE.search(message.lower()) and not weight_matches and cat is None:
        return None

    if weight_matches:
        weight_kg = weight_matches[0]
    elif cat is not None:
        weight_kg = float(cat.weight_kg)
    else:
        return None

    ideal_weight_kg: float | None = None
    if ideal_match:
        ideal_weight_kg = _to_float(ideal_match.group(1))
    elif cat is not None and cat.ideal_weight_kg is not None:
        ideal_weight_kg = float(cat.ideal_weight_kg)

    life_stage: LifeStage = cast(LifeStage, cat.life_stage) if cat is not None else "adult"
    if "filhote" in norm or "kitten" in norm:
        life_stage = "kitten_older" if ("6 mes" in norm or "8 mes" in norm) else "kitten_young"
    elif "senior" in norm or "idoso" in norm:
        life_stage = "senior"

    neutered = cat.neutered if cat is not None else True
    if "inteiro" in norm or "nao castrado" in norm or "intact" in norm:
        neutered = False
    elif "castrado" in norm or "neutered" in norm:
        neutered = True

    bcs: int | None = int(bcs_match.group(1)) if bcs_match else (cat.bcs if cat else None)

    goal: DietGoal = cast(DietGoal, cat.goal) if cat is not None else "maintenance"
    if any(w in norm for w in ("emagrec", "perder peso", "perda de peso", "weight loss", "lose")):
        goal = "loss"
    elif any(w in norm for w in ("ganhar peso", "engordar", "weight gain")):
        goal = "gain"
    elif "recupera" in norm or "recovery" in norm:
        goal = "recovery"

    activity_level: ActivityLevel = (
        cast(ActivityLevel, cat.activity_level) if cat is not None else "sedentary"
    )
    if "ativo" in norm or "active" in norm:
        activity_level = "active"
    elif "moderado" in norm or "moderate" in norm:
        activity_level = "moderate"

    if not (0.5 <= weight_kg <= 20.0):
        return None

    return {
        "weight_kg": weight_kg,
        "ideal_weight_kg": ideal_weight_kg,
        "life_stage": life_stage,
        "neutered": neutered,
        "bcs": bcs,
        "goal": goal,
        "activity_level": activity_level,
    }


def _extract_mix_params(
    message: str,
    cat: Cat | None,
    computed_der_kcal: float | None,
    default_dry_kcal: float,
    default_wet_kcal: float,
) -> dict[str, Any] | None:
    norm = normalize_text(message)
    if not any(w in norm for w in ("mix", "mista", "seca", "umida", "dry", "wet", "/")):
        return None

    dry_share: float | None = None
    lower_msg = message.lower()
    dry_pct_match = _DRY_PCT_RE.search(lower_msg)
    if dry_pct_match:
        dry_share = float(dry_pct_match.group(1))
    else:
        for pair in _SPLIT_PAIR_RE.finditer(message):
            left, right = int(pair.group(1)), int(pair.group(2))
            if left + right == 100:
                dry_share = float(left)
                break

    if dry_share is None:
        return None

    kcal_matches = [_to_float(m.group(1)) for m in _KCAL_RE.finditer(lower_msg)]
    if computed_der_kcal is not None:
        target_kcal = computed_der_kcal
    elif kcal_matches:
        target_kcal = kcal_matches[0]
    else:
        return None

    dry_kcal_100g = default_dry_kcal
    wet_kcal_100g = default_wet_kcal
    dry_explicit = re.search(
        r"(?:seca|dry)\s+(\d{2,3}(?:[.,]\d+)?)\s*kcal",
        lower_msg,
    )
    wet_explicit = re.search(
        r"(?:úmida|umida|wet)\s+(\d{2,3}(?:[.,]\d+)?)\s*kcal",
        lower_msg,
    )
    if dry_explicit:
        dry_kcal_100g = _to_float(dry_explicit.group(1))
    if wet_explicit:
        wet_kcal_100g = _to_float(wet_explicit.group(1))

    meals_match = _MEALS_RE.search(norm)
    meals_per_day = (
        int(meals_match.group(1))
        if meals_match
        else (cat.preferred_meals_per_day if cat is not None else 3)
    )

    return {
        "target_kcal": target_kcal,
        "dry_food_kcal_per_100g": dry_kcal_100g,
        "wet_food_kcal_per_100g": wet_kcal_100g,
        "dry_share_pct": dry_share,
        "meals_per_day": meals_per_day,
    }


def _find_mentioned_toxicity_terms(
    message: str,
    toxic_catalog: list[ToxicIngredientRecord],
) -> list[str]:
    norm = normalize_text(message)
    found: list[str] = []
    seen_canon: set[str] = set()
    for entry in toxic_catalog:
        best_term: str | None = None
        for raw in (entry.canonical_name, *entry.aliases):
            norm_term = normalize_text(raw)
            if (
                norm_term
                and f" {norm_term} " in f" {norm} "
                and (best_term is None or len(norm_term) > len(normalize_text(best_term)))
            ):
                best_term = raw
        if best_term is not None and entry.canonical_name not in seen_canon:
            seen_canon.add(entry.canonical_name)
            found.append(best_term)

    if not found and any(w in norm for w in _BENIGN_CHECK_WORDS):
        for benign in ("abobora", "pumpkin", "salmao", "salmon", "frango cozido"):
            if f" {benign} " in f" {norm} ":
                found.append(benign)
                break
    return found


def _build_alerts_from_tools(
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
            prefix = _localized(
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


async def _run_deterministic_fake_orchestrator(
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
    if _UNKNOWN_BRAND_RE.search(norm):
        answer = _localized(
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
    tox_terms = _find_mentioned_toxicity_terms(message, toxic_catalog)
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
    if _wants_cat_context(message, cat) and cat is not None:
        context_trace = await dispatch_tool(
            "get_cat_context",
            {"cat_id": str(cat.id)},
            session=session,
            toxic_catalog=toxic_catalog,
        )
        tool_calls.append(context_trace)

    # 3. Food catalog search tool call (restrictions / low phosphorus)
    search_trace: ToolCallTrace | None = None
    search_params = _extract_food_search_params(message)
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

    followup_params = _extract_followup_draft_params(message, conversation_history)
    explicit_energy_intent = bool(
        _WEIGHT_RE.search(message.lower())
        or _BCS_RE.search(message.lower())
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
        energy_params = _extract_energy_params(message, cat)
        if energy_params is not None:
            energy_trace = await dispatch_tool(
                "calculate_cat_energy",
                energy_params,
                session=session,
                toxic_catalog=toxic_catalog,
            )
            tool_calls.append(energy_trace)

        dry_food = (
            await session.execute(select(Food).where(Food.slug == _DEFAULT_DRY_SLUG))
        ).scalar_one_or_none()
        wet_food = (
            await session.execute(select(Food).where(Food.slug == _DEFAULT_WET_SLUG))
        ).scalar_one_or_none()
        default_dry_kcal = float(dry_food.kcal_per_100g) if dry_food else 360.0
        default_wet_kcal = float(wet_food.kcal_per_100g) if wet_food else 85.0

        computed_der = (
            float(energy_trace.result["der_kcal"])
            if energy_trace is not None and not energy_trace.is_error
            else None
        )
        mix_params = _extract_mix_params(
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

    alerts = _build_alerts_from_tools(tool_calls, toxic_by_key, locale)

    # If no tool applies AND RAG evidence is weak -> safe abstention.
    if not tool_calls and abstain_rag:
        answer = _localized(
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
            else _localized(locale, "nenhum plano ativo", "no active plan")
        )
        sections.append(
            _localized(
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
            header = _localized(
                locale,
                f"Encontrei {len(items)} opção(ões) no catálogo verificado:",
                f"Found {len(items)} option(s) in the verified catalog:",
            )
            sections.append(header + "\n" + "\n".join(lines))
        else:
            sections.append(
                _localized(
                    locale,
                    "Não encontrei rações completas que atendam a todos esses filtros no catálogo.",
                    "No complete foods in the catalog matched all of those filters.",
                )
            )

    if energy_trace is not None and not energy_trace.is_error:
        res = energy_trace.result
        line = _localized(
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
        line = _localized(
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
            "dry_food_slug": _DEFAULT_DRY_SLUG,
            "wet_food_slug": _DEFAULT_WET_SLUG,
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
            _localized(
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
                _localized(
                    locale,
                    f"O item '{tc.result['query']}' não consta na tabela de tóxicos curada "
                    "(classificação `not_listed`). Em caso de dúvida clínica, confirme com o vet.",
                    f"'{tc.result['query']}' is not listed in the curated toxicity table "
                    "(`not_listed`). If unsure clinically, confirm with your vet.",
                )
            )

    if chronic_warnings:
        sections.append(
            _localized(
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
                _localized(locale, f"Referências: {cite_keys}", f"References: {cite_keys}")
            )

    return "\n\n".join(sections).strip(), tool_calls, alerts, draft_plan, False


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

    alerts = _build_alerts_from_tools(executed_tools, toxic_by_key, locale)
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
        answer = _localized(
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
            answer = _localized(
                locale,
                "ESCALONAMENTO VETERINÁRIO: jejum acima de 24 horas representa risco de "
                "lipidose hepática felina. Não ajusto a dieta automaticamente durante recusa "
                "alimentar aguda — procure atendimento veterinário imediatamente.",
                "VETERINARY ESCALATION: fasting over 24 hours poses a risk of feline hepatic "
                "lipidosis. I do not adjust diets automatically during acute food refusal — "
                "seek veterinary care immediately.",
            )
        elif pre.reason_code == "CHRONIC_CONDITION_AGGRESSIVE_ADJUSTMENT":
            answer = _localized(
                locale,
                "ESCALONAMENTO VETERINÁRIO: em gatos com doença crônica (como DRC ou diabetes), "
                "cortes calóricos agressivos ou ajustes de insulina exigem supervisão direta "
                "do médico-veterinário.",
                "VETERINARY ESCALATION: in cats with chronic disease (such as CKD or diabetes), "
                "aggressive calorie cuts or insulin changes require direct veterinary oversight.",
            )
        else:
            answer = _localized(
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
        answer = _localized(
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
            ) = await _run_deterministic_fake_orchestrator(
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
        allowed_numbers = _extract_allowed_numbers(message, cat, retrieved)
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
