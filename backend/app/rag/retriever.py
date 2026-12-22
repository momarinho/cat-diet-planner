from dataclasses import dataclass
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.rag.embeddings import EmbeddingProvider

SearchLocale = Literal["pt-BR", "en"]


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    source_key: str
    source_org: str
    title: str
    url: str | None
    section_title: str | None
    content: str
    language: str
    tags: tuple[str, ...]
    fts_rank: int | None
    vec_rank: int | None
    vec_similarity: float | None
    rrf_score: float


def _pg_ts_config(language: str) -> str:
    return "english" if language == "en" else "portuguese"


@dataclass
class _MergedEntry:
    chunk: KnowledgeChunk
    doc: KnowledgeDocument
    fts_rank: int | None = None
    vec_rank: int | None = None
    vec_similarity: float | None = None
    rrf_score: float = 0.0


def fuse_rrf(
    *,
    fts_rows: list[tuple[KnowledgeChunk, KnowledgeDocument, float]],
    vec_rows: list[tuple[KnowledgeChunk, KnowledgeDocument, float]],
    rrf_k: int,
    top_k: int,
) -> list[RetrievedChunk]:
    """Combine FTS and vector rankings via Reciprocal Rank Fusion."""
    merged: dict[str, _MergedEntry] = {}

    for rank, (chunk, doc, _score) in enumerate(fts_rows, start=1):
        cid = str(chunk.id)
        entry = merged.get(cid)
        if entry is None:
            entry = _MergedEntry(chunk=chunk, doc=doc)
            merged[cid] = entry
        entry.fts_rank = rank
        entry.rrf_score += 1.0 / (rrf_k + rank)

    for rank, (chunk, doc, distance) in enumerate(vec_rows, start=1):
        cid = str(chunk.id)
        similarity = max(0.0, min(1.0, 1.0 - float(distance)))
        entry = merged.get(cid)
        if entry is None:
            entry = _MergedEntry(chunk=chunk, doc=doc)
            merged[cid] = entry
        entry.vec_rank = rank
        entry.vec_similarity = round(similarity, 4)
        entry.rrf_score += 1.0 / (rrf_k + rank)

    results = [
        RetrievedChunk(
            chunk_id=cid,
            source_key=entry.doc.source_key,
            source_org=entry.doc.source_org,
            title=entry.doc.title,
            url=entry.doc.url,
            section_title=entry.chunk.section_title,
            content=entry.chunk.content,
            language=entry.chunk.language,
            tags=tuple(entry.chunk.tags),
            fts_rank=entry.fts_rank,
            vec_rank=entry.vec_rank,
            vec_similarity=entry.vec_similarity,
            rrf_score=round(entry.rrf_score, 5),
        )
        for cid, entry in merged.items()
    ]

    results.sort(
        key=lambda item: (item.rrf_score, item.vec_similarity or 0.0),
        reverse=True,
    )
    return results[:top_k]


async def hybrid_search(
    session: AsyncSession,
    *,
    query: str,
    embedder: EmbeddingProvider,
    language: SearchLocale = "pt-BR",
    include_cross_lingual: bool = False,
    top_k: int = 5,
    rrf_k: int = 60,
    candidate_limit: int = 10,
    min_vec_similarity: float = 0.08,
    tags: list[str] | None = None,
) -> list[RetrievedChunk]:
    """Run PostgreSQL FTS + pgvector cosine search and fuse via RRF.

    When include_cross_lingual=True, also searches the companion language (en <-> pt-BR)
    and boosts primary-language matches slightly so native evidence stays preferred.
    """
    cleaned_query = query.strip()
    if not cleaned_query:
        return []

    ts_config = _pg_ts_config(language)
    ts_query = func.plainto_tsquery(ts_config, cleaned_query)
    fts_score = func.ts_rank_cd(KnowledgeChunk.tsv, ts_query)

    fts_stmt = (
        select(KnowledgeChunk, KnowledgeDocument, fts_score.label("fts_score"))
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .where(
            KnowledgeChunk.language == language,
            KnowledgeChunk.tsv.op("@@")(ts_query),
        )
        .order_by(fts_score.desc())
        .limit(candidate_limit)
    )
    if tags:
        fts_stmt = fts_stmt.where(KnowledgeChunk.tags.overlap(tags))

    fts_result = (await session.execute(fts_stmt)).all()
    fts_rows = [(row[0], row[1], float(row[2])) for row in fts_result]

    query_vector = (await embedder.embed_texts([cleaned_query]))[0]
    distance_expr = KnowledgeChunk.embedding.cosine_distance(query_vector)
    vec_stmt = (
        select(KnowledgeChunk, KnowledgeDocument, distance_expr.label("distance"))
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .where(KnowledgeChunk.language == language)
        .order_by(distance_expr.asc())
        .limit(candidate_limit)
    )
    if tags:
        vec_stmt = vec_stmt.where(KnowledgeChunk.tags.overlap(tags))

    vec_result = (await session.execute(vec_stmt)).all()
    vec_rows = [
        (row[0], row[1], float(row[2]))
        for row in vec_result
        if (1.0 - float(row[2])) >= min_vec_similarity
    ]

    primary_results = fuse_rrf(fts_rows=fts_rows, vec_rows=vec_rows, rrf_k=rrf_k, top_k=top_k)
    if not include_cross_lingual:
        return primary_results

    secondary_lang: SearchLocale = "en" if language == "pt-BR" else "pt-BR"
    sec_ts_query = func.plainto_tsquery(_pg_ts_config(secondary_lang), cleaned_query)
    sec_fts_score = func.ts_rank_cd(KnowledgeChunk.tsv, sec_ts_query)
    sec_fts_stmt = (
        select(KnowledgeChunk, KnowledgeDocument, sec_fts_score.label("fts_score"))
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .where(
            KnowledgeChunk.language == secondary_lang,
            KnowledgeChunk.tsv.op("@@")(sec_ts_query),
        )
        .order_by(sec_fts_score.desc())
        .limit(candidate_limit)
    )
    if tags:
        sec_fts_stmt = sec_fts_stmt.where(KnowledgeChunk.tags.overlap(tags))
    sec_fts_res = (await session.execute(sec_fts_stmt)).all()
    sec_fts_rows = [(row[0], row[1], float(row[2])) for row in sec_fts_res]

    sec_vec_stmt = (
        select(KnowledgeChunk, KnowledgeDocument, distance_expr.label("distance"))
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .where(KnowledgeChunk.language == secondary_lang)
        .order_by(distance_expr.asc())
        .limit(candidate_limit)
    )
    if tags:
        sec_vec_stmt = sec_vec_stmt.where(KnowledgeChunk.tags.overlap(tags))
    sec_vec_res = (await session.execute(sec_vec_stmt)).all()
    sec_vec_rows = [
        (row[0], row[1], float(row[2]))
        for row in sec_vec_res
        if (1.0 - float(row[2])) >= min_vec_similarity
    ]

    secondary_results = fuse_rrf(
        fts_rows=sec_fts_rows,
        vec_rows=sec_vec_rows,
        rrf_k=rrf_k,
        top_k=top_k,
    )
    # Apply gentle cross-lingual discount (0.85x) so native matches win ties.
    discounted_secondary = [
        RetrievedChunk(
            chunk_id=c.chunk_id,
            source_key=c.source_key,
            source_org=c.source_org,
            title=c.title,
            url=c.url,
            section_title=c.section_title,
            content=c.content,
            language=c.language,
            tags=c.tags,
            fts_rank=c.fts_rank,
            vec_rank=c.vec_rank,
            vec_similarity=c.vec_similarity,
            rrf_score=round(c.rrf_score * 0.85, 5),
        )
        for c in secondary_results
    ]
    combined = primary_results + discounted_secondary
    combined.sort(
        key=lambda item: (item.rrf_score, item.vec_similarity or 0.0),
        reverse=True,
    )
    return combined[:top_k]
