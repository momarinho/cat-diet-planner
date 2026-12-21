import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.rag.retriever import RetrievedChunk

# Matches inline citation tokens like [wsava-energy-requirements-pt] or [WSAVA-2011].
_CITATION_TOKEN_RE = re.compile(r"\[([A-Za-z0-9][A-Za-z0-9_.-]{2,64})\]")


@dataclass(frozen=True)
class CitationValidationResult:
    valid_keys: tuple[str, ...]
    invalid_keys: tuple[str, ...]
    all_valid: bool


def extract_citation_keys(text: str) -> list[str]:
    """Extract unique citation keys from bracketed inline references preserving order."""
    seen: set[str] = set()
    ordered: list[str] = []
    for match in _CITATION_TOKEN_RE.finditer(text):
        key = match.group(1)
        if key not in seen:
            seen.add(key)
            ordered.append(key)
    return ordered


def validate_citations(
    cited_keys: Sequence[str],
    retrieved_chunks: Sequence[RetrievedChunk],
) -> CitationValidationResult:
    allowed_keys = {chunk.source_key for chunk in retrieved_chunks}
    valid: list[str] = []
    invalid: list[str] = []
    for key in cited_keys:
        if key in allowed_keys:
            if key not in valid:
                valid.append(key)
        elif key not in invalid:
            invalid.append(key)

    return CitationValidationResult(
        valid_keys=tuple(valid),
        invalid_keys=tuple(invalid),
        all_valid=len(invalid) == 0,
    )


def should_abstain(
    retrieved_chunks: Sequence[RetrievedChunk],
    *,
    min_rrf_score: float = 0.015,
    min_vec_similarity: float = 0.12,
) -> bool:
    """Recommend abstention when no grounded evidence meets minimum quality thresholds."""
    if not retrieved_chunks:
        return True
    best = retrieved_chunks[0]
    if best.rrf_score < min_rrf_score:
        return True
    # Strong lexical match (fts_rank=1) counts even if vector similarity is modest.
    if best.fts_rank is not None and best.fts_rank <= 2:
        return False
    return (best.vec_similarity or 0.0) < min_vec_similarity
