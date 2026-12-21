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
