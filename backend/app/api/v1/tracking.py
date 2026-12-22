import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import asc, desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.cat import Cat, WeightRecord
from app.db.models.feeding_log import FeedingLog
from app.db.models.food import Food
from app.db.models.plan import DietPlan
from app.db.session import get_db
from app.domain.energy import ActivityLevel, DietGoal, LifeStage, calculate_cat_energy
from app.domain.transition import calculate_transition_schedule
from app.schemas.cats import CatResponse, WeightRecordResponse
from app.schemas.tracking import (
    AppetiteNote,
    DailyFeedingSummary,
    FeedingLogCreate,
    FeedingLogListResponse,
    FeedingLogResponse,
    TransitionDayResponse,
    TransitionScheduleRequest,
    TransitionScheduleResponse,
    VetReportAdherence,
    VetReportEnergyEstimate,
    VetReportResponse,
    WeeklyAdherencePoint,
)
from app.services.plan_service import serialize_plan_response

router = APIRouter(tags=["tracking"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def _get_cat_or_404(session: AsyncSession, cat_id: uuid.UUID) -> Cat:
    cat = (await session.execute(select(Cat).where(Cat.id == cat_id))).scalar_one_or_none()
    if cat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAT_NOT_FOUND")
    return cat


def _to_log_response(row: FeedingLog) -> FeedingLogResponse:
    served = float(row.served_grams)
    leftover = float(row.leftover_grams)
    consumed = max(0.0, round(served - leftover, 2))
    pct = round((consumed / served) * 100.0, 1) if served > 0 else 0.0
    kcal_100g = float(row.kcal_per_100g) if row.kcal_per_100g is not None else None
    kcal_consumed = round(consumed * (kcal_100g / 100.0), 1) if kcal_100g is not None else None
    return FeedingLogResponse(
        id=row.id,
        cat_id=row.cat_id,
        plan_revision_id=row.plan_revision_id,
        log_date=row.log_date,
        meal_number=row.meal_number,
        food_slug=row.food_slug,
        food_name=row.food_name,
        kcal_per_100g=kcal_100g,
        served_grams=served,
        leftover_grams=leftover,
        consumed_grams=consumed,
        consumed_pct=pct,
        kcal_consumed=kcal_consumed,
        appetite_note=cast(AppetiteNote | None, row.appetite_note),
        notes=row.notes,
        created_at=row.created_at,
    )


def _summarize_day(target_date: date, logs: list[FeedingLogResponse]) -> DailyFeedingSummary:
    served = round(sum(item.served_grams for item in logs), 1)
    leftover = round(sum(item.leftover_grams for item in logs), 1)
    consumed = round(sum(item.consumed_grams for item in logs), 1)
    kcal = round(sum(item.kcal_consumed or 0.0 for item in logs), 1)
    adherence = round((consumed / served) * 100.0, 1) if served > 0 else 0.0
    return DailyFeedingSummary(
        log_date=target_date,
        meals_logged=len(logs),
        total_served_grams=served,
        total_leftover_grams=leftover,
        total_consumed_grams=consumed,
        total_kcal_consumed=kcal,
        adherence_pct=adherence,
    )


@router.get("/cats/{cat_id}/feeding-logs", response_model=FeedingLogListResponse)
async def list_feeding_logs(
    cat_id: uuid.UUID,
    session: DbSession,
    target_date: Annotated[date | None, Query(alias="date")] = None,
) -> FeedingLogListResponse:
    await _get_cat_or_404(session, cat_id)
    selected_date = target_date or date.today()
    week_start = selected_date - timedelta(days=6)

    day_rows = (
        (
            await session.execute(
                select(FeedingLog)
                .where(FeedingLog.cat_id == cat_id, FeedingLog.log_date == selected_date)
                .order_by(asc(FeedingLog.meal_number), asc(FeedingLog.created_at))
            )
        )
        .scalars()
        .all()
    )
    items = [_to_log_response(row) for row in day_rows]
    daily_summary = _summarize_day(selected_date, items)

    week_rows = (
        (
            await session.execute(
                select(FeedingLog)
                .where(
                    FeedingLog.cat_id == cat_id,
                    FeedingLog.log_date >= week_start,
                    FeedingLog.log_date <= selected_date,
                )
                .order_by(asc(FeedingLog.log_date))
            )
        )
        .scalars()
        .all()
    )
    by_date: dict[date, list[FeedingLogResponse]] = {}
    for row in week_rows:
        resp = _to_log_response(row)
        by_date.setdefault(resp.log_date, []).append(resp)

    weekly_adherence: list[WeeklyAdherencePoint] = []
    for offset in range(7):
        d = week_start + timedelta(days=offset)
        day_items = by_date.get(d, [])
        summ = _summarize_day(d, day_items)
        weekly_adherence.append(
            WeeklyAdherencePoint(
                log_date=d,
                meals_logged=summ.meals_logged,
                consumed_kcal=summ.total_kcal_consumed,
                adherence_pct=summ.adherence_pct,
                has_refusal=any(i.appetite_note == "refused" for i in day_items),
            )
        )

    return FeedingLogListResponse(
        items=items,
        total=len(items),
        daily_summary=daily_summary,
        weekly_adherence=weekly_adherence,
    )


@router.post(
    "/cats/{cat_id}/feeding-logs",
    response_model=FeedingLogResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_feeding_log(
    cat_id: uuid.UUID,
    payload: FeedingLogCreate,
    session: DbSession,
) -> FeedingLogResponse:
    await _get_cat_or_404(session, cat_id)

    resolved_name = payload.food_name.strip() if payload.food_name else None
    resolved_kcal = payload.kcal_per_100g
    if payload.food_slug:
        food = (
            await session.execute(select(Food).where(Food.slug == payload.food_slug))
        ).scalar_one_or_none()
        if food is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"FOOD_NOT_FOUND:{payload.food_slug}",
            )
        if not resolved_name:
            resolved_name = food.name
        if resolved_kcal is None:
            resolved_kcal = float(food.kcal_per_100g)

    if not resolved_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="FOOD_NAME_OR_SLUG_REQUIRED",
        )

    row = FeedingLog(
        id=uuid.uuid4(),
        cat_id=cat_id,
        plan_revision_id=payload.plan_revision_id,
        log_date=payload.log_date or date.today(),
        meal_number=payload.meal_number,
        food_slug=payload.food_slug,
        food_name=resolved_name,
        kcal_per_100g=Decimal(str(resolved_kcal)) if resolved_kcal is not None else None,
        served_grams=Decimal(str(payload.served_grams)),
        leftover_grams=Decimal(str(payload.leftover_grams)),
        appetite_note=payload.appetite_note,
        notes=payload.notes.strip() if payload.notes else None,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return _to_log_response(row)


@router.delete(
    "/cats/{cat_id}/feeding-logs/{log_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_feeding_log(
    cat_id: uuid.UUID,
    log_id: uuid.UUID,
    session: DbSession,
) -> Response:
    row = (
        await session.execute(
            select(FeedingLog).where(FeedingLog.id == log_id, FeedingLog.cat_id == cat_id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FEEDING_LOG_NOT_FOUND")
    await session.delete(row)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/plans/transition-schedule", response_model=TransitionScheduleResponse)
async def build_transition_schedule(
    payload: TransitionScheduleRequest,
    session: DbSession,
) -> TransitionScheduleResponse:
    old_kcal = payload.old_kcal_per_100g
    old_name = "Ração atual"
    new_kcal = payload.new_kcal_per_100g
    new_name = "Nova ração"

    if payload.old_food_slug:
        old_food = (
            await session.execute(select(Food).where(Food.slug == payload.old_food_slug))
        ).scalar_one_or_none()
        if old_food is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"FOOD_NOT_FOUND:{payload.old_food_slug}",
            )
        old_kcal = float(old_food.kcal_per_100g)
        old_name = old_food.name

    if payload.new_food_slug:
        new_food = (
            await session.execute(select(Food).where(Food.slug == payload.new_food_slug))
        ).scalar_one_or_none()
        if new_food is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"FOOD_NOT_FOUND:{payload.new_food_slug}",
            )
        new_kcal = float(new_food.kcal_per_100g)
        new_name = new_food.name

    if old_kcal is None or new_kcal is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OLD_AND_NEW_FOOD_REQUIRED",
        )

    days = calculate_transition_schedule(
        target_kcal_per_day=payload.target_kcal_per_day,
        old_kcal_per_100g=old_kcal,
        new_kcal_per_100g=new_kcal,
        days=payload.days,
        meals_per_day=payload.meals_per_day,
        start_date=payload.start_date,
    )
    return TransitionScheduleResponse(
        target_kcal_per_day=payload.target_kcal_per_day,
        old_food_name=old_name,
        new_food_name=new_name,
        old_kcal_per_100g=old_kcal,
        new_kcal_per_100g=new_kcal,
        days=payload.days,
        meals_per_day=payload.meals_per_day,
        schedule=[
            TransitionDayResponse(
                day=d.day,
                date=d.date,
                old_share_pct=d.old_share_pct,
                new_share_pct=d.new_share_pct,
                old_kcal=d.old_kcal,
                new_kcal=d.new_kcal,
                old_grams_per_day=d.old_grams_per_day,
                new_grams_per_day=d.new_grams_per_day,
                old_grams_per_meal=d.old_grams_per_meal,
                new_grams_per_meal=d.new_grams_per_meal,
            )
            for d in days
        ],
    )


@router.get("/cats/{cat_id}/vet-report", response_model=VetReportResponse)
async def get_vet_report(
    cat_id: uuid.UUID,
    session: DbSession,
) -> VetReportResponse:
    cat = await _get_cat_or_404(session, cat_id)
    energy = calculate_cat_energy(
        weight_kg=float(cat.weight_kg),
        life_stage=cast(LifeStage, cat.life_stage),
        neutered=cat.neutered,
        bcs=cat.bcs,
        goal=cast(DietGoal, cat.goal),
        ideal_weight_kg=float(cat.ideal_weight_kg) if cat.ideal_weight_kg is not None else None,
        activity_level=cast(ActivityLevel, cat.activity_level),
    )

    weight_rows = (
        (
            await session.execute(
                select(WeightRecord)
                .where(WeightRecord.cat_id == cat_id)
                .order_by(desc(WeightRecord.recorded_at))
                .limit(10)
            )
        )
        .scalars()
        .all()
    )
    delta_kg: float | None = None
    if len(weight_rows) >= 2:
        delta_kg = round(
            float(weight_rows[0].weight_kg) - float(weight_rows[-1].weight_kg),
            2,
        )
    has_high_alert = any(
        cast(Literal["none", "watch", "moderate", "high"], row.clinical_alert_level) == "high"
        for row in weight_rows
    )

    active_plan_row = (
        await session.execute(
            select(DietPlan)
            .options(selectinload(DietPlan.revisions))
            .where(DietPlan.cat_id == cat_id, DietPlan.is_active)
        )
    ).scalar_one_or_none()
    active_plan = serialize_plan_response(active_plan_row) if active_plan_row else None

    today = date.today()
    week_start = today - timedelta(days=6)
    logs = (
        (
            await session.execute(
                select(FeedingLog).where(
                    FeedingLog.cat_id == cat_id,
                    FeedingLog.log_date >= week_start,
                    FeedingLog.log_date <= today,
                )
            )
        )
        .scalars()
        .all()
    )
    by_day: dict[date, list[FeedingLogResponse]] = {}
    refusal_days: set[date] = set()
    for log_row in logs:
        resp = _to_log_response(log_row)
        by_day.setdefault(resp.log_date, []).append(resp)
        if resp.appetite_note == "refused":
            refusal_days.add(resp.log_date)

    logged_day_adherences = [
        _summarize_day(day_key, day_items).adherence_pct for day_key, day_items in by_day.items()
    ]
    avg_adherence = (
        round(sum(logged_day_adherences) / len(logged_day_adherences), 1)
        if logged_day_adherences
        else 0.0
    )

    return VetReportResponse(
        generated_at=datetime.now(UTC),
        cat=CatResponse.model_validate(cat),
        energy_estimate=VetReportEnergyEstimate(
            basis_weight_kg=energy.basis_weight_kg,
            basis_weight_source=energy.basis_weight_source,
            rer_kcal=energy.rer_kcal,
            der_factor=energy.der_factor,
            der_kcal=energy.der_kcal,
            warnings=list(energy.warnings),
        ),
        recent_weights=[WeightRecordResponse.model_validate(row) for row in weight_rows],
        weight_delta_kg=delta_kg,
        has_high_alert=has_high_alert,
        active_plan=active_plan,
        feeding_adherence_7d=VetReportAdherence(
            window_days=7,
            avg_adherence_pct=avg_adherence,
            total_meals_logged=len(logs),
            days_with_refusal=len(refusal_days),
        ),
    )
