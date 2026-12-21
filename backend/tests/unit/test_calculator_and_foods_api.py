from httpx import ASGITransport, AsyncClient

from app.main import app


async def test_calculator_energy_endpoint() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/calculator/energy",
            json={
                "weight_kg": 4.8,
                "ideal_weight_kg": 4.2,
                "life_stage": "adult",
                "neutered": True,
                "bcs": 7,
                "goal": "loss",
                "activity_level": "sedentary",
            },
        )
    assert response.status_code == 200
    body = response.json()
    assert body["rer_kcal"] == 205.4
    assert body["der_kcal"] == 164.3
    assert body["basis_weight_source"] == "ideal"


async def test_calculator_energy_validation_422() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/calculator/energy",
            json={"weight_kg": 0.1, "life_stage": "adult", "neutered": True},
        )
    assert response.status_code == 422


async def test_calculator_mixed_feeding_endpoint() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/calculator/mixed-feeding",
            json={
                "target_kcal": 164.3,
                "dry_food_kcal_per_100g": 360.0,
                "wet_food_kcal_per_100g": 85.0,
                "dry_share_pct": 65.0,
                "meals_per_day": 3,
            },
        )
    assert response.status_code == 200
    body = response.json()
    assert body["dry_grams_per_day"] == 29.7
    assert body["wet_grams_per_day"] == 67.7


async def test_calculator_toxicity_endpoint_returns_bilingual_guidance() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/calculator/toxicity",
            json={"ingredient": "cebola em pó"},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["is_toxic"] is True
    assert body["severity"] == "blocked_critical"
    assert "pt-BR" in body["clinical_effects"]
    assert "en" in body["recommended_action"]


async def test_foods_catalog_and_filters() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        all_resp = await client.get("/api/v1/foods")
        assert all_resp.status_code == 200
        assert all_resp.json()["total"] == 18

        low_p_resp = await client.get(
            "/api/v1/foods",
            params={"max_phosphorus_per_1000kcal": 1.5, "complete_only": True},
        )
        assert low_p_resp.status_code == 200
        assert low_p_resp.json()["total"] >= 1
        assert all(item["phosphorus_g_per_1000kcal"] <= 1.5 for item in low_p_resp.json()["items"])

        no_chicken_resp = await client.get(
            "/api/v1/foods",
            params={"exclude_ingredient": "frango", "category": "dry"},
        )
        assert no_chicken_resp.status_code == 200
        assert all(
            "frango" not in (item["ingredients_raw"] or "").lower()
            for item in no_chicken_resp.json()["items"]
        )

        detail_resp = await client.get("/api/v1/foods/dry-adult-salmon-360")
        assert detail_resp.status_code == 200
        assert detail_resp.json()["kcal_per_100g"] == 360.0

        missing_resp = await client.get("/api/v1/foods/does-not-exist")
        assert missing_resp.status_code == 404


async def test_toxic_ingredients_list_endpoint() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        all_resp = await client.get("/api/v1/toxic-ingredients")
        assert all_resp.status_code == 200
        assert all_resp.json()["total"] == 15

        search_resp = await client.get("/api/v1/toxic-ingredients", params={"q": "lirio"})
        assert search_resp.status_code == 200
        assert search_resp.json()["items"][0]["canonical_name"] == "lily"
