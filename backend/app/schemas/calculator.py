from pydantic import BaseModel, Field

from app.domain.energy import (
    MAX_BCS,
    MAX_WEIGHT_KG,
    MIN_BCS,
    MIN_WEIGHT_KG,
    ActivityLevel,
    BasisWeightSource,
    DietGoal,
    LifeStage,
)
from app.domain.feeding import MAX_MEALS_PER_DAY, MIN_MEALS_PER_DAY
from app.domain.toxicity import ToxicitySeverity


class EnergyCalculationRequest(BaseModel):
    weight_kg: float = Field(..., ge=MIN_WEIGHT_KG, le=MAX_WEIGHT_KG)
    life_stage: LifeStage
    neutered: bool
    bcs: int | None = Field(default=None, ge=MIN_BCS, le=MAX_BCS)
    goal: DietGoal = "maintenance"
    ideal_weight_kg: float | None = Field(default=None, ge=MIN_WEIGHT_KG, le=MAX_WEIGHT_KG)
    activity_level: ActivityLevel = "moderate"


class EnergyCalculationResponse(BaseModel):
    basis_weight_kg: float
    basis_weight_source: BasisWeightSource
    rer_kcal: float
    der_factor: float
    der_kcal: float
    formula_used: str
    warnings: list[str]


class MixedFeedingRequest(BaseModel):
    target_kcal: float = Field(..., gt=0)
    dry_food_kcal_per_100g: float = Field(..., gt=0)
    wet_food_kcal_per_100g: float = Field(..., gt=0)
    dry_share_pct: float = Field(default=65.0, ge=0.0, le=100.0)
    meals_per_day: int = Field(default=3, ge=MIN_MEALS_PER_DAY, le=MAX_MEALS_PER_DAY)


class MixedFeedingResponse(BaseModel):
    target_kcal: float
    dry_share_pct: float
    wet_share_pct: float
    dry_kcal: float
    wet_kcal: float
    dry_grams_per_day: float
    wet_grams_per_day: float
    dry_grams_per_meal: float
    wet_grams_per_meal: float
    meals_per_day: int
    total_kcal_check: float


class ToxicityCheckRequest(BaseModel):
    ingredient: str = Field(..., min_length=1, max_length=200)


class ToxicityCheckResponse(BaseModel):
    query: str
    normalized_query: str
    is_toxic: bool
    severity: ToxicitySeverity
    canonical_name: str | None
    matched_term: str | None
    clinical_effects_code: str | None
    recommended_action_code: str | None
    clinical_effects: dict[str, str] | None = None
    recommended_action: dict[str, str] | None = None
    source_name: str | None
    source_key: str | None
    warnings: list[str]
