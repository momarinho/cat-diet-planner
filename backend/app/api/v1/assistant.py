import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agent import run_assistant
from app.core.config import get_settings
from app.db.models.knowledge import AssistantRun
from app.db.session import get_db
from app.schemas.assistant import (
    AssistantAlertResponse,
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantRunListResponse,
    AssistantRunSummary,
    ToolCallTraceResponse,
)
from app.schemas.knowledge import RetrievedChunkResponse

router = APIRouter(prefix="/assistant", tags=["assistant"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.post("/chat", response_model=AssistantChatResponse)
async def assistant_chat(
    payload: AssistantChatRequest,
    session: DbSession,
) -> AssistantChatResponse:
    settings = get_settings()
    result = await run_assistant(
        session=session,
        settings=settings,
        message=payload.message,
        locale=payload.locale,
        cat_id=payload.cat_id,
        conversation_id=payload.conversation_id,
    )
    return AssistantChatResponse(
        run_id=result.run_id,
        conversation_id=result.conversation_id,
        guardrail_status=result.guardrail_status,
        answer=result.answer,
        alerts=[
            AssistantAlertResponse(
                level=a.level,
                code=a.code,
                message=a.message,
                source_key=a.source_key,
            )
            for a in result.alerts
        ],
        citations=list(result.citations),
        invalid_citations=list(result.invalid_citations),
        ungrounded_numbers=list(result.ungrounded_numbers),
        tool_calls=[
            ToolCallTraceResponse(
                name=tc.name,
                arguments=tc.arguments,
                result=tc.result,
                is_error=tc.is_error,
            )
            for tc in result.tool_calls
        ],
        retrieved_chunks=[
            RetrievedChunkResponse(
                chunk_id=c.chunk_id,
                source_key=c.source_key,
                source_org=c.source_org,
                title=c.title,
                url=c.url,
                section_title=c.section_title,
                content=c.content,
                language=c.language,
                tags=list(c.tags),
                fts_rank=c.fts_rank,
                vec_rank=c.vec_rank,
                vec_similarity=c.vec_similarity,
                rrf_score=c.rrf_score,
            )
            for c in result.retrieved_chunks
        ],
        warnings=list(result.warnings),
        abstained=result.abstained,
        draft_plan_suggestion=result.draft_plan_suggestion,
        model_name=result.model_name,
        embedding_model=result.embedding_model,
        prompt_version=result.prompt_version,
        latency_ms=result.latency_ms,
    )


@router.get("/runs", response_model=AssistantRunListResponse)
async def list_assistant_runs(
    session: DbSession,
    cat_id: uuid.UUID | None = None,
    conversation_id: uuid.UUID | None = None,
    limit: int = Query(default=20, ge=1, le=100),
) -> AssistantRunListResponse:
    stmt = select(AssistantRun).order_by(desc(AssistantRun.created_at)).limit(limit)
    if cat_id is not None:
        stmt = stmt.where(AssistantRun.cat_id == cat_id)
    if conversation_id is not None:
        stmt = stmt.where(AssistantRun.conversation_id == conversation_id)
    rows = (await session.execute(stmt)).scalars().all()
    items = [
        AssistantRunSummary(
            id=row.id,
            conversation_id=row.conversation_id,
            cat_id=row.cat_id,
            locale=row.locale,
            user_message=row.user_message,
            guardrail_status=row.guardrail_status,
            tool_calls=row.tool_calls,
            citations=list(row.response_payload.get("citations", [])),
            abstained=bool(row.response_payload.get("abstained", False)),
            model_name=row.model_name,
            prompt_version=row.prompt_version,
            latency_ms=row.latency_ms,
            created_at=row.created_at,
        )
        for row in rows
    ]
    return AssistantRunListResponse(items=items, total=len(items))
