import math

import pytest

from app.core.config import Settings
from app.rag.citations import extract_citation_keys, should_abstain, validate_citations
from app.rag.embeddings import FakeEmbeddingProvider, get_embedding_provider
from app.rag.ingestion import parse_guideline_markdown
from app.rag.retriever import RetrievedChunk


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


async def test_fake_embedding_is_deterministic_and_semantically_ordered() -> None:
    embedder = FakeEmbeddingProvider(dimension=768)
    vecs = await embedder.embed_texts(
        [
            "fósforo em gatos com doença renal crônica",
            "controle de fósforo para doença renal felina",
            "orçamento mensal de viagem para praia",
        ]
    )
    assert all(len(v) == 768 for v in vecs)
    sim_related = _cosine(vecs[0], vecs[1])
    sim_unrelated = _cosine(vecs[0], vecs[2])
    assert sim_related > sim_unrelated
    assert sim_related > 0.3

    repeat = await embedder.embed_texts(["fósforo em gatos com doença renal crônica"])
    assert repeat[0] == vecs[0]


def test_get_embedding_provider_requires_key_for_openai_compat() -> None:
    settings = Settings(
        embedding_provider="openai_compat", embedding_api_key=None, llm_api_key=None
    )
    with pytest.raises(ValueError, match="EMBEDDING_API_KEY"):
        get_embedding_provider(settings)


def test_parse_guideline_markdown_splits_sections() -> None:
    md = """---
source_key: test-guide-pt
source_org: WSAVA
title: "Guia Teste"
published_year: 2024
language: pt-BR
tags: ["energy", "rer"]
---

## Seção Um
Conteúdo da primeira seção.

## Seção Dois
Conteúdo da segunda seção.
"""
    parsed = parse_guideline_markdown(md)
    assert parsed.source_key == "test-guide-pt"
    assert parsed.source_org == "WSAVA"
    assert parsed.language == "pt-BR"
    assert len(parsed.chunks) == 2
    assert parsed.chunks[0].section_title == "Seção Um"
    assert parsed.chunks[1].section_title == "Seção Dois"


def test_citation_extraction_validation_and_abstention() -> None:
    chunks = [
        RetrievedChunk(
            chunk_id="c1",
            source_key="wsava-energy-requirements-pt",
            source_org="WSAVA",
            title="WSAVA",
            url=None,
            section_title="RER",
            content="RER = 70 * peso^0.75",
            language="pt-BR",
            tags=("energy",),
            fts_rank=1,
            vec_rank=1,
            vec_similarity=0.65,
            rrf_score=0.032,
        )
    ]
    cited = extract_citation_keys(
        "Use [wsava-energy-requirements-pt] e nunca [fake-source-999] "
        "ou [wsava-energy-requirements-pt]."
    )
    assert cited == ["wsava-energy-requirements-pt", "fake-source-999"]

    validation = validate_citations(cited, chunks)
    assert validation.valid_keys == ("wsava-energy-requirements-pt",)
    assert validation.invalid_keys == ("fake-source-999",)
    assert validation.all_valid is False

    assert should_abstain(chunks, min_rrf_score=0.015) is False
    assert should_abstain([], min_rrf_score=0.015) is True

    weak = [
        RetrievedChunk(
            chunk_id="c2",
            source_key="x",
            source_org="WSAVA",
            title="x",
            url=None,
            section_title=None,
            content="x",
            language="pt-BR",
            tags=(),
            fts_rank=None,
            vec_rank=1,
            vec_similarity=0.05,
            rrf_score=0.016,
        )
    ]
    assert should_abstain(weak, min_rrf_score=0.015, min_vec_similarity=0.12) is True
