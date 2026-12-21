import asyncio
import hashlib
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.rag.embeddings import EmbeddingProvider

SourceOrg = Literal["WSAVA", "FEDIAF", "AAFCO", "TOXICOLOGY", "FOOD_LABEL"]

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)
_SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)


@dataclass(frozen=True)
class ParsedChunk:
    chunk_index: int
    section_title: str
    content: str


@dataclass(frozen=True)
class ParsedGuideline:
    source_key: str
    source_org: SourceOrg
    title: str
    url: str | None
    published_year: int | None
    language: Literal["pt-BR", "en"]
    tags: tuple[str, ...]
    raw_content: str
    chunks: tuple[ParsedChunk, ...]


@dataclass(frozen=True)
class IngestionSummary:
    inserted: int
    reindexed: int
    skipped: int
    total_chunks: int


def parse_guideline_markdown(text: str) -> ParsedGuideline:
    match = _FRONTMATTER_RE.match(text.strip())
    if match is None:
        raise ValueError("Guideline Markdown file must start with YAML frontmatter (---)")

    frontmatter_raw, body = match.group(1), match.group(2).strip()
    meta = yaml.safe_load(frontmatter_raw)
    if not isinstance(meta, dict):
        raise ValueError("Invalid YAML frontmatter")

    source_key = str(meta["source_key"])
    source_org = str(meta["source_org"])
    if source_org not in {"WSAVA", "FEDIAF", "AAFCO", "TOXICOLOGY", "FOOD_LABEL"}:
        raise ValueError(f"Unsupported source_org: {source_org}")

    language = str(meta.get("language", "pt-BR"))
    if language not in {"pt-BR", "en"}:
        raise ValueError(f"Unsupported language: {language}")

    chunks = split_markdown_sections(body)
    if not chunks:
        raise ValueError(f"No content chunks found for {source_key}")

    raw_tags = meta.get("tags") or []
    tags = tuple(str(tag) for tag in raw_tags)

    return ParsedGuideline(
        source_key=source_key,
        source_org=source_org,  # type: ignore[arg-type]
        title=str(meta["title"]),
        url=str(meta["url"]) if meta.get("url") else None,
        published_year=int(meta["published_year"]) if meta.get("published_year") else None,
        language=language,  # type: ignore[arg-type]
        tags=tags,
        raw_content=text.strip(),
        chunks=tuple(chunks),
    )


def split_markdown_sections(body: str) -> list[ParsedChunk]:
    """Split Markdown body by level-2 headings (## ...) preserving section titles."""
    matches = list(_SECTION_RE.finditer(body))
    if not matches:
        cleaned = body.strip()
        return (
            [ParsedChunk(chunk_index=0, section_title="Overview", content=cleaned)]
            if cleaned
            else []
        )

    chunks: list[ParsedChunk] = []
    for idx, heading_match in enumerate(matches):
        title = heading_match.group(1).strip()
        start = heading_match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        content = body[start:end].strip()
        if content:
            chunks.append(
                ParsedChunk(chunk_index=len(chunks), section_title=title, content=content)
            )
    return chunks


def compute_version_hash(guideline: ParsedGuideline) -> str:
    return hashlib.sha256(guideline.raw_content.encode("utf-8")).hexdigest()


def _load_guidelines(directory: Path) -> list[ParsedGuideline]:
    files = sorted(directory.glob("*.md"))
    return [parse_guideline_markdown(path.read_text(encoding="utf-8")) for path in files]


async def ingest_guidelines_directory(
    session: AsyncSession,
    directory: Path,
    embedder: EmbeddingProvider,
) -> IngestionSummary:
    guidelines = await asyncio.to_thread(_load_guidelines, directory)
    inserted = 0
    reindexed = 0
    skipped = 0
    total_chunks = 0

    for guideline in guidelines:
        version_hash = compute_version_hash(guideline)

        existing = (
            await session.execute(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.source_key == guideline.source_key
                )
            )
        ).scalar_one_or_none()

        if (
            existing is not None
            and existing.version_hash == version_hash
            and existing.embedding_model == embedder.model_name
            and existing.embedding_dim == embedder.dimension
        ):
            skipped += 1
            total_chunks += len(guideline.chunks)
            continue

        texts_to_embed = [f"{chunk.section_title}\n{chunk.content}" for chunk in guideline.chunks]
        vectors = await embedder.embed_texts(texts_to_embed)

        if existing is None:
            doc = KnowledgeDocument(
                id=uuid.uuid4(),
                source_key=guideline.source_key,
                source_org=guideline.source_org,
                title=guideline.title,
                url=guideline.url,
                published_year=guideline.published_year,
                version_hash=version_hash,
                embedding_model=embedder.model_name,
                embedding_dim=embedder.dimension,
            )
            session.add(doc)
            await session.flush()
            inserted += 1
        else:
            doc = existing
            doc.source_org = guideline.source_org
            doc.title = guideline.title
            doc.url = guideline.url
            doc.published_year = guideline.published_year
            doc.version_hash = version_hash
            doc.embedding_model = embedder.model_name
            doc.embedding_dim = embedder.dimension
            await session.execute(
                delete(KnowledgeChunk).where(KnowledgeChunk.document_id == doc.id)
            )
            reindexed += 1

        for chunk, vector in zip(guideline.chunks, vectors, strict=True):
            session.add(
                KnowledgeChunk(
                    id=uuid.uuid4(),
                    document_id=doc.id,
                    chunk_index=chunk.chunk_index,
                    section_title=chunk.section_title,
                    content=chunk.content,
                    language=guideline.language,
                    tags=list(guideline.tags),
                    embedding=vector,
                )
            )
        total_chunks += len(guideline.chunks)

    await session.commit()
    return IngestionSummary(
        inserted=inserted,
        reindexed=reindexed,
        skipped=skipped,
        total_chunks=total_chunks,
    )


async def check_embedding_consistency(
    session: AsyncSession,
    embedder: EmbeddingProvider,
) -> list[str]:
    """Return source_keys whose stored embeddings do not match the active embedder."""
    rows = (
        await session.execute(
            select(
                KnowledgeDocument.source_key,
                KnowledgeDocument.embedding_model,
                KnowledgeDocument.embedding_dim,
            )
        )
    ).all()
    mismatched: list[str] = []
    for source_key, stored_model, stored_dim in rows:
        if stored_model != embedder.model_name or stored_dim != embedder.dimension:
            mismatched.append(str(source_key))
    return mismatched
