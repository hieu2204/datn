"""Cài đặt nghiệp vụ trong bảng settings, thiếu dòng nào thì dùng mặc định."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings as env
from app.models import Setting

# Lưới giờ khám cố định, CSDL cũng ràng buộc 15 phút.
SLOT_MINUTES = 15

DEFAULTS: dict[str, Any] = {
    "booking.hold_minutes": 10,
    "booking.book_ahead_days": 30,
    "booking.max_reschedules": 2,
    "booking.change_cancel_min_hours": 4,
    "booking.no_show_after_minutes": 30,
    "booking.no_show_lock_count": 3,
    "booking.no_show_lock_window_days": 90,
    "booking.no_show_lock_days": 30,
    "booking.max_upcoming": 3,
    "booking.max_patient_profiles": 5,
    "booking.review_window_days": 30,
    "booking.slot_minutes": SLOT_MINUTES,
    "ai.model": env.ai_model,
    "ai.effort": "low",
    "ai.monthly_budget_usd": 20,
    "ai.warn_percent": 80,
    "ai.daily_budget_usd": 2,
    "ai.claude_turns_per_user_day": 20,
    "ai.allow_guest": True,
    "ai.allow_booking": True,
    "ai.retention_days": 90,
    "email.sender_name": "Bệnh viện An Tâm",
    "email.reply_to": "hotro@antam.example",
}

READ_ONLY = {"booking.slot_minutes"}


def get(db: Session, key: str) -> Any:
    default = DEFAULTS[key]
    if key in READ_ONLY:
        return default
    row = db.execute(select(Setting.value).where(Setting.key == key)).one_or_none()
    return default if row is None else row.value


def get_group(db: Session, group: str) -> dict[str, Any]:
    """`get_group(db, "booking")` → {"hold_minutes": 10, ...} bằng một câu truy vấn."""
    prefix = f"{group}."
    values = {key: value for key, value in DEFAULTS.items() if key.startswith(prefix)}
    rows = db.execute(select(Setting.key, Setting.value).where(Setting.key.in_(values)))
    values.update({key: value for key, value in rows if key not in READ_ONLY})
    return {key.removeprefix(prefix): value for key, value in values.items()}


def set_value(db: Session, key: str, value: Any, updated_by: str | None = None) -> None:
    if key not in DEFAULTS or key in READ_ONLY:
        raise KeyError(key)
    changes = {"value": value, "updated_by": updated_by, "updated_at": clock.now(db)}
    db.execute(
        insert(Setting)
        .values(key=key, **changes)
        .on_conflict_do_update(index_elements=[Setting.key], set_=changes)
    )
