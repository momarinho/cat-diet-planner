from pathlib import Path

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.rag.embeddings import FakeEmbeddingProvider
from app.rag.ingestion import check_embedding_consistency, ingest_guidelines_directory

GUIDELINES_DIR = Path(__file__).resolve().parents[2] / "data" / "guidelines"


async def test_knowledge_ingestion_is_idempotent_and_detects_model_swap(
    db_session: AsyncSession,
) -> None:
    embedder = FakeEmbeddingProvider(model_name="fake-embedding-768", dimension=768)
    await ingest_guidelines_directory(db_session, GUIDELINES_DIR, embedder)
    second = await ingest_guidelines_directory(db_session, GUIDELINES_DIR, embedder)

    assert second.inserted == 0
    assert second.reindexed == 0
    assert second.skipped == 8

    doc_count = (await db_session.execute(select(func.count(KnowledgeDocument.id)))).scalar_one()
    chunk_count = (await db_session.execute(select(func.count(KnowledgeChunk.id)))).scalar_one()
    assert doc_count == 8
    assert chunk_count == 24

    # Detect mismatch if embedding model changes without re-indexing.
    other_embedder = FakeEmbeddingProvider(model_name="other-model-768", dimension=768)
    mismatched = await check_embedding_consistency(db_session, other_embedder)
    assert len(mismatched) == 8

    # Restoring canonical fake embedder matches stored metadata.
    assert await check_embedding_consistency(db_session, embedder) == []


async def test_hybrid_search_api_bilingual_and_abstention(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    embedder = FakeEmbeddingProvider(model_name="fake-embedding-768", dimension=768)
    await ingest_guidelines_directory(db_session, GUIDELINES_DIR, embedder)

    docs_resp = await api_client.get("/api/v1/knowledge/documents")
    assert docs_resp.status_code == 200
    assert docs_resp.json()["total"] == 8

    # PT-BR: phosphorus / renal query
    pt_resp = await api_client.post(
        "/api/v1/knowledge/search",
        json={"query": "fósforo doença renal crônica DRC", "language": "pt-BR", "top_k": 3},
    )
    assert pt_resp.status_code == 200
    pt_body = pt_resp.json()
    assert pt_body["abstain_recommended"] is False
    assert pt_body["embedding_mismatches"] == []
    assert pt_body["items"][0]["source_key"] == "aafco-phosphorus-renal-pt"

    # EN: lily / onion toxicity query
    en_resp = await api_client.post(
        "/api/v1/knowledge/search",
        json={"query": "lily kidney failure onion hemolytic anemia", "language": "en", "top_k": 3},
    )
    assert en_resp.status_code == 200
    en_body = en_resp.json()
    assert en_body["abstain_recommended"] is False
    assert en_body["items"][0]["source_key"] == "aspca-toxicology-summary-en"

    # Out-of-domain query -> should recommend abstention
    oob_resp = await api_client.post(
        "/api/v1/knowledge/search",
        json={"query": "dosagem de amoxicilina antibiótico criptomoedas", "language": "pt-BR"},
    )
    assert oob_resp.status_code == 200
    assert oob_resp.json()["abstain_recommended"] is True


async def test_hybrid_search_cross_lingual_keeps_native_first(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    embedder = FakeEmbeddingProvider(model_name="fake-embedding-768", dimension=768)
    await ingest_guidelines_directory(db_session, GUIDELINES_DIR, embedder)

    resp = await api_client.post(
        "/api/v1/knowledge/search",
        json={
            "query": "fósforo renal kidney CKD phosphorus",
            "language": "pt-BR",
            "top_k": 6,
            "include_cross_lingual": True,
        },
    )
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) >= 2
    assert items[0]["language"] == "pt-BR"
    languages = {item["language"] for item in items}
    assert "en" in languages
