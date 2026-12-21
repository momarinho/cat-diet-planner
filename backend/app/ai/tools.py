from dataclasses import dataclass
from typing import Any, Literal, cast

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.food import ToxicIngredient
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
from app.domain.feeding import MAX_MEALS_PER_DAY, MIN_MEALS_PER_DAY, calculate_mixed_feeding
from app.domain.toxicity import ToxicIngredientRecord, check_toxic_ingredient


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
