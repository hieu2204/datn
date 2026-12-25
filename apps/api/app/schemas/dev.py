"""Công cụ demo, chỉ có khi APP_ENV=dev (hợp đồng mục 8.7)."""

from app.enums import MailKind, OutboxStatus
from app.schemas.base import Iso, Page, ResponseModel


class MailItem(ResponseModel):
    id: str
    kind: MailKind
    to_email: str
    subject: str
    created_at: Iso
    status: OutboxStatus


class MailPage(Page[MailItem]):
    pass


class MailDetail(MailItem):
    html: str
    text: str


class ClockOut(ResponseModel):
    now: Iso
    real_now: Iso
    offset_seconds: int
