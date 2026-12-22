import uuid
from dataclasses import dataclass
from typing import Any, Literal, cast

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.cat import Cat, WeightRecord
from app.db.models.food import Food, ToxicIngredient
from app.db.models.plan import DietPlan
from app.domain.energy import (
    MAX_BCS,
    MAX_WEIGHT_KG,
    MIN_BCS,
    MIN_WEIGHT_KG,
    ActivityLevel,
    DietGoal,
    LifeStage,
    calculate_cat_energy,
)
from app.domain.feeding import (
    MAX_MEALS_PER_DAY,
    MIN_MEALS_PER_DAY,
    calculate_mixed_feeding,
    calculate_phosphorus_g_per_1000kcal,
)
from app.domain.toxicity import ToxicIngredientRecord, check_toxic_ingredient, normalize_text


class CalculateCatEnergyArgs(BaseModel):
    weight_kg: float = Field(..., ge=MIN_WEIGHT_KG, le=MAX_WEIGHT_KG)
    life_stage: LifeStage
    neutered: bool
    bcs: int | None = Field(default=None, ge=MIN_BCS, le=MAX_BCS)
    goal: DietGoal = "maintenance"
    ideal_weight_kg: float | None = Field(default=None, ge=MIN_WEIGHT_KG, le=MAX_WEIGHT_KG)
    activity_level: ActivityLevel = "moderate"


class CalculateMixedFeedingArgs(BaseModel):
    target_kcal: float = Field(..., gt=0)
    dry_food_kcal_per_100g: float = Field(..., gt=0)
    wet_food_kcal_per_100g: float = Field(..., gt=0)
    dry_share_pct: float = Field(default=65.0, ge=0.0, le=100.0)
    meals_per_day: int = Field(default=3, ge=MIN_MEALS_PER_DAY, le=MAX_MEALS_PER_DAY)


class CheckToxicIngredientArgs(BaseModel):
    ingredient: str = Field(..., min_length=1, max_length=200)


class SearchFoodsArgs(BaseModel):
    query: str | None = Field(default=None, max_length=100)
    category: Literal["dry", "wet", "therapeutic", "natural", "treat"] | None = None
    complete_only: bool = True
    max_phosphorus_per_1000kcal: float | None = Field(default=None, gt=0)
    exclude_ingredient: str | None = Field(default=None, max_length=100)
    limit: int = Field(default=5, ge=1, le=20)


class GetCatContextArgs(BaseModel):
    cat_id: uuid.UUID


class ProposePlanDraftArgs(BaseModel):
    dry_food_slug: str = Field(..., min_length=1, max_length=120)
    wet_food_slug: str = Field(..., min_length=1, max_length=120)
    dry_share_pct: float = Field(default=65.0, ge=0.0, le=100.0)
    meals_per_day: int = Field(default=3, ge=MIN_MEALS_PER_DAY, le=MAX_MEALS_PER_DAY)
    target_kcal_per_day: float = Field(..., gt=0)


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "calculate_cat_energy",
            "description": (
                "Deterministically calculate feline RER (70 * weight^0.75) and DER "
                "using ideal weight for overweight cats without double-counting factors."
            ),
            "parameters": CalculateCatEnergyArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_mixed_feeding",
            "description": (
                "Deterministically compute grams/day and grams/meal for mixed dry and wet feeding."
            ),
            "parameters": CalculateMixedFeedingArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_toxic_ingredient",
            "description": (
                "Check an ingredient or phrase against the curated feline toxicology database."
            ),
            "parameters": CheckToxicIngredientArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_foods",
            "description": (
                "Search the verified PostgreSQL food catalog respecting category, completeness, "
                "maximum phosphorus (g/1000 kcal), and excluded/restricted ingredients."
            ),
            "parameters": SearchFoodsArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_cat_context",
            "description": (
                "Fetch a cat's profile, recent weight check-ins, weight trend delta, "
                "and active feeding plan revision."
            ),
            "parameters": GetCatContextArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_plan_draft",
            "description": (
                "Validate two catalog foods (blocking toxic ingredients), compute exact mixed "
                "feeding portions, and emit a structured draft_plan_suggestion for the UI."
            ),
            "parameters": ProposePlanDraftArgs.model_json_schema(),
        },
    },
]


@dataclass(frozen=True)
class ToolCallTrace:
    name: str
    arguments: dict[str, Any]
    result: dict[str, Any]
    is_error: bool = False


async def load_toxic_catalog_from_db(session: AsyncSession) -> list[ToxicIngredientRecord]:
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


async def dispatch_tool(
    name: str,
    raw_arguments: dict[str, Any],
    *,
    session: AsyncSession,
    toxic_catalog: list[ToxicIngredientRecord] | None = None,
) -> ToolCallTrace:
    """Validate arguments strictly with Pydantic and execute the deterministic tool."""
    try:
        if name == "calculate_cat_energy":
            args = CalculateCatEnergyArgs.model_validate(raw_arguments)
            res = calculate_cat_energy(
                weight_kg=args.weight_kg,
                life_stage=args.life_stage,
                neutered=args.neutered,
                bcs=args.bcs,
                goal=args.goal,
                ideal_weight_kg=args.ideal_weight_kg,
                activity_level=args.activity_level,
            )
            return ToolCallTrace(
                name=name,
                arguments=args.model_dump(),
                result={
                    "basis_weight_kg": res.basis_weight_kg,
                    "basis_weight_source": res.basis_weight_source,
                    "rer_kcal": res.rer_kcal,
                    "der_factor": res.der_factor,
                    "der_kcal": res.der_kcal,
                    "formula_used": res.formula_used,
                    "warnings": list(res.warnings),
                },
            )

        if name == "calculate_mixed_feeding":
            mix_args = CalculateMixedFeedingArgs.model_validate(raw_arguments)
            mix_res = calculate_mixed_feeding(
                target_kcal=mix_args.target_kcal,
                dry_food_kcal_per_100g=mix_args.dry_food_kcal_per_100g,
                wet_food_kcal_per_100g=mix_args.wet_food_kcal_per_100g,
                dry_share_pct=mix_args.dry_share_pct,
                meals_per_day=mix_args.meals_per_day,
            )
            return ToolCallTrace(
                name=name,
                arguments=mix_args.model_dump(),
                result={
                    "target_kcal": mix_res.target_kcal,
                    "dry_share_pct": mix_res.dry_share_pct,
                    "wet_share_pct": mix_res.wet_share_pct,
                    "dry_kcal": mix_res.dry_kcal,
                    "wet_kcal": mix_res.wet_kcal,
                    "dry_grams_per_day": mix_res.dry_grams_per_day,
                    "wet_grams_per_day": mix_res.wet_grams_per_day,
                    "dry_grams_per_meal": mix_res.dry_grams_per_meal,
                    "wet_grams_per_meal": mix_res.wet_grams_per_meal,
                    "meals_per_day": mix_res.meals_per_day,
                    "total_kcal_check": mix_res.total_kcal_check,
                },
            )

        if name == "check_toxic_ingredient":
            tox_args = CheckToxicIngredientArgs.model_validate(raw_arguments)
            catalog = (
                toxic_catalog
                if toxic_catalog is not None
                else await load_toxic_catalog_from_db(session)
            )
            tox_res = check_toxic_ingredient(tox_args.ingredient, catalog)
            return ToolCallTrace(
                name=name,
                arguments=tox_args.model_dump(),
                result={
                    "query": tox_res.query,
                    "is_toxic": tox_res.is_toxic,
                    "severity": tox_res.severity,
                    "canonical_name": tox_res.canonical_name,
                    "matched_term": tox_res.matched_term,
                    "clinical_effects_code": tox_res.clinical_effects_code,
                    "recommended_action_code": tox_res.recommended_action_code,
                    "source_name": tox_res.source_name,
                    "source_key": tox_res.source_key,
                    "warnings": list(tox_res.warnings),
                },
            )

        if name == "search_foods":
            sf_args = SearchFoodsArgs.model_validate(raw_arguments)
            stmt = select(Food).order_by(Food.name.asc())
            if sf_args.category is not None:
                stmt = stmt.where(Food.category == sf_args.category)
            if sf_args.complete_only:
                stmt = stmt.where(Food.is_complete_balanced)

            rows = (await session.execute(stmt)).scalars().all()
            matched: list[dict[str, Any]] = []
            norm_q = normalize_text(sf_args.query) if sf_args.query else None
            norm_ex = (
                normalize_text(sf_args.exclude_ingredient) if sf_args.exclude_ingredient else None
            )

            for row in rows:
                kcal = float(row.kcal_per_100g)
                phos_pct = float(row.phosphorus_pct) if row.phosphorus_pct is not None else None
                phos_1000 = calculate_phosphorus_g_per_1000kcal(phos_pct, kcal)
                hay = normalize_text(f"{row.name} {row.brand or ''} {row.ingredients_raw or ''}")
                if norm_q and norm_q not in hay:
                    continue
                if norm_ex and norm_ex in normalize_text(f"{row.name} {row.ingredients_raw or ''}"):
                    continue
                if sf_args.max_phosphorus_per_1000kcal is not None and (
                    phos_1000 is None or phos_1000 > sf_args.max_phosphorus_per_1000kcal
                ):
                    continue
                matched.append(
                    {
                        "slug": row.slug,
                        "name": row.name,
                        "category": row.category,
                        "kcal_per_100g": kcal,
                        "protein_pct": float(row.protein_pct)
                        if row.protein_pct is not None
                        else None,
                        "phosphorus_g_per_1000kcal": phos_1000,
                        "is_complete_balanced": row.is_complete_balanced,
                    }
                )
                if len(matched) >= sf_args.limit:
                    break

            return ToolCallTrace(
                name=name,
                arguments=sf_args.model_dump(),
                result={"items": matched, "total": len(matched)},
            )

        if name == "get_cat_context":
            cc_args = GetCatContextArgs.model_validate(raw_arguments)
            cat = (
                await session.execute(select(Cat).where(Cat.id == cc_args.cat_id))
            ).scalar_one_or_none()
            if cat is None:
                return ToolCallTrace(
                    name=name,
                    arguments={"cat_id": str(cc_args.cat_id)},
                    result={"error": "CAT_NOT_FOUND"},
                    is_error=True,
                )

            weight_rows = (
                (
                    await session.execute(
                        select(WeightRecord)
                        .where(WeightRecord.cat_id == cat.id)
                        .order_by(desc(WeightRecord.recorded_at))
                        .limit(5)
                    )
                )
                .scalars()
                .all()
            )
            delta_kg: float | None = None
            if len(weight_rows) >= 2:
                delta_kg = round(
                    float(weight_rows[0].weight_kg) - float(weight_rows[-1].weight_kg),
                    2,
                )

            active_plan = (
                await session.execute(
                    select(DietPlan)
                    .options(selectinload(DietPlan.revisions))
                    .where(DietPlan.cat_id == cat.id, DietPlan.is_active)
                )
            ).scalar_one_or_none()
            current_rev = (
                active_plan.revisions[0] if active_plan and active_plan.revisions else None
            )

            return ToolCallTrace(
                name=name,
                arguments={"cat_id": str(cc_args.cat_id)},
                result={
                    "name": cat.name,
                    "weight_kg": float(cat.weight_kg),
                    "ideal_weight_kg": (
                        float(cat.ideal_weight_kg) if cat.ideal_weight_kg is not None else None
                    ),
                    "bcs": cat.bcs,
                    "life_stage": cat.life_stage,
                    "neutered": cat.neutered,
                    "goal": cat.goal,
                    "activity_level": cat.activity_level,
                    "clinical_conditions": list(cat.clinical_conditions),
                    "restrictions": list(cat.restrictions),
                    "preferred_meals_per_day": cat.preferred_meals_per_day,
                    "recent_weights_count": len(weight_rows),
                    "weight_delta_kg": delta_kg,
                    "latest_alert_level": (
                        weight_rows[0].clinical_alert_level if weight_rows else None
                    ),
                    "active_plan_revision": current_rev.revision_number if current_rev else None,
                    "active_plan_kcal": (
                        float(current_rev.target_kcal_per_day) if current_rev else None
                    ),
                },
            )

        if name == "propose_plan_draft":
            pd_args = ProposePlanDraftArgs.model_validate(raw_arguments)
            dry_food = (
                await session.execute(select(Food).where(Food.slug == pd_args.dry_food_slug))
            ).scalar_one_or_none()
            wet_food = (
                await session.execute(select(Food).where(Food.slug == pd_args.wet_food_slug))
            ).scalar_one_or_none()
            if dry_food is None or wet_food is None:
                missing = pd_args.dry_food_slug if dry_food is None else pd_args.wet_food_slug
                return ToolCallTrace(
                    name=name,
                    arguments=pd_args.model_dump(),
                    result={"error": f"FOOD_NOT_FOUND:{missing}"},
                    is_error=True,
                )

            catalog = (
                toxic_catalog
                if toxic_catalog is not None
                else await load_toxic_catalog_from_db(session)
            )
            for food in (dry_food, wet_food):
                if food.ingredients_raw:
                    tox = check_toxic_ingredient(food.ingredients_raw, catalog)
                    if tox.is_toxic:
                        return ToolCallTrace(
                            name=name,
                            arguments=pd_args.model_dump(),
                            result={"error": f"TOXIC_INGREDIENT_IN_FOOD:{food.slug}"},
                            is_error=True,
                        )

            mix = calculate_mixed_feeding(
                target_kcal=pd_args.target_kcal_per_day,
                dry_food_kcal_per_100g=float(dry_food.kcal_per_100g),
                wet_food_kcal_per_100g=float(wet_food.kcal_per_100g),
                dry_share_pct=pd_args.dry_share_pct,
                meals_per_day=pd_args.meals_per_day,
            )
            return ToolCallTrace(
                name=name,
                arguments=pd_args.model_dump(),
                result={
                    "dry_food_slug": dry_food.slug,
                    "wet_food_slug": wet_food.slug,
                    "dry_share_pct": mix.dry_share_pct,
                    "meals_per_day": mix.meals_per_day,
                    "target_kcal_per_day": mix.target_kcal,
                    "dry_grams_per_day": mix.dry_grams_per_day,
                    "wet_grams_per_day": mix.wet_grams_per_day,
                    "dry_grams_per_meal": mix.dry_grams_per_meal,
                    "wet_grams_per_meal": mix.wet_grams_per_meal,
                },
            )

        return ToolCallTrace(
            name=name,
            arguments=raw_arguments,
            result={"error": f"UNKNOWN_TOOL:{name}"},
            is_error=True,
        )
    except (ValidationError, ValueError) as exc:
        return ToolCallTrace(
            name=name,
            arguments=raw_arguments,
            result={"error": f"INVALID_TOOL_ARGUMENTS:{exc}"},
            is_error=True,
        )
