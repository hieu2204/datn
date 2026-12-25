"""Nhật ký AI cho admin: đọc hội thoại, tool đã gọi, token và tiền."""

from datetime import timedelta
from typing import Any

from sqlalchemy import Select, exists, func, select
from sqlalchemy.orm import Session

from app.ai.privacy import redact, redact_json
from app.core import clock
from app.core.errors import AppError, ErrorCode
from app.core.text import fold
from app.enums import MessageRole, TriageLevel
from app.models import Account, AiUsage, Appointment, Conversation, Message, ToolLog
from app.schemas.admin_ai import (
    AiLogDetail,
    AiLogItem,
    AiLogMessage,
    AiLogPage,
    AiLogResult,
    AiLogTool,
)
from app.schemas.base import PageParams

GUEST_LABEL = "Khách"


def _count(model: Any, *conditions: Any) -> Any:
    return (
        select(func.count())
        .select_from(model)
        .where(model.conversation_id == Conversation.id, *conditions)
        .correlate(Conversation)
        .scalar_subquery()
    )


def _summary_query() -> Select[Any]:
    return select(
        Conversation,
        Account.full_name.label("who"),
        _count(Message, Message.role == MessageRole.user).label("turns"),
        _count(ToolLog).label("tool_calls"),
        _count(ToolLog, ToolLog.ok.is_(False)).label("tool_errors"),
    ).outerjoin(Account, Account.id == Conversation.account_id)


def _summary(row: Any) -> dict[str, Any]:
    conversation = row.Conversation
    return {
        "id": conversation.id,
        "title": redact(conversation.title),
        "who": row.who or GUEST_LABEL,
        "engine": conversation.engine,
        "turns": row.turns,
        "tool_calls": row.tool_calls,
        "tool_errors": row.tool_errors,
    }


def list_logs(
    db: Session, q: str | None, result: AiLogResult, days: int, paging: PageParams
) -> AiLogPage:
    query = _summary_query().where(Conversation.created_at >= clock.now(db) - timedelta(days=days))
    if result == AiLogResult.red:
        query = query.where(Conversation.triage_level == TriageLevel.red)
    elif result == AiLogResult.tool_error:
        query = query.where(
            exists().where(ToolLog.conversation_id == Conversation.id, ToolLog.ok.is_(False))
        )
    elif result == AiLogResult.booked:
        query = query.where(exists().where(Appointment.conversation_id == Conversation.id))
    query = query.order_by(Conversation.created_at.desc(), Conversation.id)
    if q and q.strip():
        # Tìm không dấu trên tiêu đề và tên; hội thoại chỉ giữ 90 ngày nên đủ nhỏ để lọc ở đây.
        wanted = fold(q)
        rows = [
            row
            for row in db.execute(query)
            if wanted in fold(f"{row.Conversation.title} {row.who or GUEST_LABEL}")
        ]
        total, rows = len(rows), rows[paging.offset : paging.offset + paging.page_size]
    else:
        total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
        rows = db.execute(query.offset(paging.offset).limit(paging.page_size)).all()
    return AiLogPage(
        items=[
            AiLogItem(
                **_summary(row),
                triage_level=row.Conversation.triage_level,
                created_at=row.Conversation.created_at,
            )
            for row in rows
        ],
        total=total,
        page=paging.page,
        page_size=paging.page_size,
    )


def get_log(db: Session, conversation_id: str) -> AiLogDetail:
    row = db.execute(_summary_query().where(Conversation.id == conversation_id)).one_or_none()
    if row is None:
        raise AppError(ErrorCode.NOT_FOUND)
    conversation = row.Conversation
    usage = db.execute(
        select(
            func.coalesce(
                func.sum(
                    AiUsage.input_tokens + AiUsage.cache_read_tokens + AiUsage.cache_write_tokens
                ),
                0,
            ),
            func.coalesce(func.sum(AiUsage.output_tokens), 0),
            func.coalesce(func.sum(AiUsage.cost_usd), 0),
        ).where(AiUsage.conversation_id == conversation_id)
    ).one()
    messages = db.scalars(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.seq)
    ).all()
    calls = db.scalars(
        select(ToolLog)
        .where(ToolLog.conversation_id == conversation_id)
        .order_by(ToolLog.created_at, ToolLog.id)
    ).all()
    by_message: dict[str | None, list[AiLogTool]] = {}
    for call in calls:
        by_message.setdefault(call.message_id, []).append(
            AiLogTool(
                name=call.name,
                input=redact_json(call.input),
                output=redact_json(call.output),
                ok=call.ok,
                error_code=call.error_code,
                latency_ms=call.latency_ms,
                at=call.created_at,
            )
        )
    items: list[AiLogMessage | AiLogTool] = []
    for message in messages:
        # Tool chạy trước khi có câu trả lời của lượt đó.
        items += by_message.pop(message.id, [])
        items.append(
            AiLogMessage(role=message.role, content=redact(message.content), at=message.created_at)
        )
    for orphans in by_message.values():
        items += orphans
    return AiLogDetail(
        **_summary(row),
        model=conversation.model,
        effort=conversation.state.get("effort"),
        input_tokens=usage[0],
        output_tokens=usage[1],
        cost_usd=float(usage[2]),
        booked_code=db.scalar(
            select(Appointment.code)
            .where(Appointment.conversation_id == conversation_id)
            .order_by(Appointment.created_at.desc())
            .limit(1)
        ),
        items=items,
    )
