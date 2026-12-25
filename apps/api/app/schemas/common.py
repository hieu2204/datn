"""Kiểu dùng chung giữa danh mục, đặt lịch, nhân viên và chat."""

from typing import Any

from pydantic import Field

from app.core.errors import ErrorCode
from app.enums import DayStatus, Gender, LeaveSession, ReviewStatus, Session, SlotStatus
from app.schemas.base import DateStr, Iso, Rating, RequestModel, ResponseModel, Weekday


class ErrorOut(ResponseModel):
    code: ErrorCode
    message: str
    details: dict[str, Any]


class DeptBrief(ResponseModel):
    id: str
    name: str
    location: str


class DoctorBrief(ResponseModel):
    id: str
    display_name: str
    title: str
    photo_url: str | None
    room: str
    fee: int
    department: DeptBrief


class SlotRef(ResponseModel):
    doctor_id: str
    starts_at: Iso
    time: str = Field(examples=["09:00"])


class DoctorCard(DoctorBrief):
    name: str
    gender: Gender
    years_experience: int
    position: str
    focus: list[str]
    accepts_bhyt: bool
    rating: float
    review_count: int
    next_slots: list[SlotRef]
    next_slots_date: DateStr | None


class Criteria(RequestModel):
    """Bốn tiêu chí đánh giá, thang 1 đến 5."""

    chuyen_mon: Rating
    thai_do: Rating
    giai_thich: Rating
    thoi_gian_cho: Rating


class ReviewOut(ResponseModel):
    id: str
    rating: int
    criteria: Criteria
    comment: str
    author_label: str
    visit_date: DateStr
    status: ReviewStatus


class SlotOut(ResponseModel):
    starts_at: Iso
    time: str = Field(examples=["09:00"])
    session: Session
    status: SlotStatus
    held_by_me: bool


class DayOut(ResponseModel):
    date: DateStr
    weekday: int
    status: DayStatus
    note: str | None
    available_count: int
    slots: list[SlotOut]


class Shift(RequestModel):
    weekday: Weekday
    session: Session


class LeaveOut(ResponseModel):
    id: str
    date: DateStr
    session: LeaveSession
    reason: str


class AffectedAppointment(ResponseModel):
    code: str
    starts_at: Iso
    patient_name: str
    phone_masked: str | None
