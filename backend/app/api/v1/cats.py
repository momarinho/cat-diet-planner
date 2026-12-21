import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.cat import Cat, WeightRecord
from app.db.session import get_db
from app.schemas.cats import (
    CatCreate,
    CatListResponse,
    CatResponse,
    CatUpdate,
    WeightRecordCreate,
    WeightRecordListResponse,
    WeightRecordResponse,
)
from app.services.plan_service import infer_weight_alert_level

router = APIRouter(prefix="/cats", tags=["cats"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def _get_cat_or_404(session: AsyncSession, cat_id: uuid.UUID) -> Cat:
    cat = (await session.execute(select(Cat).where(Cat.id == cat_id))).scalar_one_or_none()
    if cat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAT_NOT_FOUND")
    return cat


@router.get("", response_model=CatListResponse)
async def list_cats(session: DbSession) -> CatListResponse:
    rows = (await session.execute(select(Cat).order_by(Cat.created_at.desc()))).scalars().all()
    items = [CatResponse.model_validate(row) for row in rows]
    return CatListResponse(items=items, total=len(items))


@router.post("", response_model=CatResponse, status_code=status.HTTP_201_CREATED)
async def create_cat(
    payload: CatCreate,
    session: DbSession,
) -> CatResponse:
    cat = Cat(
        id=uuid.uuid4(),
        name=payload.name,
        avatar_key=payload.avatar_key,
        sex=payload.sex,
        breed=payload.breed,
        birth_date=payload.birth_date,
        age_months=payload.age_months,
        weight_kg=Decimal(str(payload.weight_kg)),
        ideal_weight_kg=(
            Decimal(str(payload.ideal_weight_kg)) if payload.ideal_weight_kg is not None else None
        ),
        bcs=payload.bcs,
        neutered=payload.neutered,
        activity_level=payload.activity_level,
        life_stage=payload.life_stage,
        goal=payload.goal,
        clinical_conditions=payload.clinical_conditions,
        restrictions=payload.restrictions,
        preferred_meals_per_day=payload.preferred_meals_per_day,
        notes=payload.notes,
    )
    session.add(cat)
    await session.commit()
    await session.refresh(cat)
    return CatResponse.model_validate(cat)


@router.get("/{cat_id}", response_model=CatResponse)
async def get_cat(
    cat_id: uuid.UUID,
    session: DbSession,
) -> CatResponse:
    cat = await _get_cat_or_404(session, cat_id)
    return CatResponse.model_validate(cat)


@router.patch("/{cat_id}", response_model=CatResponse)
async def update_cat(
    cat_id: uuid.UUID,
    payload: CatUpdate,
    session: DbSession,
) -> CatResponse:
    cat = await _get_cat_or_404(session, cat_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field in {"weight_kg", "ideal_weight_kg"} and value is not None:
            setattr(cat, field, Decimal(str(value)))
        else:
            setattr(cat, field, value)
    await session.commit()
    await session.refresh(cat)
    return CatResponse.model_validate(cat)


@router.delete("/{cat_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cat(
    cat_id: uuid.UUID,
    session: DbSession,
) -> Response:
    cat = await _get_cat_or_404(session, cat_id)
    await session.delete(cat)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{cat_id}/weights", response_model=WeightRecordListResponse)
async def list_weight_records(
    cat_id: uuid.UUID,
    session: DbSession,
) -> WeightRecordListResponse:
    await _get_cat_or_404(session, cat_id)
    rows = (
        (
            await session.execute(
                select(WeightRecord)
                .where(WeightRecord.cat_id == cat_id)
                .order_by(desc(WeightRecord.recorded_at))
            )
        )
        .scalars()
        .all()
    )
    items = [WeightRecordResponse.model_validate(row) for row in rows]
    return WeightRecordListResponse(items=items, total=len(items))


@router.post(
    "/{cat_id}/weights",
    response_model=WeightRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_weight_record(
    cat_id: uuid.UUID,
    payload: WeightRecordCreate,
    session: DbSession,
) -> WeightRecordResponse:
    cat = await _get_cat_or_404(session, cat_id)
    recorded_at = payload.recorded_at or datetime.now(UTC)

    latest = (
        await session.execute(
            select(WeightRecord)
            .where(WeightRecord.cat_id == cat_id)
            .order_by(desc(WeightRecord.recorded_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    alert_level = payload.clinical_alert_level or infer_weight_alert_level(
        appetite=payload.appetite,
        stool=payload.stool,
        vomit=payload.vomit,
        energy=payload.energy,
        previous_weight_kg=float(latest.weight_kg) if latest is not None else float(cat.weight_kg),
        current_weight_kg=payload.weight_kg,
    )

    record = WeightRecord(
        id=uuid.uuid4(),
        cat_id=cat.id,
        recorded_at=recorded_at,
        weight_kg=Decimal(str(payload.weight_kg)),
        context=payload.context,
        appetite=payload.appetite,
        stool=payload.stool,
        vomit=payload.vomit,
        energy=payload.energy,
        clinical_alert_level=alert_level,
        notes=payload.notes,
    )
    session.add(record)

    if latest is None or recorded_at >= latest.recorded_at:
        cat.weight_kg = Decimal(str(payload.weight_kg))

    await session.commit()
    await session.refresh(record)
    return WeightRecordResponse.model_validate(record)
