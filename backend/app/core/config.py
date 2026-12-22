from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SupportedLocale = Literal["pt-BR", "en"]
LLMProviderName = Literal["openai_compat", "anthropic", "fake"]
EmbeddingProviderName = Literal["openai_compat", "ollama", "fake"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "CatDiet Planner API"
    app_env: Literal["development", "test", "production"] = "development"
    app_debug: bool = True
    default_locale: SupportedLocale = "pt-BR"
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ]
    )

    # Database
    database_url: str = "postgresql+asyncpg://catdiet:catdiet_dev@localhost:5432/catdiet"

    # LLM Provider (chat + tool calling)
    llm_provider: LLMProviderName = "fake"
    llm_model: str = "fake-deterministic-v1"
    llm_api_key: SecretStr | None = None
    llm_base_url: str | None = None

    # Embeddings Provider (decoupled from LLM)
    embedding_provider: EmbeddingProviderName = "fake"
    embedding_model: str = "fake-embedding-768"
    embedding_api_key: SecretStr | None = None
    embedding_base_url: str | None = None
    embedding_dim: int = Field(default=768, ge=64, le=4096)

    # RAG thresholds
    rag_rrf_k: int = Field(default=60, ge=1)
    rag_top_k: int = Field(default=5, ge=1, le=20)
    rag_min_rrf_score: float = Field(default=0.015, ge=0.0)

    @field_validator("llm_base_url", "embedding_base_url", mode="before")
    @classmethod
    def empty_str_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    def provider_summary(self) -> dict[str, str | int]:
        return {
            "llm_provider": self.llm_provider,
            "llm_model": self.llm_model,
            "embedding_provider": self.embedding_provider,
            "embedding_model": self.embedding_model,
            "embedding_dim": self.embedding_dim,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
