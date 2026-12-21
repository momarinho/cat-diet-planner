import uuid
from decimal import Decimal
from typing import Literal, cast

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.cat import Cat
from app.db.models.food import Food, ToxicIngredient
from app.db.models.plan import DietPlan, DietPlanRevision
from app.domain.energy import ActivityLevel, DietGoal, LifeStage, calculate_cat_energy
from app.domain.feeding import calculate_mixed_feeding
from app.domain.toxicity import ToxicIngredientRecord, check_toxic_ingredient
from app.schemas.plans import (
    DietPlanCalculationMeta,
    DietPlanItemSnapshot,
    DietPlanResponse,
    DietPlanRevisionDiff,
    DietPlanRevisionResponse,
    PlanActorType,
    PlanPreviewResponse,
)


class PlanError(Exception):
    """Domain/service error mapped to clean HTTP status codes."""

    def __init__(self, code: str, status_code: int = 400) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def infer_weight_alert_level(
    *,
    appetite: str | None,
    stool: str | None,
    vomit: str | None,
    energy: str | None,
    previous_weight_kg: float | None,
    current_weight_kg: float,
) -> Literal["none", "watch", "moderate", "high"]:
    if appetite == "poor" or vomit == "frequent" or stool == "diarrhea":
        return "high"
    if appetite == "reduced" or vomit == "occasional" or energy == "low":
        return "watch"
    if previous_weight_kg is not None and previous_weight_kg > 0:
        pct_change = abs(current_weight_kg - previous_weight_kg) / previous_weight_kg
        if pct_change >= 0.10:
            return "high"
        if pct_change >= 0.05:
            return "moderate"
    return "none"


async def _load_toxic_records_from_db(session: AsyncSession) -> list[ToxicIngredientRecord]:
    rows = (await session.execute(select(ToxicIngredient))).scalars().all()
    return [
        ToxicIngredientRecord(
            source_key=row.source_key,
            canonical_name=row.canonical_name,
            aliases=tuple(row.aliases),
            severity=cast(Literal["blocked_critical", "blocked_high", "caution"], row.severity),
            clinical_effects_code=row.clinical_effects_code,
            recommended_action_code=row.recommended_action_code,
            source_name=row.source_name,
            source_url=row.source_url,
        )
        for row in rows
    ]


async def _get_food_by_slug_or_error(session: AsyncSession, slug: str) -> Food:
    food = (await session.execute(select(Food).where(Food.slug == slug))).scalar_one_or_none()
    if food is None:
        raise PlanError(f"FOOD_NOT_FOUND:{slug}", status_code=404)
    return food


async def build_deterministic_plan_preview(
    session: AsyncSession,
    *,
    cat: Cat,
    dry_food_slug: str,
    wet_food_slug: str,
    dry_share_pct: float,
    meals_per_day: int | None,
) -> PlanPreviewResponse:
    dry_food = await _get_food_by_slug_or_error(session, dry_food_slug)
    wet_food = await _get_food_by_slug_or_error(session, wet_food_slug)

    toxic_catalog = await _load_toxic_records_from_db(session)
    for selected in (dry_food, wet_food):
        if selected.ingredients_raw:
            tox_result = check_toxic_ingredient(selected.ingredients_raw, toxic_catalog)
            if tox_result.is_toxic:
                raise PlanError(
                    f"TOXIC_INGREDIENT_IN_FOOD:{selected.slug}:{tox_result.canonical_name}",
                    status_code=400,
                )

    effective_meals = meals_per_day if meals_per_day is not None else cat.preferred_meals_per_day
    energy = calculate_cat_energy(
        weight_kg=float(cat.weight_kg),
        life_stage=cast(LifeStage, cat.life_stage),
        neutered=cat.neutered,
        bcs=cat.bcs,
        goal=cast(DietGoal, cat.goal),
        ideal_weight_kg=float(cat.ideal_weight_kg) if cat.ideal_weight_kg is not None else None,
        activity_level=cast(ActivityLevel, cat.activity_level),
    )
    feeding = calculate_mixed_feeding(
        target_kcal=energy.der_kcal,
        dry_food_kcal_per_100g=float(dry_food.kcal_per_100g),
        wet_food_kcal_per_100g=float(wet_food.kcal_per_100g),
        dry_share_pct=dry_share_pct,
        meals_per_day=effective_meals,
    )

    warnings = list(energy.warnings)
    if cat.clinical_conditions:
        warnings.append("CHRONIC_CONDITION_VET_SUPERVISION")
    if not dry_food.is_complete_balanced or not wet_food.is_complete_balanced:
        warnings.append("INCOMPLETE_FOOD_INCLUDED")

    items: list[DietPlanItemSnapshot] = []
    if feeding.dry_share_pct > 0:
        items.append(
            DietPlanItemSnapshot(
                food_id=str(dry_food.id),
                food_slug=dry_food.slug,
                food_name=dry_food.name,
                category=dry_food.category,
                kcal_per_100g=float(dry_food.kcal_per_100g),
                share_kcal_pct=feeding.dry_share_pct,
                kcal_per_day=feeding.dry_kcal,
                grams_per_day=feeding.dry_grams_per_day,
                grams_per_meal=feeding.dry_grams_per_meal,
            )
        )
    if feeding.wet_share_pct > 0:
        items.append(
            DietPlanItemSnapshot(
                food_id=str(wet_food.id),
                food_slug=wet_food.slug,
                food_name=wet_food.name,
                category=wet_food.category,
                kcal_per_100g=float(wet_food.kcal_per_100g),
                share_kcal_pct=feeding.wet_share_pct,
                kcal_per_day=feeding.wet_kcal,
                grams_per_day=feeding.wet_grams_per_day,
                grams_per_meal=feeding.wet_grams_per_meal,
            )
        )

    calc_meta = DietPlanCalculationMeta(
        basis_weight_kg=energy.basis_weight_kg,
        basis_weight_source=energy.basis_weight_source,
        formula_used=energy.formula_used,
        life_stage=cat.life_stage,
        goal=cat.goal,
        neutered=cat.neutered,
        bcs=cat.bcs,
        activity_level=cat.activity_level,
        total_kcal_check=feeding.total_kcal_check,
    )

    return PlanPreviewResponse(
        cat_id=cat.id,
        target_kcal_per_day=energy.der_kcal,
        rer_kcal=energy.rer_kcal,
        der_factor=energy.der_factor,
        meals_per_day=effective_meals,
        calculation_meta=calc_meta,
        items=items,
        safety_warnings=warnings,
    )


async def deactivate_cat_plans(session: AsyncSession, cat_id: uuid.UUID) -> None:
    await session.execute(
        update(DietPlan)
        .where(DietPlan.cat_id == cat_id, DietPlan.is_active)
        .values(is_active=False)
    )


async def create_plan_with_initial_revision(
    session: AsyncSession,
    *,
    cat: Cat,
    name: str,
    dry_food_slug: str,
    wet_food_slug: str,
    dry_share_pct: float,
    meals_per_day: int | None,
    change_reason: str,
    actor_type: Literal["user", "assistant"],
    activate: bool,
) -> DietPlan:
    preview = await build_deterministic_plan_preview(
        session,
        cat=cat,
        dry_food_slug=dry_food_slug,
        wet_food_slug=wet_food_slug,
        dry_share_pct=dry_share_pct,
        meals_per_day=meals_per_day,
    )

    if activate:
        await deactivate_cat_plans(session, cat.id)

    plan = DietPlan(
        id=uuid.uuid4(),
        cat_id=cat.id,
        name=name,
        is_active=activate,
        current_revision_id=None,
    )
    session.add(plan)
    await session.flush()

    revision = DietPlanRevision(
        id=uuid.uuid4(),
        plan_id=plan.id,
        revision_number=1,
        target_kcal_per_day=Decimal(str(preview.target_kcal_per_day)),
        rer_kcal=Decimal(str(preview.rer_kcal)),
        der_factor=Decimal(str(preview.der_factor)),
        calculation_meta=preview.calculation_meta.model_dump(),
        meals_per_day=preview.meals_per_day,
        items=[item.model_dump() for item in preview.items],
        safety_warnings=preview.safety_warnings,
        change_reason=change_reason,
        actor_type=actor_type,
        reverted_from_revision_id=None,
    )
    session.add(revision)
    await session.flush()

    plan.current_revision_id = revision.id
    await session.commit()
    return await get_plan_with_revisions(session, plan.id)


async def append_plan_revision(
    session: AsyncSession,
    *,
    plan_id: uuid.UUID,
    dry_food_slug: str,
    wet_food_slug: str,
    dry_share_pct: float,
    meals_per_day: int | None,
    change_reason: str,
    actor_type: Literal["user", "assistant"],
) -> DietPlan:
    plan = (
        await session.execute(select(DietPlan).where(DietPlan.id == plan_id).with_for_update())
    ).scalar_one_or_none()
    if plan is None:
        raise PlanError("PLAN_NOT_FOUND", status_code=404)

    cat = (await session.execute(select(Cat).where(Cat.id == plan.cat_id))).scalar_one()
    preview = await build_deterministic_plan_preview(
        session,
        cat=cat,
        dry_food_slug=dry_food_slug,
        wet_food_slug=wet_food_slug,
        dry_share_pct=dry_share_pct,
        meals_per_day=meals_per_day,
    )

    max_rev = (
        await session.execute(
            select(func.max(DietPlanRevision.revision_number)).where(
                DietPlanRevision.plan_id == plan.id
            )
        )
    ).scalar_one()
    next_rev_num = int(max_rev or 0) + 1

    revision = DietPlanRevision(
        id=uuid.uuid4(),
        plan_id=plan.id,
        revision_number=next_rev_num,
        target_kcal_per_day=Decimal(str(preview.target_kcal_per_day)),
        rer_kcal=Decimal(str(preview.rer_kcal)),
        der_factor=Decimal(str(preview.der_factor)),
        calculation_meta=preview.calculation_meta.model_dump(),
        meals_per_day=preview.meals_per_day,
        items=[item.model_dump() for item in preview.items],
        safety_warnings=preview.safety_warnings,
        change_reason=change_reason,
        actor_type=actor_type,
        reverted_from_revision_id=None,
    )
    session.add(revision)
    await session.flush()

    plan.current_revision_id = revision.id
    await session.commit()
    return await get_plan_with_revisions(session, plan.id)


async def rollback_plan_revision(
    session: AsyncSession,
    *,
    plan_id: uuid.UUID,
    target_revision_id: uuid.UUID,
    change_reason: str | None,
) -> DietPlan:
    plan = (
        await session.execute(select(DietPlan).where(DietPlan.id == plan_id).with_for_update())
    ).scalar_one_or_none()
    if plan is None:
        raise PlanError("PLAN_NOT_FOUND", status_code=404)

    target = (
        await session.execute(
            select(DietPlanRevision).where(
                DietPlanRevision.id == target_revision_id,
                DietPlanRevision.plan_id == plan.id,
            )
        )
    ).scalar_one_or_none()
    if target is None:
        raise PlanError("REVISION_NOT_FOUND", status_code=404)

    max_rev = (
        await session.execute(
            select(func.max(DietPlanRevision.revision_number)).where(
                DietPlanRevision.plan_id == plan.id
            )
        )
    ).scalar_one()
    next_rev_num = int(max_rev or 0) + 1

    restored = DietPlanRevision(
        id=uuid.uuid4(),
        plan_id=plan.id,
        revision_number=next_rev_num,
        target_kcal_per_day=target.target_kcal_per_day,
        rer_kcal=target.rer_kcal,
        der_factor=target.der_factor,
        calculation_meta=dict(target.calculation_meta),
        meals_per_day=target.meals_per_day,
        items=[dict(item) for item in target.items],
        safety_warnings=list(target.safety_warnings),
        change_reason=change_reason or f"Rollback to revision v{target.revision_number}",
        actor_type="rollback",
        reverted_from_revision_id=target.id,
    )
    session.add(restored)
    await session.flush()

    plan.current_revision_id = restored.id
    await session.commit()
    return await get_plan_with_revisions(session, plan.id)


async def activate_plan(session: AsyncSession, plan_id: uuid.UUID) -> DietPlan:
    plan = (
        await session.execute(select(DietPlan).where(DietPlan.id == plan_id).with_for_update())
    ).scalar_one_or_none()
    if plan is None:
        raise PlanError("PLAN_NOT_FOUND", status_code=404)

    await deactivate_cat_plans(session, plan.cat_id)
    plan.is_active = True
    await session.commit()
    return await get_plan_with_revisions(session, plan.id)


async def get_plan_with_revisions(session: AsyncSession, plan_id: uuid.UUID) -> DietPlan:
    plan = (
        await session.execute(select(DietPlan).where(DietPlan.id == plan_id))
    ).scalar_one_or_none()
    if plan is None:
        raise PlanError("PLAN_NOT_FOUND", status_code=404)
    await session.refresh(plan, attribute_names=["revisions"])
    return plan


def serialize_plan_response(plan: DietPlan) -> DietPlanResponse:
    ordered_asc = sorted(plan.revisions, key=lambda rev: rev.revision_number)
    rev_responses: list[DietPlanRevisionResponse] = []
    previous: DietPlanRevision | None = None

    for rev in ordered_asc:
        diff: DietPlanRevisionDiff | None = None
        if previous is not None:
            prev_slugs = sorted(str(item.get("food_slug", "")) for item in previous.items)
            curr_slugs = sorted(str(item.get("food_slug", "")) for item in rev.items)
            prev_shares = {
                str(item.get("food_slug", "")): float(item.get("share_kcal_pct", 0.0))
                for item in previous.items
            }
            curr_shares = {
                str(item.get("food_slug", "")): float(item.get("share_kcal_pct", 0.0))
                for item in rev.items
            }
            diff = DietPlanRevisionDiff(
                previous_revision_number=previous.revision_number,
                kcal_delta=round(
                    float(rev.target_kcal_per_day) - float(previous.target_kcal_per_day), 2
                ),
                meals_per_day_changed=rev.meals_per_day != previous.meals_per_day,
                food_slugs_changed=prev_slugs != curr_slugs,
                share_changed=prev_shares != curr_shares,
            )

        rev_responses.append(
            DietPlanRevisionResponse(
                id=rev.id,
                plan_id=rev.plan_id,
                revision_number=rev.revision_number,
                target_kcal_per_day=float(rev.target_kcal_per_day),
                rer_kcal=float(rev.rer_kcal),
                der_factor=float(rev.der_factor),
                calculation_meta=rev.calculation_meta,
                meals_per_day=rev.meals_per_day,
                items=rev.items,
                safety_warnings=rev.safety_warnings,
                change_reason=rev.change_reason,
                actor_type=cast(PlanActorType, rev.actor_type),
                reverted_from_revision_id=rev.reverted_from_revision_id,
                created_at=rev.created_at,
                diff_from_previous=diff,
            )
        )
        previous = rev

    rev_responses.reverse()

    return DietPlanResponse(
        id=plan.id,
        cat_id=plan.cat_id,
        name=plan.name,
        is_active=plan.is_active,
        current_revision_id=plan.current_revision_id,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
        revisions=rev_responses,
    )
