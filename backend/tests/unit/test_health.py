from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import app


async def test_root_health_returns_ok() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["default_locale"] == "pt-BR"
    assert payload["providers"]["llm_provider"] == "fake"
    assert payload["providers"]["embedding_provider"] == "fake"
    assert payload["providers"]["embedding_dim"] == 768


async def test_api_v1_health_returns_ok() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_settings_empty_base_url_normalized_to_none() -> None:
    settings = Settings(llm_base_url="   ", embedding_base_url="")
    assert settings.llm_base_url is None
    assert settings.embedding_base_url is None


def test_provider_summary_excludes_secrets() -> None:
    settings = Settings(
        llm_provider="openai_compat",
        llm_api_key="super-secret-value",
        embedding_provider="ollama",
        embedding_api_key="another-secret",
    )
    summary = settings.provider_summary()
    assert "super-secret-value" not in str(summary)
    assert "another-secret" not in str(summary)
    assert summary["llm_provider"] == "openai_compat"
    assert summary["embedding_provider"] == "ollama"
