from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(tags=["health"])


class ProviderSummary(BaseModel):
    llm_provider: str
    llm_model: str
    embedding_provider: str
    embedding_model: str
    embedding_dim: int


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app: str
    env: str
    default_locale: str
    providers: ProviderSummary


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        env=settings.app_env,
        default_locale=settings.default_locale,
        providers=ProviderSummary(**settings.provider_summary()),
    )
