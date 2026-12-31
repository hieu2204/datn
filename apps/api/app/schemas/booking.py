"""Giữ chỗ, lịch hẹn của bệnh nhân, đánh giá, thông báo (hợp đồng mục 8.3)."""

from enum import StrEnum
from typing import Literal

from app.enums import ActionReason, AppointmentStatus, Channel
from app.schemas.account import PatientOut
from app.schemas.base import Iso, Page, Rating, Reason, RequestModel, ResponseModel
from app.schemas.common import Criteria, DoctorBrief, ReviewOut


class HoldIn(RequestModel):
    doctor_id: str
    starts_at: Iso
    replace: bool = False
    for_appointment_code: str | None = None


class HoldOut(ResponseModel):
    hold_id: str
    doctor: DoctorBrief
    starts_at: Iso
    ends_at: Iso
    expires_at: Iso
    server_now: Iso
    fee: int
    for_appointment_code: str | None


class CurrentHold(ResponseModel):
    hold: HoldOut | None
    server_now: Iso


class AppointmentCreate(RequestModel):
    hold_id: str
    patient_id: str
    reason: Reason | None = None
    use_bhyt: bool
    remind_email: bool
    policy_accepted: Literal[True]
    conversation_id: str | None = None


class TimelineKey(StrEnum):
    created = "created"
    email_sent = "email_sent"
    remind_24h = "remind_24h"
    remind_2h = "remind_2h"
    check_in = "check_in"
    completed = "completed"
    cancelled = "cancelled"
    no_show = "no_show"


class TimelineItem(ResponseModel):
    key: TimelineKey
    state: Literal["done", "current", "upcoming", "skipped"]
    at: Iso | None


class AppointmentOut(ResponseModel):
    code: str
    status: AppointmentStatus
    channel: Channel
    starts_at: Iso
    ends_at: Iso
    doctor: DoctorBrief
    patient: PatientOut
    reason: str | None
    use_bhyt: bool
    fee: int
    reschedule_count: int
    max_reschedules: int
    remind_email: bool
    notify_earlier: bool
    created_at: Iso
    checked_in_at: Iso | None
    completed_at: Iso | None
    cancelled_at: Iso | None
    cancel_reason: str | None
    qr_token: str | None
    can_cancel: bool
    can_reschedule: bool
    blocked_reason: str | None
    # Khác null: bệnh viện đổi lịch làm việc sau khi đã nhận đặt.
    needs_action_reason: ActionReason | None
    can_review: bool
    review: ReviewOut | None
    timeline: list[TimelineItem]


class AppointmentDetail(AppointmentOut):
    server_now: Iso


class VisitQueue(ResponseModel):
    status: AppointmentStatus
    # Người đang khám cộng người đã đến có giờ hẹn sớm hơn; null khi chưa check-in.
    ahead: int | None
    room: str
    server_now: Iso


class AppointmentTab(StrEnum):
    upcoming = "upcoming"
    completed = "completed"
    cancelled = "cancelled"


class AppointmentCounts(ResponseModel):
    upcoming: int
    completed: int
    cancelled: int


class AppointmentPage(Page[AppointmentOut]):
    counts: AppointmentCounts
    server_now: Iso


class CancelIn(RequestModel):
    reason: Reason | None = None


class RescheduleIn(RequestModel):
    hold_id: str


class ReviewIn(RequestModel):
    rating: Rating
    criteria: Criteria
    comment: Reason


class NotificationOut(ResponseModel):
    id: str
    kind: str
    title: str
    body: str
    link: str | None
    read: bool
    created_at: Iso


class NotificationPage(Page[NotificationOut]):
    unread: int


class ReadNotificationsIn(RequestModel):
    ids: list[str] | None = None


class UnreadCount(ResponseModel):
    unread: int
