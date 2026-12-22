import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.ai.guardrails import GuardrailStatus
from app.schemas.knowledge import RetrievedChunkResponse


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    locale: Literal["pt-BR", "en"] = "pt-BR"
    cat_id: uuid.UUID | None = None
    conversation_id: uuid.UUID | None = None


class AssistantAlertResponse(BaseModel):
    level: Literal["info", "caution", "critical"]
    code: str
    message: str
    source_key: str | None = None


class ToolCallTraceResponse(BaseModel):
    name: str
    arguments: dict[str, Any]
    result: dict[str, Any]
    is_error: bool = False


class AssistantChatResponse(BaseModel):
    run_id: uuid.UUID
    conversation_id: uuid.UUID
    guardrail_status: GuardrailStatus
    answer: str
    alerts: list[AssistantAlertResponse]
    citations: list[str]
    invalid_citations: list[str]
    ungrounded_numbers: list[str]
    tool_calls: list[ToolCallTraceResponse]
    retrieved_chunks: list[RetrievedChunkResponse]
    warnings: list[str]
    abstained: bool
    draft_plan_suggestion: dict[str, Any] | None = None
    model_name: str
    embedding_model: str
    prompt_version: str
    latency_ms: int


class AssistantRunSummary(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID | None
    cat_id: uuid.UUID | None
    locale: str
    user_message: str
    guardrail_status: GuardrailStatus
    tool_calls: list[dict[str, Any]]
    citations: list[str]
    abstained: bool
    model_name: str
    prompt_version: str
    latency_ms: int | None
    created_at: datetime


class AssistantRunListResponse(BaseModel):
    items: list[AssistantRunSummary]
    total: int
