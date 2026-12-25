"""Đồng hồ nghiệp vụ: giờ thật cộng độ lệch lưu ở app_clock.

Luôn gọi dạng `clock.now(db)` (không `from ... import now`) để test đứng giờ được.
Bảng chọn `now(db)` hay `real_now()` nằm ở hợp đồng mục 2.
"""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import AppClock

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def real_now() -> datetime:
    return datetime.now(UTC)


def offset_seconds(db: Session) -> int:
    return db.scalar(select(AppClock.offset_seconds).where(AppClock.id == 1)) or 0


def now(db: Session) -> datetime:
    return real_now() + timedelta(seconds=offset_seconds(db))


def set_offset(db: Session, seconds: int) -> None:
    """Chỉ dành cho `seed demo-reset` và test."""
    statement = insert(AppClock).values(id=1, offset_seconds=seconds)
    db.execute(
        statement.on_conflict_do_update(
            index_elements=[AppClock.id], set_={"offset_seconds": seconds}
        )
    )


def to_vn(value: datetime) -> datetime:
    return value.astimezone(VN_TZ)


def today(db: Session) -> date:
    """Ngày hôm nay theo giờ Việt Nam."""
    return to_vn(now(db)).date()


def vn_iso(value: datetime) -> str:
    """2026-12-23T09:00:00+07:00, dạng thời gian duy nhất API trả ra."""
    return to_vn(value).isoformat(timespec="seconds")
