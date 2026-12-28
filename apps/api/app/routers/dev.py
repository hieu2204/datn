"""Thư chờ gửi (cho test tự động) và đồng hồ demo (gói 1). main.py chỉ đăng ký khi APP_ENV=dev."""

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.core import clock
from app.core.config import settings
from app.core.db import Db, DbRoute
from app.core.errors import AppError
from app.core.permissions import MaybeActor
from app.models import Outbox
from app.schemas.base import Paging
from app.schemas.dev import ClockOut, MailDetail, MailItem, MailPage
from app.services.catalog import count_rows

router = APIRouter(prefix="/dev", tags=["dev"], route_class=DbRoute)


def _only_outbox() -> None:
    # Gửi thư thật thì thư chứa mã của người thật: không cho đọc.
    if settings.mail_mode != "outbox":
        raise AppError("NOT_FOUND")


@router.get("/mailbox")
def list_mail(
    actor: MaybeActor,
    db: Db,
    paging: Paging,
    email: Annotated[str | None, Query(max_length=254)] = None,
) -> MailPage:
    _only_outbox()
    statement = select(Outbox)
    if email:
        statement = statement.where(Outbox.to_email == email.strip().lower())
    rows = db.scalars(
        statement.order_by(Outbox.created_at.desc(), Outbox.id)
        .offset(paging.offset)
        .limit(paging.page_size)
    )
    return MailPage(
        items=[MailItem.model_validate(row) for row in rows],
        total=count_rows(db, statement),
        page=paging.page,
        page_size=paging.page_size,
    )


@router.get("/mailbox/{mail_id}")
def get_mail(actor: MaybeActor, db: Db, mail_id: str) -> MailDetail:
    _only_outbox()
    letter = db.get(Outbox, mail_id)
    if letter is None:
        raise AppError("NOT_FOUND")
    return MailDetail.model_validate(letter)


@router.get("/clock")
def get_clock(actor: MaybeActor, db: Db) -> ClockOut:
    offset = clock.offset_seconds(db)
    real_now = clock.real_now()
    return ClockOut(
        now=real_now + timedelta(seconds=offset), real_now=real_now, offset_seconds=offset
    )
