"""Đếm tần suất theo cửa sổ cố định, dùng giờ thật.

Bộ đếm commit ở giao dịch riêng nên lỗi nghiệp vụ sau đó không xóa mất nó.
"""

from datetime import UTC, datetime, timedelta
from math import ceil

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.errors import AppError, ErrorCode
from app.models import RateLimit


def _window(window_seconds: int) -> tuple[datetime, int]:
    """Đầu cửa sổ hiện tại và số giây còn lại của nó."""
    now = clock.real_now()
    start = datetime.fromtimestamp(now.timestamp() // window_seconds * window_seconds, UTC)
    remaining = start + timedelta(seconds=window_seconds) - now
    return start, max(1, ceil(remaining.total_seconds()))


def _count(db: Session, key: str, limit: int, window_seconds: int) -> AppError | None:
    start, retry_after = _window(window_seconds)
    count = db.scalar(
        insert(RateLimit)
        .values(key=key, window_start=start, count=1)
        .on_conflict_do_update(
            index_elements=[RateLimit.key, RateLimit.window_start],
            set_={"count": RateLimit.count + 1},
        )
        .returning(RateLimit.count)
    )
    db.execute(delete(RateLimit).where(RateLimit.key == key, RateLimit.window_start < start))
    if count <= limit:
        return None
    return AppError(ErrorCode.RATE_LIMITED, details={"retry_after": retry_after})


def hit(key: str, limit: int, window_seconds: int) -> None:
    """Ghi nhận một lần; lần thứ `limit + 1` trong cửa sổ ném RATE_LIMITED.

    Gọi trước truy vấn đầu tiên của yêu cầu: hàm này mượn thêm một kết nối, nhiều yêu cầu cùng giữ
    một kết nối rồi cùng đòi cái thứ hai sẽ chờ nhau tới khi hết hạn. Không được thì dùng `hit_in`.
    """
    if not settings.rate_limit_enabled:
        return
    with SessionLocal.begin() as db:
        error = _count(db, key, limit, window_seconds)
    if error:
        raise error


def hit_in(db: Session, key: str, limit: int, window_seconds: int) -> None:
    """Như `hit` nhưng đếm trong giao dịch của `db`: giao dịch hỏng thì lần đếm mất theo."""
    if settings.rate_limit_enabled and (error := _count(db, key, limit, window_seconds)):
        raise error


def refund(db: Session, key: str, window_seconds: int) -> None:
    """Trả lại một lần đã `hit`. Đăng nhập đếm trước khi so mật khẩu, đúng thì trả lại.

    So xong mới đếm thì nhiều lần đoán gửi cùng lúc đều lọt qua trước khi bộ đếm kịp tăng.
    """
    if not settings.rate_limit_enabled:
        return
    start, _ = _window(window_seconds)
    db.execute(
        update(RateLimit)
        .where(RateLimit.key == key, RateLimit.window_start == start, RateLimit.count > 0)
        .values(count=RateLimit.count - 1)
    )


def clear(db: Session, key: str, window_seconds: int) -> None:
    """Xóa bộ đếm của cửa sổ hiện tại, ví dụ sau khi đặt lại mật khẩu."""
    start, _ = _window(window_seconds)
    db.execute(delete(RateLimit).where(RateLimit.key == key, RateLimit.window_start == start))


def check(key: str, limit: int, window_seconds: int) -> None:
    """Chỉ xem, không tăng: ném RATE_LIMITED khi đã đủ `limit` lần."""
    if not settings.rate_limit_enabled:
        return
    start, retry_after = _window(window_seconds)
    with SessionLocal() as db:
        count = db.scalar(
            select(RateLimit.count).where(RateLimit.key == key, RateLimit.window_start == start)
        )
    if (count or 0) >= limit:
        raise AppError(ErrorCode.RATE_LIMITED, details={"retry_after": retry_after})
