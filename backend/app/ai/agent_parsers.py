import re
from collections.abc import Sequence
from typing import Any, Literal, cast

from app.db.models.cat import Cat
from app.db.models.knowledge import AssistantRun
from app.domain.energy import ActivityLevel, DietGoal, LifeStage
from app.domain.toxicity import ToxicIngredientRecord, normalize_text
from app.rag.retriever import RetrievedChunk

Locale = Literal["pt-BR", "en"]

WEIGHT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*kg")
_IDEALWEIGHT_RE = re.compile(r"(?:ideal|meta|alvo|target)\D{0,15}(\d+(?:[.,]\d+)?)\s*kg")
BCS_RE = re.compile(r"bcs\D{0,6}([1-9])(?:\s*/\s*9)?")
SPLIT_PAIR_RE = re.compile(r"(\d{1,3})\s*/\s*(\d{1,3})")
DRY_PCT_RE = re.compile(r"(\d{1,3})\s*%\s*(?:de\s*)?(?:racao\s*)?(?:seca|dry)")
KCAL_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*kcal")
MEALS_RE = re.compile(r"([2-6])\s*(?:refeicoes|refeicao|meals|meal)")
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")
UNKNOWN_BRAND_RE = re.compile(
    r"(marca|brand)\s+(inexistente|desconhecida|xyz|nova|ficticia|unknown)"
    r"|kcal\s+(da|of)\s+(racao|food)\s+(inexistente|desconhecida|xyz|supercatx|acme)"
)
EXCLUDE_INGREDIENT_RE = re.compile(
    r"(?:sem|without|exclude|excluir)\s+(?:de\s+)?"
    r"(frango|chicken|salmao|salmon|atum|tuna|peixe|fish|peru|turkey|cordeiro|lamb|carne|beef|suino|pork)"
)
FOOD_CATALOG_NOUNS = ("racoes", "racao", "alimentos", "alimento", "foods", "food", "sache", "pate")
FOOD_FILTER_CUES = (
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
GUIDELINE_EXPLAIN_CUES = (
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
CAT_CONTEXT_CUES = (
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
FOLLOWUP_CUES = (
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

DEFAULT_DRY_SLUG = "dry-adult-salmon-360"
DEFAULT_WET_SLUG = "wet-pouch-salmon-85"

INTENT_ENERGY_WORDS = (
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
BENIGN_CHECK_WORDS = (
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


def to_float(raw: str) -> float:
    return float(raw.replace(",", "."))


def localized(locale: Locale, pt: str, en: str) -> str:
    return en if locale == "en" else pt


def extract_allowed_numbers(
    message: str,
    cat: Cat | None,
    retrieved_chunks: Sequence[RetrievedChunk],
) -> list[float]:
    allowed: list[float] = []
    for m in NUMBER_RE.finditer(message):
        allowed.append(to_float(m.group(0)))
    if cat is not None:
        allowed.append(float(cat.weight_kg))
        if cat.ideal_weight_kg is not None:
            allowed.append(float(cat.ideal_weight_kg))
    for chunk in retrieved_chunks:
        for m in NUMBER_RE.finditer(chunk.content):
            allowed.append(to_float(m.group(0)))
    return allowed


def extract_food_search_params(message: str) -> dict[str, Any] | None:
    norm = normalize_text(message)
    padded = f" {norm} "
    if any(cue in padded for cue in GUIDELINE_EXPLAIN_CUES):
        return None
    if not any(f" {noun} " in padded for noun in FOOD_CATALOG_NOUNS):
        return None
    if not any(cue in padded for cue in FOOD_FILTER_CUES):
        return None

    # Avoid triggering catalog search on pure mix-math requests.
    if any(
        SPLIT_PAIR_RE.search(message) and int(m.group(1)) + int(m.group(2)) == 100
        for m in SPLIT_PAIR_RE.finditer(message)
    ):
        return None

    params: dict[str, Any] = {"complete_only": True, "limit": 5}
    excl_match = EXCLUDE_INGREDIENT_RE.search(norm)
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


def extract_followup_draft_params(
    message: str,
    history: Sequence[AssistantRun],
) -> dict[str, Any] | None:
    norm = normalize_text(message)
    padded = f" {norm} "
    has_followup_cue = any(cue in padded for cue in FOLLOWUP_CUES)
    meals_match = MEALS_RE.search(norm)
    split_val: float | None = None
    dry_pct_match = DRY_PCT_RE.search(message.lower())
    if dry_pct_match:
        split_val = float(dry_pct_match.group(1))
    else:
        for pair in SPLIT_PAIR_RE.finditer(message):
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
        "dry_food_slug": str(prev_draft.get("dry_food_slug", DEFAULT_DRY_SLUG)),
        "wet_food_slug": str(prev_draft.get("wet_food_slug", DEFAULT_WET_SLUG)),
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


def wants_cat_context(message: str, cat: Cat | None) -> bool:
    if cat is None:
        return False
    norm = normalize_text(message)
    return any(cue in norm for cue in CAT_CONTEXT_CUES)


def extract_energy_params(
    message: str,
    cat: Cat | None,
) -> dict[str, Any] | None:
    norm = normalize_text(message)
    weight_matches = [to_float(m.group(1)) for m in WEIGHT_RE.finditer(message.lower())]
    ideal_match = _IDEALWEIGHT_RE.search(message.lower())
    bcs_match = BCS_RE.search(message.lower())

    wants_energy = any(word in norm for word in INTENT_ENERGY_WORDS)
    if not wants_energy:
        return None

    # Explicit weight-only mixed-feeding prompt with target kcal does not need RER call.
    if KCAL_RE.search(message.lower()) and not weight_matches and cat is None:
        return None

    if weight_matches:
        weight_kg = weight_matches[0]
    elif cat is not None:
        weight_kg = float(cat.weight_kg)
    else:
        return None

    ideal_weight_kg: float | None = None
    if ideal_match:
        ideal_weight_kg = to_float(ideal_match.group(1))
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


def extract_mix_params(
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
    dry_pct_match = DRY_PCT_RE.search(lower_msg)
    if dry_pct_match:
        dry_share = float(dry_pct_match.group(1))
    else:
        for pair in SPLIT_PAIR_RE.finditer(message):
            left, right = int(pair.group(1)), int(pair.group(2))
            if left + right == 100:
                dry_share = float(left)
                break

    if dry_share is None:
        return None

    kcal_matches = [to_float(m.group(1)) for m in KCAL_RE.finditer(lower_msg)]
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
        dry_kcal_100g = to_float(dry_explicit.group(1))
    if wet_explicit:
        wet_kcal_100g = to_float(wet_explicit.group(1))

    meals_match = MEALS_RE.search(norm)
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


def find_mentioned_toxicity_terms(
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

    if not found and any(w in norm for w in BENIGN_CHECK_WORDS):
        for benign in ("abobora", "pumpkin", "salmao", "salmon", "frango cozido"):
            if f" {benign} " in f" {norm} ":
                found.append(benign)
                break
    return found
