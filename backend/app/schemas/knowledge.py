from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    language: Literal["pt-BR", "en"] = "pt-BR"
    include_cross_lingual: bool = False
    top_k: int | None = Field(default=None, ge=1, le=20)
    tags: list[str] | None = None


class RetrievedChunkResponse(BaseModel):
    chunk_id: str
    source_key: str
    source_org: str
    title: str
    url: str | None
    section_title: str | None
    content: str
    language: str
    tags: list[str]
    fts_rank: int | None
    vec_rank: int | None
    vec_similarity: float | None
    rrf_score: float


class KnowledgeSearchResponse(BaseModel):
    query: str
    language: str
    embedding_model: str
    embedding_dim: int
    embedding_mismatches: list[str]
    abstain_recommended: bool
    items: list[RetrievedChunkResponse]


class KnowledgeDocumentSummary(BaseModel):
    source_key: str
    source_org: str
    title: str
    url: str | None
    published_year: int | None
    embedding_model: str
    embedding_dim: int
    chunk_count: int
    ingested_at: datetime


class KnowledgeDocumentListResponse(BaseModel):
    items: list[KnowledgeDocumentSummary]
    total: int
