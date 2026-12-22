from datetime import date

from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.food import Food
from scripts.seed_catalog import seed_catalog


async def test_custom_food_creation_and_toxicity_block(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_catalog(db_session)

    # Toxic custom food must be rejected.
    bad_resp = await api_client.post(
        "/api/v1/foods",
        json={
            "name": "Patê Temperado",
            "category": "wet",
            "kcal_per_100g": 95.0,
            "ingredients_raw": "frango, água, cebola em pó",
            "is_complete_balanced": True,
        },
    )
    assert bad_resp.status_code == 400
    assert "TOXIC_INGREDIENT_IN_FOOD:onion" in bad_resp.json()["detail"]

    ok_resp = await api_client.post(
        "/api/v1/foods",
        json={
            "name": "Ração Artesanal Peixe Teste",
            "brand": "Tutor Lab",
            "category": "dry",
            "kcal_per_100g": 340.0,
            "protein_pct": 33.0,
            "phosphorus_pct": 0.68,
            "ingredients_raw": "peixe branco, aveia, taurina",
            "is_complete_balanced": True,
        },
    )
    assert ok_resp.status_code == 201
    created = ok_resp.json()
    slug = created["slug"]
    assert created["is_custom"] is True
    assert created["phosphorus_g_per_1000kcal"] == 2.0

    try:
        fetch_resp = await api_client.get(f"/api/v1/foods/{slug}")
        assert fetch_resp.status_code == 200
        assert fetch_resp.json()["is_custom"] is True
    finally:
        await db_session.execute(delete(Food).where(Food.slug == slug))
        await db_session.commit()


async def test_daily_log_transition_and_vet_report_flow(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_catalog(db_session)

    cat_resp = await api_client.post(
        "/api/v1/cats",
        json={
            "name": "Wave3Kitty",
            "sex": "female",
            "age_months": 36,
            "weight_kg": 4.2,
            "ideal_weight_kg": 4.0,
            "bcs": 5,
            "neutered": True,
            "activity_level": "moderate",
            "life_stage": "adult",
            "goal": "maintenance",
            "clinical_conditions": ["urinary"],
            "preferred_meals_per_day": 3,
        },
    )
    assert cat_resp.status_code == 201
    cat_id = cat_resp.json()["id"]

    try:
        # Weight records + plan
        await api_client.post(f"/api/v1/cats/{cat_id}/weights", json={"weight_kg": 4.4})
        await api_client.post(
            f"/api/v1/cats/{cat_id}/weights",
            json={"weight_kg": 4.2, "appetite": "poor", "vomit": "frequent"},
        )
        plan_resp = await api_client.post(
            f"/api/v1/cats/{cat_id}/plans",
            json={
                "name": "Plano Wave 3",
                "dry_food_slug": "dry-adult-salmon-360",
                "wet_food_slug": "wet-pouch-salmon-85",
                "dry_share_pct": 60,
                "meals_per_day": 3,
                "change_reason": "init",
                "activate": True,
            },
        )
        assert plan_resp.status_code == 201
        rev_id = plan_resp.json()["current_revision_id"]

        # Reject invalid leftover > served
        bad_log = await api_client.post(
            f"/api/v1/cats/{cat_id}/feeding-logs",
            json={
                "meal_number": 1,
                "food_slug": "dry-adult-salmon-360",
                "served_grams": 20.0,
                "leftover_grams": 25.0,
            },
        )
        assert bad_log.status_code == 422

        today = date.today().isoformat()
        log1 = await api_client.post(
            f"/api/v1/cats/{cat_id}/feeding-logs",
            json={
                "log_date": today,
                "meal_number": 1,
                "food_slug": "dry-adult-salmon-360",
                "served_grams": 20.0,
                "leftover_grams": 5.0,
                "plan_revision_id": rev_id,
                "appetite_note": "normal",
            },
        )
        assert log1.status_code == 201
        assert log1.json()["consumed_grams"] == 15.0
        assert log1.json()["consumed_pct"] == 75.0
        assert log1.json()["kcal_consumed"] == 54.0

        log2 = await api_client.post(
            f"/api/v1/cats/{cat_id}/feeding-logs",
            json={
                "log_date": today,
                "meal_number": 2,
                "food_slug": "wet-pouch-salmon-85",
                "served_grams": 30.0,
                "leftover_grams": 30.0,
                "appetite_note": "refused",
            },
        )
        assert log2.status_code == 201

        list_resp = await api_client.get(
            f"/api/v1/cats/{cat_id}/feeding-logs",
            params={"date": today},
        )
        assert list_resp.status_code == 200
        body = list_resp.json()
        assert body["total"] == 2
        assert body["daily_summary"]["total_served_grams"] == 50.0
        assert body["daily_summary"]["total_consumed_grams"] == 15.0
        assert body["daily_summary"]["adherence_pct"] == 30.0
        assert len(body["weekly_adherence"]) == 7

        # Delete second meal
        del_resp = await api_client.delete(
            f"/api/v1/cats/{cat_id}/feeding-logs/{log2.json()['id']}"
        )
        assert del_resp.status_code == 204

        # Transition schedule
        trans_resp = await api_client.post(
            "/api/v1/plans/transition-schedule",
            json={
                "target_kcal_per_day": 180.0,
                "old_food_slug": "dry-adult-salmon-360",
                "new_food_slug": "dry-neutered-indoor-chicken",
                "days": 7,
                "meals_per_day": 3,
            },
        )
        assert trans_resp.status_code == 200
        trans_body = trans_resp.json()
        assert len(trans_body["schedule"]) == 7
        assert trans_body["schedule"][-1]["new_share_pct"] == 100.0

        # Vet report (re-add refusal log briefly to confirm refusal count)
        await api_client.post(
            f"/api/v1/cats/{cat_id}/feeding-logs",
            json={
                "log_date": today,
                "meal_number": 3,
                "food_slug": "wet-pouch-salmon-85",
                "served_grams": 20.0,
                "leftover_grams": 20.0,
                "appetite_note": "refused",
            },
        )
        report_resp = await api_client.get(f"/api/v1/cats/{cat_id}/vet-report")
        assert report_resp.status_code == 200
        rep = report_resp.json()
        assert rep["cat"]["name"] == "Wave3Kitty"
        assert rep["active_plan"] is not None
        assert rep["weight_delta_kg"] == -0.2
        assert rep["has_high_alert"] is True
        assert rep["feeding_adherence_7d"]["total_meals_logged"] == 2
        assert rep["feeding_adherence_7d"]["days_with_refusal"] == 1
    finally:
        await api_client.delete(f"/api/v1/cats/{cat_id}")


async def test_parse_label_endpoint_extracts_and_flags_toxicity(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_catalog(db_session)

    resp = await api_client.post(
        "/api/v1/foods/parse-label",
        json={
            "raw_text": (
                "Patê Caseiro\n"
                "Ingredientes: frango, água, cebola em pó.\n"
                "Umidade: 78%\n"
                "Proteína bruta: 10,5%\n"
                "95 kcal/100g"
            )
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["ocr_used"] is False
    assert body["category"] == "wet"
    assert body["kcal_per_100g"] == 95.0
    assert body["protein_pct"] == 10.5
    assert body["toxic_detected"] is True
    assert "TOXIC_INGREDIENT_DETECTED" in body["warnings"]
    assert "REVIEW_REQUIRED_BEFORE_SAVE" in body["warnings"]

    empty_resp = await api_client.post("/api/v1/foods/parse-label", json={})
    assert empty_resp.status_code == 422

    bad_img = await api_client.post(
        "/api/v1/foods/parse-label",
        json={"image_base64": "R0lGODlhAQABAAAAACw="},
    )
    assert bad_img.status_code == 400
    assert bad_img.json()["detail"] == "UNSUPPORTED_IMAGE_FORMAT"
