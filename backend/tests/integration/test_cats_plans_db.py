import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.food import Food, ToxicIngredient
from scripts.seed_catalog import seed_catalog


async def test_seed_catalog_is_idempotent(db_session: AsyncSession) -> None:
    await seed_catalog(db_session)
    await seed_catalog(db_session)

    food_count = (await db_session.execute(select(func.count(Food.id)))).scalar_one()
    toxic_count = (await db_session.execute(select(func.count(ToxicIngredient.id)))).scalar_one()
    assert food_count >= 18
    assert toxic_count >= 15


async def test_full_cat_weight_plan_revision_and_rollback_flow(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_catalog(db_session)

    # 1. Create cat (Milo profile)
    create_resp = await api_client.post(
        "/api/v1/cats",
        json={
            "name": "Milo",
            "avatar_key": "orange_tabby",
            "sex": "male",
            "breed": "SRD",
            "age_months": 48,
            "weight_kg": 4.9,
            "ideal_weight_kg": 4.2,
            "bcs": 7,
            "neutered": True,
            "activity_level": "sedentary",
            "life_stage": "adult",
            "goal": "loss",
            "clinical_conditions": ["urinary"],
            "restrictions": ["frango"],
            "preferred_meals_per_day": 3,
        },
    )
    assert create_resp.status_code == 201
    cat_id = create_resp.json()["id"]

    try:
        # 2. Add two weight check-ins (older normal, newer reduced appetite -> watch alert)
        older_ts = (datetime.now(UTC) - timedelta(days=7)).isoformat()
        newer_ts = datetime.now(UTC).isoformat()

        w1 = await api_client.post(
            f"/api/v1/cats/{cat_id}/weights",
            json={"recorded_at": older_ts, "weight_kg": 4.85, "appetite": "normal"},
        )
        assert w1.status_code == 201
        assert w1.json()["clinical_alert_level"] == "none"

        w2 = await api_client.post(
            f"/api/v1/cats/{cat_id}/weights",
            json={
                "recorded_at": newer_ts,
                "weight_kg": 4.8,
                "context": "fasting",
                "appetite": "reduced",
            },
        )
        assert w2.status_code == 201
        assert w2.json()["clinical_alert_level"] == "watch"

        cat_after = await api_client.get(f"/api/v1/cats/{cat_id}")
        assert cat_after.status_code == 200
        assert cat_after.json()["weight_kg"] == 4.8

        weights = await api_client.get(f"/api/v1/cats/{cat_id}/weights")
        assert weights.status_code == 200
        assert weights.json()["total"] == 2
        assert weights.json()["items"][0]["weight_kg"] == 4.8

        # 3. Deterministic preview
        preview = await api_client.post(
            "/api/v1/plans/preview",
            json={
                "cat_id": cat_id,
                "dry_food_slug": "dry-adult-salmon-360",
                "wet_food_slug": "wet-pouch-salmon-85",
                "dry_share_pct": 65.0,
            },
        )
        assert preview.status_code == 200
        pbody = preview.json()
        assert pbody["rer_kcal"] == 205.4
        assert pbody["target_kcal_per_day"] == 164.3
        assert "CHRONIC_CONDITION_VET_SUPERVISION" in pbody["safety_warnings"]

        # 4. Create plan v1 (active)
        plan_resp = await api_client.post(
            f"/api/v1/cats/{cat_id}/plans",
            json={
                "name": "Plano perda gradual",
                "dry_food_slug": "dry-adult-salmon-360",
                "wet_food_slug": "wet-pouch-salmon-85",
                "dry_share_pct": 65.0,
                "change_reason": "Plano inicial 65/35",
                "actor_type": "user",
                "activate": True,
            },
        )
        assert plan_resp.status_code == 201
        plan = plan_resp.json()
        plan_id = plan["id"]
        assert plan["is_active"] is True
        assert len(plan["revisions"]) == 1
        rev1_id = plan["revisions"][0]["id"]

        # 5. Append revision v2 (60/40)
        rev2_resp = await api_client.post(
            f"/api/v1/plans/{plan_id}/revisions",
            json={
                "dry_food_slug": "dry-adult-salmon-360",
                "wet_food_slug": "wet-pouch-salmon-85",
                "dry_share_pct": 60.0,
                "meals_per_day": 4,
                "change_reason": "Mais umidade para histórico urinário",
                "actor_type": "assistant",
            },
        )
        assert rev2_resp.status_code == 201
        plan_v2 = rev2_resp.json()
        assert len(plan_v2["revisions"]) == 2
        latest_v2 = plan_v2["revisions"][0]
        assert latest_v2["revision_number"] == 2
        assert latest_v2["diff_from_previous"]["previous_revision_number"] == 1
        assert latest_v2["diff_from_previous"]["share_changed"] is True
        assert latest_v2["diff_from_previous"]["meals_per_day_changed"] is True

        # 6. Immutable rollback to v1 -> creates v3 without deleting v1 or v2
        rb_resp = await api_client.post(
            f"/api/v1/plans/{plan_id}/rollback",
            json={"target_revision_id": rev1_id},
        )
        assert rb_resp.status_code == 201
        plan_v3 = rb_resp.json()
        assert len(plan_v3["revisions"]) == 3
        latest_v3 = plan_v3["revisions"][0]
        assert latest_v3["revision_number"] == 3
        assert latest_v3["actor_type"] == "rollback"
        assert latest_v3["reverted_from_revision_id"] == rev1_id
        assert latest_v3["meals_per_day"] == 3
        assert plan_v3["current_revision_id"] == latest_v3["id"]

        # 7. Second active plan atomically deactivates the first (partial unique index)
        plan2_resp = await api_client.post(
            f"/api/v1/cats/{cat_id}/plans",
            json={
                "name": "Plano alternativo",
                "dry_food_slug": "dry-weight-control-turkey",
                "wet_food_slug": "therapeutic-urinary-wet",
                "dry_share_pct": 50.0,
                "activate": True,
            },
        )
        assert plan2_resp.status_code == 201
        plan2_id = plan2_resp.json()["id"]

        old_plan_check = await api_client.get(f"/api/v1/plans/{plan_id}")
        assert old_plan_check.json()["is_active"] is False

        reactivate = await api_client.post(f"/api/v1/plans/{plan_id}/activate")
        assert reactivate.status_code == 200
        assert reactivate.json()["is_active"] is True
        new_plan_check = await api_client.get(f"/api/v1/plans/{plan2_id}")
        assert new_plan_check.json()["is_active"] is False
    finally:
        # Cascade cleanup leaves DB spotless
        del_resp = await api_client.delete(f"/api/v1/cats/{cat_id}")
        assert del_resp.status_code == 204


async def test_plan_rejects_food_containing_toxic_ingredient(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_catalog(db_session)

    toxic_slug = f"test-toxic-{uuid.uuid4().hex[:8]}"
    toxic_food = Food(
        id=uuid.uuid4(),
        slug=toxic_slug,
        name="Receita Teste Com Cebola",
        category="natural",
        kcal_per_100g=Decimal("150.00"),
        ingredients_raw="frango cozido, cebola em pó, arroz",
        is_complete_balanced=False,
        source_name="test",
    )
    db_session.add(toxic_food)
    await db_session.commit()

    cat_resp = await api_client.post(
        "/api/v1/cats",
        json={"name": "TestCat", "age_months": 24, "weight_kg": 4.0},
    )
    assert cat_resp.status_code == 201
    cat_id = cat_resp.json()["id"]

    try:
        preview = await api_client.post(
            "/api/v1/plans/preview",
            json={
                "cat_id": cat_id,
                "dry_food_slug": toxic_slug,
                "wet_food_slug": "wet-pouch-salmon-85",
                "dry_share_pct": 50.0,
            },
        )
        assert preview.status_code == 400
        assert "TOXIC_INGREDIENT_IN_FOOD" in preview.json()["detail"]
        assert "onion" in preview.json()["detail"]
    finally:
        await api_client.delete(f"/api/v1/cats/{cat_id}")
        await db_session.delete(toxic_food)
        await db_session.commit()
