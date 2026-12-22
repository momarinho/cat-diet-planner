from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

FoodCategory = Literal["dry", "wet", "therapeutic", "natural", "treat"]
ToxicSeveritySeed = Literal["blocked_critical", "blocked_high", "caution"]


class FoodSeedItem(BaseModel):
    slug: str
    name: str
    brand: str | None = None
    category: FoodCategory
    kcal_per_100g: float = Field(..., gt=0)
    protein_pct: float | None = Field(default=None, ge=0, le=100)
    fat_pct: float | None = Field(default=None, ge=0, le=100)
    fiber_pct: float | None = Field(default=None, ge=0, le=100)
    moisture_pct: float | None = Field(default=None, ge=0, le=100)
    carb_pct: float | None = Field(default=None, ge=0, le=100)
    phosphorus_pct: float | None = Field(default=None, ge=0, le=10)
    sodium_mg_per_100g: float | None = Field(default=None, ge=0)
    ingredients_raw: str | None = None
    is_complete_balanced: bool = True
    source_name: str
    source_url: str | None = None
    verified_at: date | None = None


class FoodCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    brand: str | None = Field(default=None, max_length=120)
    category: FoodCategory
    kcal_per_100g: float = Field(..., gt=0, le=1000)
    protein_pct: float | None = Field(default=None, ge=0, le=100)
    fat_pct: float | None = Field(default=None, ge=0, le=100)
    fiber_pct: float | None = Field(default=None, ge=0, le=100)
    moisture_pct: float | None = Field(default=None, ge=0, le=100)
    carb_pct: float | None = Field(default=None, ge=0, le=100)
    phosphorus_pct: float | None = Field(default=None, ge=0, le=10)
    sodium_mg_per_100g: float | None = Field(default=None, ge=0, le=10000)
    ingredients_raw: str | None = Field(default=None, max_length=2000)
    is_complete_balanced: bool = True
    source_name: str = Field(default="Rótulo do tutor", min_length=1, max_length=160)
    source_url: str | None = Field(default=None, max_length=400)


class FoodResponse(FoodSeedItem):
    phosphorus_g_per_1000kcal: float | None = None
    is_custom: bool = False


class FoodListResponse(BaseModel):
    items: list[FoodResponse]
    total: int


class ToxicIngredientSeedItem(BaseModel):
    source_key: str
    canonical_name: str
    aliases: list[str] = Field(..., min_length=1)
    severity: ToxicSeveritySeed
    clinical_effects_code: str
    recommended_action_code: str
    clinical_effects: dict[str, str]
    recommended_action: dict[str, str]
    source_name: str
    source_url: str | None = None


class ToxicIngredientListResponse(BaseModel):
    items: list[ToxicIngredientSeedItem]
    total: int
