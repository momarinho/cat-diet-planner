from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from scripts.seed_catalog import seed_catalog


async def test_foods_catalog_and_filters_from_db(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_catalog(db_session)

    all_resp = await api_client.get("/api/v1/foods")
    assert all_resp.status_code == 200
    assert all_resp.json()["total"] >= 18

    low_p_resp = await api_client.get(
        "/api/v1/foods",
        params={"max_phosphorus_per_1000kcal": 1.5, "complete_only": True},
    )
    assert low_p_resp.status_code == 200
    assert low_p_resp.json()["total"] >= 1
    assert all(item["phosphorus_g_per_1000kcal"] <= 1.5 for item in low_p_resp.json()["items"])

    no_chicken_resp = await api_client.get(
        "/api/v1/foods",
        params={"exclude_ingredient": "frango", "category": "dry"},
    )
    assert no_chicken_resp.status_code == 200
    assert all(
        "frango" not in (item["ingredients_raw"] or "").lower()
        for item in no_chicken_resp.json()["items"]
    )

    detail_resp = await api_client.get("/api/v1/foods/dry-adult-salmon-360")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["kcal_per_100g"] == 360.0

    missing_resp = await api_client.get("/api/v1/foods/does-not-exist")
    assert missing_resp.status_code == 404


async def test_toxic_endpoints_from_db(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_catalog(db_session)

    all_resp = await api_client.get("/api/v1/toxic-ingredients")
    assert all_resp.status_code == 200
    assert all_resp.json()["total"] >= 15

    search_resp = await api_client.get("/api/v1/toxic-ingredients", params={"q": "lirio"})
    assert search_resp.status_code == 200
    assert search_resp.json()["items"][0]["canonical_name"] == "lily"

    tox_resp = await api_client.post(
        "/api/v1/calculator/toxicity",
        json={"ingredient": "cebola em pó"},
    )
    assert tox_resp.status_code == 200
    body = tox_resp.json()
    assert body["is_toxic"] is True
    assert body["severity"] == "blocked_critical"
    assert "pt-BR" in body["clinical_effects"]
    assert "en" in body["recommended_action"]
