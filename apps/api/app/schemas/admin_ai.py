"""Kho tri thức và log AI cho admin (hợp đồng mục 8.6)."""

from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints

from app.enums import AiUse, ChatEngine, KbKind, KbStatus, MessageRole, TriageLevel
from app.schemas.base import Iso, Page, PatchModel, RequestModel, ResponseModel

Title = Annotated[str, StringConstraints(min_length=1, max_length=200)]
SourceLabel = Annotated[str, StringConstraints(max_length=300)]
BodyMarkdown = Annotated[str, StringConstraints(min_length=1, max_length=100_000)]


class KbItem(ResponseModel):
    id: str
    title: str
    kind: KbKind
    status: KbStatus
    ai_use: AiUse
    chunk_count: int
    updated_at: Iso


class KbList(ResponseModel):
    items: list[KbItem]


class KbChunkOut(ResponseModel):
    id: str
    heading: str
    content: str
    ai_use: AiUse


class KbDetail(KbItem):
    body_md: str
    source_label: str
    chunks: list[KbChunkOut]


class KbCreate(RequestModel):
    title: Title
    kind: KbKind
    status: KbStatus
    ai_use: AiUse
    source_label: SourceLabel
    body_md: BodyMarkdown


class KbUpdate(PatchModel):
    title: Title | None = None
    kind: KbKind | None = None
    status: KbStatus | None = None
    ai_use: AiUse | None = None
    source_label: SourceLabel | None = None
    body_md: BodyMarkdown | None = None


class KbSearchIn(RequestModel):
    q: Annotated[str, StringConstraints(min_length=1, max_length=500)]


class KbHit(ResponseModel):
    document_id: str
    title: str
    heading: str
    content: str
    score: float
    answered: bool


class KbSearchOut(ResponseModel):
    items: list[KbHit]


class AiLogResult(StrEnum):
    all = "all"
    tool_error = "tool_error"
    red = "red"
    booked = "booked"


class AiLogItem(ResponseModel):
    id: str
    title: str
    who: str
    engine: ChatEngine
    turns: int
    tool_calls: int
    tool_errors: int
    triage_level: TriageLevel
    created_at: Iso


class AiLogPage(Page[AiLogItem]):
    pass


class AiLogMessage(ResponseModel):
    type: Literal["message"] = "message"
    role: MessageRole
    content: str
    at: Iso


class AiLogTool(ResponseModel):
    type: Literal["tool"] = "tool"
    name: str
    input: dict[str, Any]
    output: dict[str, Any]
    ok: bool
    error_code: str | None
    latency_ms: int
    at: Iso


class AiLogDetail(ResponseModel):
    id: str
    title: str
    who: str
    engine: ChatEngine
    model: str | None
    effort: str | None
    turns: int
    tool_calls: int
    tool_errors: int
    input_tokens: int
    output_tokens: int
    cost_usd: float
    booked_code: str | None
    items: list[Annotated[AiLogMessage | AiLogTool, Field(discriminator="type")]]
