import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.cat import Cat
from app.db.models.plan import DietPlan
from app.db.session import get_db
from app.schemas.plans import (
    DietPlanCreateRequest,
    DietPlanListResponse,
    DietPlanResponse,
    DietPlanRevisionCreateRequest,
    DietPlanRollbackRequest,
    PlanPreviewRequest,
    PlanPreviewResponse,
)
from app.services.plan_service import (
    PlanError,
    activate_plan,
    append_plan_revision,
    build_deterministic_plan_preview,
    create_plan_with_initial_revision,
    get_plan_with_revisions,
    rollback_plan_revision,
    serialize_plan_response,
)

router = APIRouter(tags=["plans"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def _get_cat_or_404(session: AsyncSession, cat_id: uuid.UUID) -> Cat:
    cat = (await session.execute(select(Cat).where(Cat.id == cat_id))).scalar_one_or_none()
    if cat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAT_NOT_FOUND")
    return cat


@router.post("/plans/preview", response_model=PlanPreviewResponse)
async def preview_plan(
    payload: PlanPreviewRequest,
    session: DbSession,
) -> PlanPreviewResponse:
    cat = await _get_cat_or_404(session, payload.cat_id)
    try:
        return await build_deterministic_plan_preview(
            session,
            cat=cat,
            dry_food_slug=payload.dry_food_slug,
            wet_food_slug=payload.wet_food_slug,
            dry_share_pct=payload.dry_share_pct,
            meals_per_day=payload.meals_per_day,
        )
    except PlanError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.code) from exc


@router.get("/cats/{cat_id}/plans", response_model=DietPlanListResponse)
async def list_cat_plans(
    cat_id: uuid.UUID,
    session: DbSession,
) -> DietPlanListResponse:
    await _get_cat_or_404(session, cat_id)
    rows = (
        (
            await session.execute(
                select(DietPlan)
                .options(selectinload(DietPlan.revisions))
                .where(DietPlan.cat_id == cat_id)
                .order_by(DietPlan.is_active.desc(), DietPlan.updated_at.desc())
            )
        )
        .scalars()
        .all()
    )
    items = [serialize_plan_response(row) for row in rows]
    return DietPlanListResponse(items=items, total=len(items))


@router.post(
    "/cats/{cat_id}/plans",
    response_model=DietPlanResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_cat_plan(
    cat_id: uuid.UUID,
    payload: DietPlanCreateRequest,
    session: DbSession,
) -> DietPlanResponse:
    cat = await _get_cat_or_404(session, cat_id)
    try:
        plan = await create_plan_with_initial_revision(
            session,
            cat=cat,
            name=payload.name,
            dry_food_slug=payload.dry_food_slug,
            wet_food_slug=payload.wet_food_slug,
            dry_share_pct=payload.dry_share_pct,
            meals_per_day=payload.meals_per_day,
            change_reason=payload.change_reason,
            actor_type=payload.actor_type,
            activate=payload.activate,
        )
    except PlanError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.code) from exc
    return serialize_plan_response(plan)


@router.get("/plans/{plan_id}", response_model=DietPlanResponse)
async def get_plan(
    plan_id: uuid.UUID,
    session: DbSession,
) -> DietPlanResponse:
    try:
        plan = await get_plan_with_revisions(session, plan_id)
    except PlanError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.code) from exc
    return serialize_plan_response(plan)


@router.post(
    "/plans/{plan_id}/revisions",
    response_model=DietPlanResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_plan_revision(
    plan_id: uuid.UUID,
    payload: DietPlanRevisionCreateRequest,
    session: DbSession,
) -> DietPlanResponse:
    try:
        plan = await append_plan_revision(
            session,
            plan_id=plan_id,
            dry_food_slug=payload.dry_food_slug,
            wet_food_slug=payload.wet_food_slug,
            dry_share_pct=payload.dry_share_pct,
            meals_per_day=payload.meals_per_day,
            change_reason=payload.change_reason,
            actor_type=payload.actor_type,
        )
    except PlanError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.code) from exc
    return serialize_plan_response(plan)


@router.post(
    "/plans/{plan_id}/rollback",
    response_model=DietPlanResponse,
    status_code=status.HTTP_201_CREATED,
)
async def rollback_plan(
    plan_id: uuid.UUID,
    payload: DietPlanRollbackRequest,
    session: DbSession,
) -> DietPlanResponse:
    try:
        plan = await rollback_plan_revision(
            session,
            plan_id=plan_id,
            target_revision_id=payload.target_revision_id,
            change_reason=payload.change_reason,
        )
    except PlanError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.code) from exc
    return serialize_plan_response(plan)


@router.post("/plans/{plan_id}/activate", response_model=DietPlanResponse)
async def activate_plan_endpoint(
    plan_id: uuid.UUID,
    session: DbSession,
) -> DietPlanResponse:
    try:
        plan = await activate_plan(session, plan_id)
    except PlanError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.code) from exc
    return serialize_plan_response(plan)
