"""Ngân sách và hạn mức Claude. Mỗi lượt giữ trước một khoản, xong thì ghi số thật.

Dùng giờ thật: tiền và hạn mức không phụ thuộc đồng hồ demo.
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core import clock, settings_store
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.security import Actor
from app.enums import Role, UsageStatus
from app.models import Account, AiUsage, new_id
from app.schemas.chat import FallbackReason

MILLION = Decimal(1_000_000)


@dataclass(frozen=True)
class Price:
    """USD cho một triệu token: vào, ra, đọc bộ nhớ đệm. Ghi bộ nhớ đệm bằng 1,25 lần giá vào."""

    input: Decimal
    output: Decimal
    cache_read: Decimal


PRICES = {
    "claude-opus-5-6": Price(Decimal("4"), Decimal("20"), Decimal("0.2")),
    "claude-opus-5-5": Price(Decimal("4"), Decimal("20"), Decimal("0.2")),
    "claude-sonnet-5-6": Price(Decimal("2"), Decimal("10"), Decimal("0.1")),
    "claude-haiku-5-5": Price(Decimal("0.1"), Decimal("0.5"), Decimal("0.01")),
}
# Model lạ trong cài đặt thì tính theo giá cao nhất để không vượt ngân sách.
_FALLBACK_PRICE = PRICES["claude-opus-5-6"]

# Khoản giữ trước cho một lượt: cao hơn lượt thường gặp, thấp hơn trường hợp xấu nhất.
_ESTIMATED_INPUT, _ESTIMATED_OUTPUT = 15_000, 3_000
_LOCK = "antam-ai-budget"


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


def cost_of(model: str, usage: Usage) -> Decimal:
    price = PRICES.get(model, _FALLBACK_PRICE)
    total = (
        usage.input_tokens * price.input
        + usage.cache_write_tokens * price.input * Decimal("1.25")
        + usage.cache_read_tokens * price.cache_read
        + usage.output_tokens * price.output
    )
    return (total / MILLION).quantize(Decimal("0.000001"))


def _vn_midnight(day: date) -> datetime:
    return datetime.combine(day, time(), clock.VN_TZ)


def _blocked(db: Session, actor: Actor, model: str) -> FallbackReason | None:
    config = settings_store.get_group(db, "ai")
    today = clock.to_vn(clock.real_now()).date()
    day, month = _vn_midnight(today), _vn_midnight(today.replace(day=1))
    spent_month, spent_day = db.execute(
        select(
            func.coalesce(func.sum(AiUsage.cost_usd), 0),
            func.coalesce(func.sum(AiUsage.cost_usd).filter(AiUsage.created_at >= day), 0),
        ).where(AiUsage.created_at >= month)
    ).one()
    estimate = _estimate(model)
    if (
        spent_month + estimate > Decimal(str(config["monthly_budget_usd"]))
        or spent_day + estimate > Decimal(str(config["daily_budget_usd"]))
    ):  # fmt: skip
        return "budget"
    turns = db.scalar(
        select(func.count()).where(AiUsage.account_id == actor.id, AiUsage.created_at >= day)
    )
    return "user_limit" if turns >= config["claude_turns_per_user_day"] else None


def _estimate(model: str) -> Decimal:
    return cost_of(model, Usage(input_tokens=_ESTIMATED_INPUT, output_tokens=_ESTIMATED_OUTPUT))


def has_key() -> bool:
    return bool(settings.anthropic_api_key.get_secret_value())


def why_basic(db: Session, actor: Actor | None, model: str) -> FallbackReason | None:
    """Lý do phải dùng engine cơ bản; None nếu dùng được Claude."""
    if not has_key():
        return "no_key"
    if actor is None or actor.role != Role.patient or not has_consent(db, actor):
        return "no_consent"
    return _blocked(db, actor, model)


def has_consent(db: Session, actor: Actor) -> bool:
    return db.scalar(select(Account.ai_consent_at).where(Account.id == actor.id)) is not None


def reserve(actor: Actor, conversation_id: str, model: str) -> str | FallbackReason:
    """Giữ trước tiền cho một lượt, trả id dòng `ai_usage`; hết hạn mức thì trả lý do.

    Khóa chung cho mọi lượt để nhiều người hỏi cùng lúc không cùng lọt qua mức trần.
    """
    with SessionLocal.begin() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:name))"), {"name": _LOCK})
        if reason := _blocked(db, actor, model):
            return reason
        usage_id = new_id()
        db.add(
            AiUsage(
                id=usage_id,
                conversation_id=conversation_id,
                account_id=actor.id,
                model=model,
                cost_usd=_estimate(model),
                status=UsageStatus.reserved,
                created_at=clock.real_now(),
            )
        )
    return usage_id


def settle(usage_id: str, usage: Usage, *, failed: bool = False) -> None:
    """Thay khoản giữ trước bằng số token thật, kể cả lượt lỗi (vẫn bị tính tiền phần đã chạy)."""
    with SessionLocal.begin() as db:
        row = db.get(AiUsage, usage_id)
        if row is None:
            return
        row.input_tokens = usage.input_tokens
        row.output_tokens = usage.output_tokens
        row.cache_read_tokens = usage.cache_read_tokens
        row.cache_write_tokens = usage.cache_write_tokens
        row.cost_usd = cost_of(row.model, usage)
        row.status = UsageStatus.failed if failed else UsageStatus.settled
