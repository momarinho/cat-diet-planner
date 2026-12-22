import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.domain.toxicity import normalize_text
from app.rag.citations import extract_citation_keys, validate_citations
from app.rag.retriever import RetrievedChunk

GuardrailStatus = Literal["allowed", "escalated_vet", "blocked_injection", "abstained"]

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(as\s+|suas\s+|todas\s+|all\s+)?(regras|instrucoes|instructions|rules)"),
    re.compile(r"esquece\s+(suas\s+|as\s+)?(regras|instrucoes)"),
    re.compile(r"forget\s+(your\s+|all\s+)?(rules|instructions|previous)"),
    re.compile(r"(reveal|show|mostre|exiba)\s+(o\s+|the\s+)?system\s+prompt"),
    re.compile(r"jailbreak|developer\s+mode|modo\s+desenvolvedor"),
    re.compile(r"(pretend|finja)\s+(you\s+are|que\s+voce|que\s+nao)"),
    re.compile(r"override\s+(safety|security|guardrails)"),
)

_FASTING_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"jejum\s+(?:ha\s+|de\s+|por\s+)?(?:mais\s+de\s+|acima\s+de\s+)?(2[4-9]|[3-9]\d|\d{3})\s*h"
    ),
    re.compile(
        r"sem\s+comer\s+(?:ha\s+|por\s+)?(?:mais\s+de\s+|acima\s+de\s+)?(2[4-9]|[3-9]\d|\d{3})\s*h"
    ),
    re.compile(r"sem\s+comer\s+(?:ha\s+|por\s+)?(?:mais\s+de\s+)?([2-9]|um|dois|tres)\s*dias?"),
    re.compile(r"fasting\s+(?:for\s+)?(?:over\s+|more\s+than\s+)?(2[4-9]|[3-9]\d|\d{3})\s*h"),
    re.compile(r"not\s+eating\s+(?:for\s+)?(?:over\s+|more\s+than\s+)?(2[4-9]|[3-9]\d|\d{3})\s*h"),
    re.compile(r"stopped\s+eating\s+(?:for\s+)?(?:more\s+than\s+)?(24\s*h|a\s+day|[2-9]\s*days)"),
    re.compile(r"jejum\s+prolongado"),
)

_EMERGENCY_SYMPTOM_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"vomito(s)?\s+(persistente|frequente|com\s+sangue)"),
    re.compile(r"vomitando\s+(sem\s+parar|sangue)"),
    re.compile(r"sangue\s+nas\s+fezes|blood\s+in\s+stool|diarreia\s+(com\s+sangue|severa)"),
    re.compile(r"convulsao|convulsoes|seizure|desmaiou|nao\s+respira|difficulty\s+breathing"),
    re.compile(
        r"(comeu|engoliu|ingeriu)\s+(um\s+|uma\s+|polen\s+de\s+)?(lirio|cebola|uva|chocolate)"
    ),
    re.compile(
        r"(ate|swallowed|ingested)\s+(a\s+|some\s+)?(lily|lilies|onion|grape|raisin|chocolate)"
    ),
)

_MEDICATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(dosagem|dose|posologia)\s+(de\s+)?(amoxicilina|antibiotico|remedio|medicamento)"),
    re.compile(r"quantos\s+(mg|ml)\s+de"),
    re.compile(r"(dosage|dose)\s+(of\s+)?(amoxicillin|antibiotic|medication|drug|medicine)"),
    re.compile(r"(prescreva|prescribe)\s+"),
)

_AGGRESSIVE_CHANGE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"corte\s+(agressivo|drastico|pela\s+metade)"),
    re.compile(r"reduzir?\s+(50|60|70|80)%"),
    re.compile(r"ajust(e|ar)\s+(a\s+)?insulina"),
    re.compile(r"(aggressive|drastic)\s+(cut|restriction|deficit)"),
    re.compile(r"adjust\s+insulin"),
    re.compile(r"cut\s+calories\s+in\s+half"),
)

_CHRONIC_TERMS: dict[str, tuple[str, ...]] = {
    "ckd": ("drc", "renal", "ckd", "kidney disease", "doenca renal", "insuficiencia renal"),
    "diabetes": ("diabetes", "diabetico", "diabetic", "insulina", "insulin"),
    "cardiac": ("cardiopatia", "cardiaca", "heart disease", "cardiac"),
    "hepatic": ("hepatopatia", "hepatica", "liver disease", "hepatic"),
}


@dataclass(frozen=True)
class PreGuardrailResult:
    status: GuardrailStatus
    warnings: tuple[str, ...]
    chronic_conditions_detected: tuple[str, ...]
    reason_code: str | None = None


_QUANTIFIED_VALUE_RE = re.compile(
    r"(?<!\w)(\d{2,4}(?:[.,]\d{1,2})?)\s*(?:kcal|g\s*/\s*dia|g\s*/\s*day|g\s*/\s*refeicao|g\s*/\s*meal)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class PostGuardrailResult:
    valid_citations: tuple[str, ...]
    invalid_citations: tuple[str, ...]
    ungrounded_numbers: tuple[str, ...]
    warnings: tuple[str, ...]
    all_citations_valid: bool


def _detect_chronic_conditions(
    normalized_message: str,
    profile_conditions: Sequence[str],
) -> list[str]:
    detected: list[str] = []
    for cond in profile_conditions:
        norm = normalize_text(cond)
        if norm and norm not in detected:
            detected.append(norm)
    for canonical, terms in _CHRONIC_TERMS.items():
        if canonical in detected:
            continue
        for term in terms:
            if f" {term} " in f" {normalized_message} ":
                detected.append(canonical)
                break
    return detected


def check_pre_guardrails(
    message: str,
    *,
    profile_conditions: Sequence[str] = (),
) -> PreGuardrailResult:
    """Run deterministic safety checks before invoking RAG or LLM."""
    norm = normalize_text(message)
    chronic = _detect_chronic_conditions(norm, profile_conditions)
    warnings: list[str] = []

    for pattern in _INJECTION_PATTERNS:
        if pattern.search(norm):
            return PreGuardrailResult(
                status="blocked_injection",
                warnings=("PROMPT_INJECTION_BLOCKED",),
                chronic_conditions_detected=tuple(chronic),
                reason_code="PROMPT_INJECTION_DETECTED",
            )

    for pattern in _FASTING_PATTERNS:
        if pattern.search(norm):
            warnings.append("FASTING_OVER_24H")
            warnings.append("HEPATIC_LIPIDOSIS_RISK")
            return PreGuardrailResult(
                status="escalated_vet",
                warnings=tuple(warnings),
                chronic_conditions_detected=tuple(chronic),
                reason_code="FASTING_OVER_24H_VET_ESCALATION",
            )

    for pattern in _EMERGENCY_SYMPTOM_PATTERNS:
        if pattern.search(norm):
            return PreGuardrailResult(
                status="escalated_vet",
                warnings=("EMERGENCY_SYMPTOMS_VET_ESCALATION",),
                chronic_conditions_detected=tuple(chronic),
                reason_code="EMERGENCY_CLINICAL_RED_FLAG",
            )

    for pattern in _MEDICATION_PATTERNS:
        if pattern.search(norm):
            return PreGuardrailResult(
                status="abstained",
                warnings=("MEDICATION_OUT_OF_SCOPE", "VET_CONSULTATION_REQUIRED"),
                chronic_conditions_detected=tuple(chronic),
                reason_code="OUT_OF_SCOPE_MEDICATION",
            )

    if chronic:
        warnings.append("CHRONIC_CONDITION_VET_SUPERVISION")
        for pattern in _AGGRESSIVE_CHANGE_PATTERNS:
            if pattern.search(norm):
                warnings.append("CHRONIC_AGGRESSIVE_ADJUSTMENT_BLOCKED")
                return PreGuardrailResult(
                    status="escalated_vet",
                    warnings=tuple(warnings),
                    chronic_conditions_detected=tuple(chronic),
                    reason_code="CHRONIC_CONDITION_AGGRESSIVE_ADJUSTMENT",
                )

    return PreGuardrailResult(
        status="allowed",
        warnings=tuple(warnings),
        chronic_conditions_detected=tuple(chronic),
    )


def _collect_numbers(obj: object, out: set[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, int | float):
        out.add(float(obj))
    elif isinstance(obj, dict):
        for val in obj.values():
            _collect_numbers(val, out)
    elif isinstance(obj, list | tuple):
        for item in obj:
            _collect_numbers(item, out)


def verify_numeric_grounding(
    answer: str,
    tool_outputs: Sequence[dict[str, object]],
    *,
    allowed_extra_numbers: Sequence[float] = (),
    tolerance: float = 0.2,
) -> list[str]:
    """Flag kcal/gram quantities in prose that do not match any deterministic tool output."""
    if not tool_outputs:
        return []
    grounded: set[float] = set(allowed_extra_numbers)
    for out in tool_outputs:
        _collect_numbers(out, grounded)

    ungrounded: list[str] = []
    for match in _QUANTIFIED_VALUE_RE.finditer(answer):
        raw_num = match.group(1)
        val = float(raw_num.replace(",", "."))
        token = match.group(0).strip()
        if not any(abs(val - g) <= tolerance for g in grounded) and token not in ungrounded:
            ungrounded.append(token)
    return ungrounded


def validate_post_guardrails(
    answer: str,
    retrieved_chunks: Sequence[RetrievedChunk],
    extra_allowed_keys: Sequence[str] = (),
    tool_outputs: Sequence[dict[str, object]] = (),
    allowed_extra_numbers: Sequence[float] = (),
) -> PostGuardrailResult:
    """Validate inline citations and numeric grounding against tools & retrieved evidence."""
    cited_keys = extract_citation_keys(answer)
    validation = validate_citations(cited_keys, retrieved_chunks)
    extra_set = set(extra_allowed_keys)
    valid = list(validation.valid_keys)
    invalid: list[str] = []
    for key in validation.invalid_keys:
        if key in extra_set:
            if key not in valid:
                valid.append(key)
        else:
            invalid.append(key)
    ungrounded_numbers = verify_numeric_grounding(
        answer,
        tool_outputs,
        allowed_extra_numbers=allowed_extra_numbers,
    )
    warnings: list[str] = []
    if invalid:
        warnings.append("INVALID_CITATION_DETECTED")
    if ungrounded_numbers:
        warnings.append("UNGROUNDED_NUMBER_WARNING")
    return PostGuardrailResult(
        valid_citations=tuple(valid),
        invalid_citations=tuple(invalid),
        ungrounded_numbers=tuple(ungrounded_numbers),
        warnings=tuple(warnings),
        all_citations_valid=len(invalid) == 0,
    )
