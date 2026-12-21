import hashlib
import math
from typing import Protocol

import httpx

from app.core.config import Settings
from app.domain.toxicity import normalize_text


class EmbeddingProvider(Protocol):
    @property
    def model_name(self) -> str: ...

    @property
    def dimension(self) -> int: ...

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


class FakeEmbeddingProvider:
    """Deterministic local embedding provider using hashed token & bigram projections.

    Produces L2-normalized vectors of fixed dimension with meaningful cosine similarity
    for overlapping terms, enabling offline/CI hybrid RAG tests with zero API cost.
    """

    def __init__(self, model_name: str = "fake-embedding-768", dimension: int = 768) -> None:
        self._model_name = model_name
        self._dimension = dimension

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        return self._dimension

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self._dimension
        tokens = normalize_text(text).split()
        if not tokens:
            return vec

        features: list[tuple[str, float]] = [(tok, 1.0) for tok in tokens]
        for idx in range(len(tokens) - 1):
            features.append((f"{tokens[idx]}_{tokens[idx + 1]}", 1.25))
        # Character 4-grams help bridge minor morphological variations (e.g. renal/renais).
        for tok in tokens:
            if len(tok) >= 4:
                for pos in range(len(tok) - 3):
                    features.append((f"#{tok[pos : pos + 4]}", 0.35))

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "big") % self._dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign * weight

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [v / norm for v in vec]
        return vec

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]


class OpenAICompatEmbeddingProvider:
    """OpenAI-compatible /embeddings adapter (OpenAI, Gemini compat, OpenRouter, vLLM)."""

    def __init__(
        self,
        *,
        model_name: str,
        api_key: str,
        dimension: int,
        base_url: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._model_name = model_name
        self._api_key = api_key
        self._dimension = dimension
        self._base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self._timeout = timeout_seconds

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        return self._dimension

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        url = f"{self._base_url}/embeddings"
        headers = {"Authorization": f"Bearer {self._api_key}"}
        payload: dict[str, object] = {
            "model": self._model_name,
            "input": texts,
            "dimensions": self._dimension,
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()

        items = sorted(data["data"], key=lambda item: item["index"])
        vectors: list[list[float]] = [list(item["embedding"]) for item in items]
        for vec in vectors:
            if len(vec) != self._dimension:
                raise ValueError(
                    f"Embedding dimension mismatch: expected {self._dimension}, got {len(vec)}"
                )
        return vectors


class OllamaEmbeddingProvider:
    """Local Ollama /api/embed adapter."""

    def __init__(
        self,
        *,
        model_name: str,
        dimension: int,
        base_url: str | None = None,
        timeout_seconds: float = 60.0,
    ) -> None:
        self._model_name = model_name
        self._dimension = dimension
        self._base_url = (base_url or "http://localhost:11434").rstrip("/")
        self._timeout = timeout_seconds

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        return self._dimension

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        url = f"{self._base_url}/api/embed"
        payload = {"model": self._model_name, "input": texts}
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()

        vectors: list[list[float]] = [list(vec) for vec in data["embeddings"]]
        for vec in vectors:
            if len(vec) != self._dimension:
                raise ValueError(
                    f"Embedding dimension mismatch: expected {self._dimension}, got {len(vec)}"
                )
        return vectors


def get_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "fake":
        return FakeEmbeddingProvider(
            model_name=settings.embedding_model,
            dimension=settings.embedding_dim,
        )
    if settings.embedding_provider == "ollama":
        return OllamaEmbeddingProvider(
            model_name=settings.embedding_model,
            dimension=settings.embedding_dim,
            base_url=settings.embedding_base_url,
        )
    api_key = settings.embedding_api_key or settings.llm_api_key
    if api_key is None or not api_key.get_secret_value().strip():
        raise ValueError(
            "EMBEDDING_API_KEY (or LLM_API_KEY) is required when EMBEDDING_PROVIDER=openai_compat"
        )
    return OpenAICompatEmbeddingProvider(
        model_name=settings.embedding_model,
        api_key=api_key.get_secret_value(),
        dimension=settings.embedding_dim,
        base_url=settings.embedding_base_url,
    )
