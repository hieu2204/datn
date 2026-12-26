"""Nhịp của tiến trình nền, để biết nó còn chạy: nó chết thì nhắc hẹn và thư ngừng trong im lặng."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.core.db import SessionLocal
from app.models import AppClock

# Bốn vòng quét. Bước gửi thư tự dừng sớm hơn mức này (mail/outbox.py).
MAX_SILENCE = timedelta(seconds=60)


def beat() -> int:
    """Worker gọi mỗi vòng quét. Trả 0 để dùng được như một bước của `tick`."""
    now = clock.real_now()
    statement = insert(AppClock).values(id=1, offset_seconds=0, worker_seen_at=now)
    with SessionLocal.begin() as db:
        db.execute(
            statement.on_conflict_do_update(
                index_elements=[AppClock.id], set_={"worker_seen_at": now}
            )
        )
    return 0


def is_alive(db: Session) -> bool:
    seen_at = db.scalar(select(AppClock.worker_seen_at).where(AppClock.id == 1))
    return seen_at is not None and clock.real_now() - seen_at <= MAX_SILENCE
