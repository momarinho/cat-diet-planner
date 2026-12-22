from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.db.session import get_db
from app.rag.citations import should_abstain
from app.rag.embeddings import get_embedding_provider
from app.rag.ingestion import check_embedding_consistency
from app.rag.retriever import hybrid_search
from app.schemas.knowledge import (
    KnowledgeDocumentListResponse,
    KnowledgeDocumentSummary,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    RetrievedChunkResponse,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.post("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    payload: KnowledgeSearchRequest,
    session: DbSession,
) -> KnowledgeSearchResponse:
    settings = get_settings()
    embedder = get_embedding_provider(settings)
    mismatches = await check_embedding_consistency(session, embedder)
    top_k = payload.top_k if payload.top_k is not None else settings.rag_top_k

    chunks = await hybrid_search(
        session,
        query=payload.query,
        embedder=embedder,
        language=payload.language,
        include_cross_lingual=payload.include_cross_lingual,
        top_k=top_k,
        rrf_k=settings.rag_rrf_k,
        tags=payload.tags,
    )
    abstain = should_abstain(chunks, min_rrf_score=settings.rag_min_rrf_score)

    return KnowledgeSearchResponse(
        query=payload.query,
        language=payload.language,
        embedding_model=embedder.model_name,
        embedding_dim=embedder.dimension,
        embedding_mismatches=mismatches,
        abstain_recommended=abstain,
        items=[
            RetrievedChunkResponse(
                chunk_id=chunk.chunk_id,
                source_key=chunk.source_key,
                source_org=chunk.source_org,
                title=chunk.title,
                url=chunk.url,
                section_title=chunk.section_title,
                content=chunk.content,
                language=chunk.language,
                tags=list(chunk.tags),
                fts_rank=chunk.fts_rank,
                vec_rank=chunk.vec_rank,
                vec_similarity=chunk.vec_similarity,
                rrf_score=chunk.rrf_score,
            )
            for chunk in chunks
        ],
    )


@router.get("/documents", response_model=KnowledgeDocumentListResponse)
async def list_knowledge_documents(session: DbSession) -> KnowledgeDocumentListResponse:
    stmt = (
        select(
            KnowledgeDocument,
            func.count(KnowledgeChunk.id).label("chunk_count"),
        )
        .outerjoin(KnowledgeChunk, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .group_by(KnowledgeDocument.id)
        .order_by(KnowledgeDocument.source_org.asc(), KnowledgeDocument.source_key.asc())
    )
    rows = (await session.execute(stmt)).all()
    items = [
        KnowledgeDocumentSummary(
            source_key=doc.source_key,
            source_org=doc.source_org,
            title=doc.title,
            url=doc.url,
            published_year=doc.published_year,
            embedding_model=doc.embedding_model,
            embedding_dim=doc.embedding_dim,
            chunk_count=int(chunk_count),
            ingested_at=doc.ingested_at,
        )
        for doc, chunk_count in rows
    ]
    return KnowledgeDocumentListResponse(items=items, total=len(items))
