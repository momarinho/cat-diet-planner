from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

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


class LabelParseRequest(BaseModel):
    raw_text: str | None = Field(default=None, max_length=6000)
    image_base64: str | None = Field(default=None, max_length=7_500_000)

    @model_validator(mode="after")
    def require_input(self) -> "LabelParseRequest":
        has_text = bool(self.raw_text and self.raw_text.strip())
        has_img = bool(self.image_base64 and self.image_base64.strip())
        if not has_text and not has_img:
            raise ValueError("raw_text or image_base64 is required")
        return self


class LabelParseResponse(BaseModel):
    ocr_used: bool
    ocr_engine: str | None = None
    raw_text: str
    name: str | None = None
    category: FoodCategory
    kcal_per_100g: float | None = None
    protein_pct: float | None = None
    fat_pct: float | None = None
    fiber_pct: float | None = None
    moisture_pct: float | None = None
    phosphorus_pct: float | None = None
    phosphorus_g_per_1000kcal: float | None = None
    sodium_mg_per_100g: float | None = None
    ingredients_raw: str | None = None
    extracted_fields: list[str]
    toxic_detected: bool
    toxic_term: str | None = None
    toxic_severity: str | None = None
    warnings: list[str]
