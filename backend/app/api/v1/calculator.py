from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.food import ToxicIngredient
from app.db.session import get_db
from app.domain.energy import calculate_cat_energy
from app.domain.feeding import calculate_mixed_feeding
from app.domain.toxicity import ToxicIngredientRecord, check_toxic_ingredient
from app.schemas.calculator import (
    EnergyCalculationRequest,
    EnergyCalculationResponse,
    MixedFeedingRequest,
    MixedFeedingResponse,
    ToxicityCheckRequest,
    ToxicityCheckResponse,
)

router = APIRouter(prefix="/calculator", tags=["calculator"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.post("/energy", response_model=EnergyCalculationResponse)
async def calculate_energy_endpoint(
    payload: EnergyCalculationRequest,
) -> EnergyCalculationResponse:
    result = calculate_cat_energy(
        weight_kg=payload.weight_kg,
        life_stage=payload.life_stage,
        neutered=payload.neutered,
        bcs=payload.bcs,
        goal=payload.goal,
        ideal_weight_kg=payload.ideal_weight_kg,
        activity_level=payload.activity_level,
    )
    return EnergyCalculationResponse(
        basis_weight_kg=result.basis_weight_kg,
        basis_weight_source=result.basis_weight_source,
        rer_kcal=result.rer_kcal,
        der_factor=result.der_factor,
        der_kcal=result.der_kcal,
        formula_used=result.formula_used,
        warnings=list(result.warnings),
    )


@router.post("/mixed-feeding", response_model=MixedFeedingResponse)
async def calculate_mixed_feeding_endpoint(
    payload: MixedFeedingRequest,
) -> MixedFeedingResponse:
    result = calculate_mixed_feeding(
        target_kcal=payload.target_kcal,
        dry_food_kcal_per_100g=payload.dry_food_kcal_per_100g,
        wet_food_kcal_per_100g=payload.wet_food_kcal_per_100g,
        dry_share_pct=payload.dry_share_pct,
        meals_per_day=payload.meals_per_day,
    )
    return MixedFeedingResponse(
        target_kcal=result.target_kcal,
        dry_share_pct=result.dry_share_pct,
        wet_share_pct=result.wet_share_pct,
        dry_kcal=result.dry_kcal,
        wet_kcal=result.wet_kcal,
        dry_grams_per_day=result.dry_grams_per_day,
        wet_grams_per_day=result.wet_grams_per_day,
        dry_grams_per_meal=result.dry_grams_per_meal,
        wet_grams_per_meal=result.wet_grams_per_meal,
        meals_per_day=result.meals_per_day,
        total_kcal_check=result.total_kcal_check,
    )


@router.post("/toxicity", response_model=ToxicityCheckResponse)
async def check_toxicity_endpoint(
    payload: ToxicityCheckRequest,
    session: DbSession,
) -> ToxicityCheckResponse:
    rows = (await session.execute(select(ToxicIngredient))).scalars().all()
    by_key = {row.source_key: row for row in rows}
    catalog = [
        ToxicIngredientRecord(
            source_key=row.source_key,
            canonical_name=row.canonical_name,
            aliases=tuple(row.aliases),
            severity=row.severity,  # type: ignore[arg-type]
            clinical_effects_code=row.clinical_effects_code,
            recommended_action_code=row.recommended_action_code,
            source_name=row.source_name,
            source_url=row.source_url,
        )
        for row in rows
    ]
    result = check_toxic_ingredient(payload.ingredient, catalog)
    matched_row = by_key.get(result.source_key) if result.source_key else None
    severity: Literal["blocked_critical", "blocked_high", "caution", "not_listed"] = result.severity
    return ToxicityCheckResponse(
        query=result.query,
        normalized_query=result.normalized_query,
        is_toxic=result.is_toxic,
        severity=severity,
        canonical_name=result.canonical_name,
        matched_term=result.matched_term,
        clinical_effects_code=result.clinical_effects_code,
        recommended_action_code=result.recommended_action_code,
        clinical_effects=matched_row.clinical_effects if matched_row is not None else None,
        recommended_action=matched_row.recommended_action if matched_row is not None else None,
        source_name=result.source_name,
        source_key=result.source_key,
        warnings=list(result.warnings),
    )
