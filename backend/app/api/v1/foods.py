from fastapi import APIRouter, HTTPException, Query

from app.domain.toxicity import normalize_text
from app.schemas.foods import (
    FoodCategory,
    FoodListResponse,
    FoodResponse,
    ToxicIngredientListResponse,
    ToxicSeveritySeed,
)
from app.services.catalog_loader import load_foods_catalog, load_toxic_ingredients_seed

router = APIRouter(tags=["foods"])


@router.get("/foods", response_model=FoodListResponse)
async def list_foods(
    q: str | None = Query(default=None, max_length=100),
    category: FoodCategory | None = None,
    complete_only: bool = False,
    max_phosphorus_per_1000kcal: float | None = Query(default=None, gt=0),
    exclude_ingredient: str | None = Query(default=None, max_length=100),
) -> FoodListResponse:
    items = list(load_foods_catalog())

    if category is not None:
        items = [item for item in items if item.category == category]
    if complete_only:
        items = [item for item in items if item.is_complete_balanced]
    if max_phosphorus_per_1000kcal is not None:
        items = [
            item
            for item in items
            if item.phosphorus_g_per_1000kcal is not None
            and item.phosphorus_g_per_1000kcal <= max_phosphorus_per_1000kcal
        ]
    if q:
        norm_q = normalize_text(q)
        items = [
            item
            for item in items
            if norm_q
            in normalize_text(f"{item.name} {item.brand or ''} {item.ingredients_raw or ''}")
        ]
    if exclude_ingredient:
        norm_ex = normalize_text(exclude_ingredient)
        items = [
            item
            for item in items
            if norm_ex not in normalize_text(f"{item.name} {item.ingredients_raw or ''}")
        ]

    return FoodListResponse(items=items, total=len(items))


@router.get("/foods/{slug}", response_model=FoodResponse)
async def get_food_by_slug(slug: str) -> FoodResponse:
    for item in load_foods_catalog():
        if item.slug == slug:
            return item
    raise HTTPException(status_code=404, detail="FOOD_NOT_FOUND")


@router.get("/toxic-ingredients", response_model=ToxicIngredientListResponse)
async def list_toxic_ingredients(
    q: str | None = Query(default=None, max_length=100),
    severity: ToxicSeveritySeed | None = None,
) -> ToxicIngredientListResponse:
    items = list(load_toxic_ingredients_seed())

    if severity is not None:
        items = [item for item in items if item.severity == severity]
    if q:
        norm_q = normalize_text(q)
        items = [
            item
            for item in items
            if norm_q in normalize_text(f"{item.canonical_name} {' '.join(item.aliases)}")
        ]

    return ToxicIngredientListResponse(items=items, total=len(items))
