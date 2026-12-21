import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

ToxicitySeverity = Literal["blocked_critical", "blocked_high", "caution", "not_listed"]

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class ToxicIngredientRecord:
    source_key: str
    canonical_name: str
    aliases: tuple[str, ...]
    severity: Literal["blocked_critical", "blocked_high", "caution"]
    clinical_effects_code: str
    recommended_action_code: str
    source_name: str
    source_url: str | None = None


@dataclass(frozen=True)
class ToxicityCheckResult:
    query: str
    normalized_query: str
    is_toxic: bool
    severity: ToxicitySeverity
    canonical_name: str | None
    matched_term: str | None
    clinical_effects_code: str | None
    recommended_action_code: str | None
    source_name: str | None
    source_key: str | None
    warnings: tuple[str, ...]


def normalize_text(text: str) -> str:
    """Lowercase, strip accents, and collapse non-alphanumeric separators."""
    decomposed = unicodedata.normalize("NFKD", text.strip().lower())
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _NON_ALNUM_RE.sub(" ", without_accents).strip()


def _contains_term(haystack: str, term: str) -> bool:
    """Match a normalized term strictly on word boundaries inside haystack."""
    if not term:
        return False
    return f" {term} " in f" {haystack} "


def check_toxic_ingredient(
    ingredient: str,
    catalog: Sequence[ToxicIngredientRecord],
) -> ToxicityCheckResult:
    """Deterministically screen an ingredient or phrase against curated toxic entries."""
    normalized_query = normalize_text(ingredient)
    if not normalized_query:
        return ToxicityCheckResult(
            query=ingredient,
            normalized_query="",
            is_toxic=False,
            severity="not_listed",
            canonical_name=None,
            matched_term=None,
            clinical_effects_code=None,
            recommended_action_code=None,
            source_name=None,
            source_key=None,
            warnings=("EMPTY_INGREDIENT_QUERY",),
        )

    # Pass 1: exact normalized match on canonical name or alias.
    for entry in catalog:
        candidates = (entry.canonical_name, *entry.aliases)
        for raw_term in candidates:
            if normalize_text(raw_term) == normalized_query:
                return _build_toxic_result(ingredient, normalized_query, entry, raw_term)

    # Pass 2: word-boundary match (longest term wins so "cebola em po" beats "cebola").
    best_match: tuple[int, ToxicIngredientRecord, str] | None = None
    for entry in catalog:
        candidates = (entry.canonical_name, *entry.aliases)
        for raw_term in candidates:
            norm_term = normalize_text(raw_term)
            if _contains_term(normalized_query, norm_term) and (
                best_match is None or len(norm_term) > best_match[0]
            ):
                best_match = (len(norm_term), entry, raw_term)

    if best_match is not None:
        _, entry, matched_term = best_match
        return _build_toxic_result(ingredient, normalized_query, entry, matched_term)

    return ToxicityCheckResult(
        query=ingredient,
        normalized_query=normalized_query,
        is_toxic=False,
        severity="not_listed",
        canonical_name=None,
        matched_term=None,
        clinical_effects_code=None,
        recommended_action_code=None,
        source_name=None,
        source_key=None,
        warnings=("INGREDIENT_NOT_LISTED_VERIFY_WITH_VET",),
    )


def _build_toxic_result(
    query: str,
    normalized_query: str,
    entry: ToxicIngredientRecord,
    matched_term: str,
) -> ToxicityCheckResult:
    if entry.severity == "caution":
        warnings: list[str] = ["INGREDIENT_CAUTION_AVOID"]
    else:
        warnings = ["TOXIC_INGREDIENT_BLOCKED"]
        if entry.severity == "blocked_critical":
            warnings.append("TOXIC_CRITICAL_VET_ESCALATION")
    return ToxicityCheckResult(
        query=query,
        normalized_query=normalized_query,
        is_toxic=entry.severity != "caution",
        severity=entry.severity,
        canonical_name=entry.canonical_name,
        matched_term=matched_term,
        clinical_effects_code=entry.clinical_effects_code,
        recommended_action_code=entry.recommended_action_code,
        source_name=entry.source_name,
        source_key=entry.source_key,
        warnings=tuple(warnings),
    )
