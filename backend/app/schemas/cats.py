import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.energy import (
    MAX_BCS,
    MAX_WEIGHT_KG,
    MIN_BCS,
    MIN_WEIGHT_KG,
    ActivityLevel,
    DietGoal,
    LifeStage,
)
from app.domain.feeding import MAX_MEALS_PER_DAY, MIN_MEALS_PER_DAY

CatSex = Literal["male", "female", "unknown"]
ClinicalAlertLevel = Literal["none", "watch", "moderate", "high"]


class CatCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    avatar_key: str | None = Field(default=None, max_length=40)
    sex: CatSex = "unknown"
    breed: str | None = Field(default=None, max_length=120)
    birth_date: date | None = None
    age_months: int = Field(..., ge=1, le=240)
    weight_kg: float = Field(..., ge=MIN_WEIGHT_KG, le=MAX_WEIGHT_KG)
    ideal_weight_kg: float | None = Field(default=None, ge=MIN_WEIGHT_KG, le=MAX_WEIGHT_KG)
    bcs: int | None = Field(default=None, ge=MIN_BCS, le=MAX_BCS)
    neutered: bool = True
    activity_level: ActivityLevel = "moderate"
    life_stage: LifeStage = "adult"
    goal: DietGoal = "maintenance"
    clinical_conditions: list[str] = Field(default_factory=list)
    restrictions: list[str] = Field(default_factory=list)
    preferred_meals_per_day: int = Field(default=3, ge=MIN_MEALS_PER_DAY, le=MAX_MEALS_PER_DAY)
    notes: str | None = None


class CatUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    avatar_key: str | None = Field(default=None, max_length=40)
    sex: CatSex | None = None
    breed: str | None = Field(default=None, max_length=120)
    birth_date: date | None = None
    age_months: int | None = Field(default=None, ge=1, le=240)
    weight_kg: float | None = Field(default=None, ge=MIN_WEIGHT_KG, le=MAX_WEIGHT_KG)
    ideal_weight_kg: float | None = Field(default=None, ge=MIN_WEIGHT_KG, le=MAX_WEIGHT_KG)
    bcs: int | None = Field(default=None, ge=MIN_BCS, le=MAX_BCS)
    neutered: bool | None = None
    activity_level: ActivityLevel | None = None
    life_stage: LifeStage | None = None
    goal: DietGoal | None = None
    clinical_conditions: list[str] | None = None
    restrictions: list[str] | None = None
    preferred_meals_per_day: int | None = Field(
        default=None, ge=MIN_MEALS_PER_DAY, le=MAX_MEALS_PER_DAY
    )
    notes: str | None = None


class CatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    avatar_key: str | None = None
    sex: CatSex
    breed: str | None
    birth_date: date | None
    age_months: int
    weight_kg: float
    ideal_weight_kg: float | None
    bcs: int | None
    neutered: bool
    activity_level: ActivityLevel
    life_stage: LifeStage
    goal: DietGoal
    clinical_conditions: list[str]
    restrictions: list[str]
    preferred_meals_per_day: int
    notes: str | None
    created_at: datetime
    updated_at: datetime


class CatListResponse(BaseModel):
    items: list[CatResponse]
    total: int


class WeightRecordCreate(BaseModel):
    recorded_at: datetime | None = None
    weight_kg: float = Field(..., ge=MIN_WEIGHT_KG, le=MAX_WEIGHT_KG)
    context: str | None = Field(default=None, max_length=60)
    appetite: str | None = Field(default=None, max_length=40)
    stool: str | None = Field(default=None, max_length=40)
    vomit: str | None = Field(default=None, max_length=40)
    energy: str | None = Field(default=None, max_length=40)
    clinical_alert_level: ClinicalAlertLevel | None = None
    notes: str | None = None


class WeightRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    cat_id: uuid.UUID
    recorded_at: datetime
    weight_kg: float
    context: str | None
    appetite: str | None
    stool: str | None
    vomit: str | None
    energy: str | None
    clinical_alert_level: ClinicalAlertLevel
    notes: str | None


class WeightRecordListResponse(BaseModel):
    items: list[WeightRecordResponse]
    total: int
