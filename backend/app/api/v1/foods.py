import re
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.tools import load_toxic_catalog_from_db
from app.db.models.food import Food, ToxicIngredient
from app.db.session import get_db
from app.domain.feeding import calculate_phosphorus_g_per_1000kcal
from app.domain.label_parser import parse_food_label_text
from app.domain.toxicity import check_toxic_ingredient, normalize_text
from app.schemas.foods import (
    FoodCategory,
    FoodCreateRequest,
    FoodListResponse,
    FoodResponse,
    LabelParseRequest,
    LabelParseResponse,
    ToxicIngredientListResponse,
    ToxicIngredientSeedItem,
    ToxicSeveritySeed,
)
from app.services.label_ocr import OcrError, run_tesseract_ocr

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
        is_custom=bool(row.extra_metadata.get("custom", False)),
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


def _slugify(value: str) -> str:
    norm = normalize_text(value)
    slug = re.sub(r"[^a-z0-9]+", "-", norm).strip("-")
    return slug[:80] or "custom-food"


def _to_dec(value: float | None) -> Decimal | None:
    return Decimal(str(value)) if value is not None else None


@router.post("/foods", response_model=FoodResponse, status_code=status.HTTP_201_CREATED)
async def create_custom_food(
    payload: FoodCreateRequest,
    session: DbSession,
) -> FoodResponse:
    toxic_catalog = await load_toxic_catalog_from_db(session)
    for text_field in (payload.name, payload.ingredients_raw or ""):
        if text_field.strip():
            tox = check_toxic_ingredient(text_field, toxic_catalog)
            if tox.is_toxic:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"TOXIC_INGREDIENT_IN_FOOD:{tox.canonical_name}",
                )

    base_slug = f"custom-{_slugify(payload.name)}"
    existing = (
        await session.execute(select(Food.slug).where(Food.slug == base_slug))
    ).scalar_one_or_none()
    slug = f"{base_slug}-{uuid.uuid4().hex[:6]}" if existing else base_slug

    row = Food(
        id=uuid.uuid4(),
        slug=slug,
        name=payload.name.strip(),
        brand=payload.brand.strip() if payload.brand else None,
        category=payload.category,
        kcal_per_100g=Decimal(str(payload.kcal_per_100g)),
        protein_pct=_to_dec(payload.protein_pct),
        fat_pct=_to_dec(payload.fat_pct),
        fiber_pct=_to_dec(payload.fiber_pct),
        moisture_pct=_to_dec(payload.moisture_pct),
        carb_pct=_to_dec(payload.carb_pct),
        phosphorus_pct=_to_dec(payload.phosphorus_pct),
        sodium_mg_per_100g=_to_dec(payload.sodium_mg_per_100g),
        ingredients_raw=payload.ingredients_raw.strip() if payload.ingredients_raw else None,
        is_complete_balanced=payload.is_complete_balanced,
        source_name=payload.source_name.strip(),
        source_url=payload.source_url,
        verified_at=date.today(),
        extra_metadata={"custom": True},
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return _to_food_response(row)


@router.post("/foods/parse-label", response_model=LabelParseResponse)
async def parse_food_label(
    payload: LabelParseRequest,
    session: DbSession,
) -> LabelParseResponse:
    ocr_used = False
    ocr_engine: str | None = None
    raw_text = (payload.raw_text or "").strip()

    if payload.image_base64 and payload.image_base64.strip():
        try:
            ocr_result = await run_tesseract_ocr(payload.image_base64)
        except OcrError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.code) from exc
        ocr_used = True
        ocr_engine = ocr_result.engine
        raw_text = (f"{raw_text}\n{ocr_result.text}" if raw_text else ocr_result.text).strip()

    parsed = parse_food_label_text(raw_text)
    toxic_catalog = await load_toxic_catalog_from_db(session)
    tox_target = parsed.ingredients_raw or raw_text
    tox_res = check_toxic_ingredient(tox_target, toxic_catalog) if tox_target.strip() else None

    warnings = list(parsed.warnings)
    toxic_detected = bool(tox_res and tox_res.is_toxic)
    if toxic_detected and "TOXIC_INGREDIENT_DETECTED" not in warnings:
        warnings.append("TOXIC_INGREDIENT_DETECTED")

    return LabelParseResponse(
        ocr_used=ocr_used,
        ocr_engine=ocr_engine,
        raw_text=raw_text[:6000],
        name=parsed.name,
        category=parsed.category,
        kcal_per_100g=parsed.kcal_per_100g,
        protein_pct=parsed.protein_pct,
        fat_pct=parsed.fat_pct,
        fiber_pct=parsed.fiber_pct,
        moisture_pct=parsed.moisture_pct,
        phosphorus_pct=parsed.phosphorus_pct,
        phosphorus_g_per_1000kcal=parsed.phosphorus_g_per_1000kcal,
        sodium_mg_per_100g=parsed.sodium_mg_per_100g,
        ingredients_raw=parsed.ingredients_raw,
        extracted_fields=list(parsed.extracted_fields),
        toxic_detected=toxic_detected,
        toxic_term=tox_res.matched_term if tox_res and tox_res.is_toxic else None,
        toxic_severity=tox_res.severity if tox_res and tox_res.is_toxic else None,
        warnings=warnings,
    )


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
