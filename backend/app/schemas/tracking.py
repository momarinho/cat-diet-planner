import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.cats import CatResponse, WeightRecordResponse
from app.schemas.plans import DietPlanResponse

AppetiteNote = Literal["enthusiastic", "normal", "reduced", "refused"]


class FeedingLogCreate(BaseModel):
    log_date: date | None = None
    meal_number: int = Field(..., ge=1, le=6)
    food_slug: str | None = Field(default=None, max_length=120)
    food_name: str | None = Field(default=None, max_length=160)
    kcal_per_100g: float | None = Field(default=None, gt=0)
    served_grams: float = Field(..., gt=0, le=500)
    leftover_grams: float = Field(default=0.0, ge=0, le=500)
    plan_revision_id: uuid.UUID | None = None
    appetite_note: AppetiteNote | None = None
    notes: str | None = Field(default=None, max_length=400)

    @model_validator(mode="after")
    def validate_leftover(self) -> "FeedingLogCreate":
        if self.leftover_grams > self.served_grams:
            raise ValueError("leftover_grams cannot exceed served_grams")
        return self


class FeedingLogResponse(BaseModel):
    id: uuid.UUID
    cat_id: uuid.UUID
    plan_revision_id: uuid.UUID | None
    log_date: date
    meal_number: int
    food_slug: str | None
    food_name: str
    kcal_per_100g: float | None
    served_grams: float
    leftover_grams: float
    consumed_grams: float
    consumed_pct: float
    kcal_consumed: float | None
    appetite_note: AppetiteNote | None
    notes: str | None
    created_at: datetime


class DailyFeedingSummary(BaseModel):
    log_date: date
    meals_logged: int
    total_served_grams: float
    total_leftover_grams: float
    total_consumed_grams: float
    total_kcal_consumed: float
    adherence_pct: float


class WeeklyAdherencePoint(BaseModel):
    log_date: date
    meals_logged: int
    consumed_kcal: float
    adherence_pct: float
    has_refusal: bool


class FeedingLogListResponse(BaseModel):
    items: list[FeedingLogResponse]
    total: int
    daily_summary: DailyFeedingSummary
    weekly_adherence: list[WeeklyAdherencePoint]


class TransitionScheduleRequest(BaseModel):
    target_kcal_per_day: float = Field(..., gt=0, le=2000)
    old_food_slug: str | None = None
    new_food_slug: str | None = None
    old_kcal_per_100g: float | None = Field(default=None, gt=0)
    new_kcal_per_100g: float | None = Field(default=None, gt=0)
    days: int = Field(default=7, ge=4, le=14)
    meals_per_day: int = Field(default=3, ge=2, le=6)
    start_date: date | None = None


class TransitionDayResponse(BaseModel):
    day: int
    date: date
    old_share_pct: float
    new_share_pct: float
    old_kcal: float
    new_kcal: float
    old_grams_per_day: float
    new_grams_per_day: float
    old_grams_per_meal: float
    new_grams_per_meal: float


class TransitionScheduleResponse(BaseModel):
    target_kcal_per_day: float
    old_food_name: str
    new_food_name: str
    old_kcal_per_100g: float
    new_kcal_per_100g: float
    days: int
    meals_per_day: int
    schedule: list[TransitionDayResponse]


class VetReportEnergyEstimate(BaseModel):
    basis_weight_kg: float
    basis_weight_source: str
    rer_kcal: float
    der_factor: float
    der_kcal: float
    warnings: list[str]


class VetReportAdherence(BaseModel):
    window_days: int
    avg_adherence_pct: float
    total_meals_logged: int
    days_with_refusal: int


class VetReportResponse(BaseModel):
    generated_at: datetime
    cat: CatResponse
    energy_estimate: VetReportEnergyEstimate
    recent_weights: list[WeightRecordResponse]
    weight_delta_kg: float | None
    has_high_alert: bool
    active_plan: DietPlanResponse | None
    feeding_adherence_7d: VetReportAdherence
    disclaimer_code: str = "VET_REPORT_DISCLAIMER"
