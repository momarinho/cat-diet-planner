from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.food import Food, ToxicIngredient
from app.db.session import get_db
from app.domain.feeding import calculate_phosphorus_g_per_1000kcal
from app.domain.toxicity import normalize_text
from app.schemas.foods import (
    FoodCategory,
    FoodListResponse,
    FoodResponse,
    ToxicIngredientListResponse,
    ToxicIngredientSeedItem,
    ToxicSeveritySeed,
)

router = APIRouter(tags=["foods"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


def _to_food_response(row: Food) -> FoodResponse:
    kcal = float(row.kcal_per_100g)
    phos = float(row.phosphorus_pct) if row.phosphorus_pct is not None else None
    return FoodResponse(
        slug=row.slug,
        name=row.name,
        brand=row.brand,
        category=row.category,
        kcal_per_100g=kcal,
        protein_pct=float(row.protein_pct) if row.protein_pct is not None else None,
        fat_pct=float(row.fat_pct) if row.fat_pct is not None else None,
        fiber_pct=float(row.fiber_pct) if row.fiber_pct is not None else None,
        moisture_pct=float(row.moisture_pct) if row.moisture_pct is not None else None,
        carb_pct=float(row.carb_pct) if row.carb_pct is not None else None,
        phosphorus_pct=phos,
        sodium_mg_per_100g=(
            float(row.sodium_mg_per_100g) if row.sodium_mg_per_100g is not None else None
        ),
        ingredients_raw=row.ingredients_raw,
        is_complete_balanced=row.is_complete_balanced,
        source_name=row.source_name,
        source_url=row.source_url,
        verified_at=row.verified_at,
        phosphorus_g_per_1000kcal=calculate_phosphorus_g_per_1000kcal(phos, kcal),
    )


def _to_toxic_response(row: ToxicIngredient) -> ToxicIngredientSeedItem:
    return ToxicIngredientSeedItem(
        source_key=row.source_key,
        canonical_name=row.canonical_name,
        aliases=list(row.aliases),
        severity=row.severity,
        clinical_effects_code=row.clinical_effects_code,
        recommended_action_code=row.recommended_action_code,
        clinical_effects=row.clinical_effects,
        recommended_action=row.recommended_action,
        source_name=row.source_name,
        source_url=row.source_url,
    )


@router.get("/foods", response_model=FoodListResponse)
async def list_foods(
    session: DbSession,
    q: str | None = Query(default=None, max_length=100),
    category: FoodCategory | None = None,
    complete_only: bool = False,
    max_phosphorus_per_1000kcal: float | None = Query(default=None, gt=0),
    exclude_ingredient: str | None = Query(default=None, max_length=100),
) -> FoodListResponse:
    stmt = select(Food).order_by(Food.name.asc())
    if category is not None:
        stmt = stmt.where(Food.category == category)
    if complete_only:
        stmt = stmt.where(Food.is_complete_balanced)

    rows = (await session.execute(stmt)).scalars().all()
    items = [_to_food_response(row) for row in rows]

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
async def get_food_by_slug(slug: str, session: DbSession) -> FoodResponse:
    row = (await session.execute(select(Food).where(Food.slug == slug))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="FOOD_NOT_FOUND")
    return _to_food_response(row)


@router.get("/toxic-ingredients", response_model=ToxicIngredientListResponse)
async def list_toxic_ingredients(
    session: DbSession,
    q: str | None = Query(default=None, max_length=100),
    severity: ToxicSeveritySeed | None = None,
) -> ToxicIngredientListResponse:
    stmt = select(ToxicIngredient).order_by(ToxicIngredient.canonical_name.asc())
    if severity is not None:
        stmt = stmt.where(ToxicIngredient.severity == severity)

    rows = (await session.execute(stmt)).scalars().all()
    items = [_to_toxic_response(row) for row in rows]

    if q:
        norm_q = normalize_text(q)
        items = [
            item
            for item in items
            if norm_q in normalize_text(f"{item.canonical_name} {' '.join(item.aliases)}")
        ]

    return ToxicIngredientListResponse(items=items, total=len(items))
