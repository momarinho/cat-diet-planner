import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.domain.feeding import MAX_MEALS_PER_DAY, MIN_MEALS_PER_DAY

PlanActorType = Literal["user", "assistant", "rollback"]


class DietPlanItemSnapshot(BaseModel):
    food_id: str
    food_slug: str
    food_name: str
    category: str
    kcal_per_100g: float
    share_kcal_pct: float
    kcal_per_day: float
    grams_per_day: float
    grams_per_meal: float


class DietPlanCalculationMeta(BaseModel):
    basis_weight_kg: float
    basis_weight_source: str
    formula_used: str
    life_stage: str
    goal: str
    neutered: bool
    bcs: int | None
    activity_level: str
    total_kcal_check: float


class PlanPreviewRequest(BaseModel):
    cat_id: uuid.UUID
    dry_food_slug: str
    wet_food_slug: str
    dry_share_pct: float = Field(default=65.0, ge=0.0, le=100.0)
    meals_per_day: int | None = Field(default=None, ge=MIN_MEALS_PER_DAY, le=MAX_MEALS_PER_DAY)


class PlanPreviewResponse(BaseModel):
    cat_id: uuid.UUID
    target_kcal_per_day: float
    rer_kcal: float
    der_factor: float
    meals_per_day: int
    calculation_meta: DietPlanCalculationMeta
    items: list[DietPlanItemSnapshot]
    safety_warnings: list[str]


class DietPlanCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    dry_food_slug: str
    wet_food_slug: str
    dry_share_pct: float = Field(default=65.0, ge=0.0, le=100.0)
    meals_per_day: int | None = Field(default=None, ge=MIN_MEALS_PER_DAY, le=MAX_MEALS_PER_DAY)
    change_reason: str = Field(default="Initial plan creation", min_length=1, max_length=300)
    actor_type: Literal["user", "assistant"] = "user"
    activate: bool = True


class DietPlanRevisionCreateRequest(BaseModel):
    dry_food_slug: str
    wet_food_slug: str
    dry_share_pct: float = Field(default=65.0, ge=0.0, le=100.0)
    meals_per_day: int | None = Field(default=None, ge=MIN_MEALS_PER_DAY, le=MAX_MEALS_PER_DAY)
    change_reason: str = Field(..., min_length=1, max_length=300)
    actor_type: Literal["user", "assistant"] = "user"


class DietPlanRollbackRequest(BaseModel):
    target_revision_id: uuid.UUID
    change_reason: str | None = Field(default=None, max_length=300)


class DietPlanRevisionDiff(BaseModel):
    previous_revision_number: int
    kcal_delta: float
    meals_per_day_changed: bool
    food_slugs_changed: bool
    share_changed: bool


class DietPlanRevisionResponse(BaseModel):
    id: uuid.UUID
    plan_id: uuid.UUID
    revision_number: int
    target_kcal_per_day: float
    rer_kcal: float
    der_factor: float
    calculation_meta: dict[str, Any]
    meals_per_day: int
    items: list[dict[str, Any]]
    safety_warnings: list[str]
    change_reason: str
    actor_type: PlanActorType
    reverted_from_revision_id: uuid.UUID | None
    created_at: datetime
    diff_from_previous: DietPlanRevisionDiff | None = None


class DietPlanResponse(BaseModel):
    id: uuid.UUID
    cat_id: uuid.UUID
    name: str
    is_active: bool
    current_revision_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    revisions: list[DietPlanRevisionResponse]


class DietPlanListResponse(BaseModel):
    items: list[DietPlanResponse]
    total: int
