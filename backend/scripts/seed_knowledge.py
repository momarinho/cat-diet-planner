import asyncio
from pathlib import Path

from app.core.config import get_settings
from app.db.session import AsyncSessionLocal
from app.rag.embeddings import get_embedding_provider
from app.rag.ingestion import ingest_guidelines_directory

GUIDELINES_DIR = Path(__file__).resolve().parents[1] / "data" / "guidelines"


async def main() -> None:
    settings = get_settings()
    embedder = get_embedding_provider(settings)
    async with AsyncSessionLocal() as session:
        summary = await ingest_guidelines_directory(session, GUIDELINES_DIR, embedder)
    print(
        f"Knowledge ingestion complete (model={embedder.model_name}, dim={embedder.dimension}): "
        f"inserted={summary.inserted}, reindexed={summary.reindexed}, "
        f"skipped={summary.skipped}, total_chunks={summary.total_chunks}."
    )


if __name__ == "__main__":
    asyncio.run(main())
