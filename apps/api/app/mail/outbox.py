"""Gửi thư đang chờ. Mỗi thư một giao dịch, giữ khóa dòng nên hai worker không gửi trùng."""

import logging
from datetime import timedelta

from sqlalchemy import select

from app.core import clock
from app.core.db import SessionLocal
from app.enums import OutboxStatus
from app.models import Outbox

logger = logging.getLogger("antam.mail")

MAX_ATTEMPTS = 5
FIRST_RETRY = timedelta(seconds=30)


def deliver(mail: Outbox) -> None:
    """MAIL_MODE=outbox: thư nằm sẵn trong bảng, /dev/mailbox đọc trực tiếp nên không gửi đi đâu."""


def send_due(limit: int = 200) -> int:
    """Gửi các thư tới hạn, trả số thư đã gửi."""
    sent = 0
    for _ in range(limit):
        with SessionLocal.begin() as db:
            mail = db.scalars(
                select(Outbox)
                .where(
                    Outbox.status == OutboxStatus.pending,
                    Outbox.next_attempt_at <= clock.real_now(),
                )
                .order_by(Outbox.next_attempt_at, Outbox.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            ).one_or_none()
            if mail is None:
                break
            # Đọc giờ trước khi sửa thư: đọc sau sẽ tách thành hai lần UPDATE, và lần thứ hai
            # khiến PostgreSQL khóa cả dòng tài khoản, dễ khóa chéo với bước nhắc hẹn.
            now = clock.now(db)
            mail.attempts += 1
            try:
                deliver(mail)
            except Exception as error:
                # Chỉ ghi loại lỗi: nội dung lỗi có thể chứa địa chỉ người nhận.
                logger.warning("Gửi thư %s lỗi: %s", mail.id, type(error).__name__)
                if mail.attempts >= MAX_ATTEMPTS:
                    mail.status = OutboxStatus.failed
                else:
                    mail.next_attempt_at = clock.real_now() + FIRST_RETRY * 2 ** (mail.attempts - 1)
            else:
                mail.status = OutboxStatus.sent
                mail.sent_at = now
                sent += 1
    return sent
