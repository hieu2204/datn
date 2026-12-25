"""Hộp thư đi (gói 2). Không gửi email thật, thư nằm trong bảng outbox."""

from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock, settings_store
from app.core.config import settings
from app.enums import MailKind, OutboxStatus
from app.mail.templates import Brand, render
from app.models import Outbox, new_id


def enqueue(
    db: Session,
    kind: MailKind,
    to_email: str,
    context: dict[str, Any],
    dedupe_key: str,
    *,
    account_id: str | None = None,
    appointment_id: str | None = None,
    is_secret: bool = False,
) -> None:
    """Dựng thư từ mẫu và xếp hàng trong giao dịch hiện tại; trùng `dedupe_key` thì bỏ qua.

    `context` theo từng `kind`: xem cuối mục 10 của hợp đồng. Thư lịch hẹn nhận thêm
    `full_name` (chủ tài khoản) để chào đúng người nhận khi đặt cho người thân.
    """
    email = settings_store.get_group(db, "email")
    brand = Brand(
        name=email["sender_name"],
        reply_to=email["reply_to"],
        web_origin=settings.web_origin,
        change_hours=settings_store.get(db, "booking.change_cancel_min_hours"),
    )
    subject, html, text = render(MailKind(kind), context, brand)
    db.execute(
        insert(Outbox)
        .values(
            id=new_id(),
            kind=kind,
            to_email=to_email,
            subject=subject,
            html=html,
            text=text,
            dedupe_key=dedupe_key,
            status=OutboxStatus.pending,
            attempts=0,
            next_attempt_at=clock.real_now(),
            is_secret=is_secret,
            account_id=account_id,
            appointment_id=appointment_id,
            created_at=clock.now(db),
        )
        .on_conflict_do_nothing(index_elements=[Outbox.dedupe_key])
    )
