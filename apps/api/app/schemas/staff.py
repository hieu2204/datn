"""Lễ tân và bác sĩ (hợp đồng mục 8.4)."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from app.enums import (
    ActionReason,
    AppointmentStatus,
    Channel,
    DayStatus,
    Gender,
    PaymentStatus,
)
from app.schemas.base import (
    BhytNumber,
    DateStr,
    FullName,
    Iso,
    Page,
    Phone,
    Reason,
    RequestModel,
    ResponseModel,
)
from app.schemas.common import DayOut, DoctorBrief
from app.schemas.payment import PaymentOut, ServiceLine

DoctorNote = Annotated[str, StringConstraints(max_length=2000)]


class StaffPatientBrief(ResponseModel):
    id: str
    full_name: str
    gender: Gender
    age: int
    phone_masked: str | None
    bhyt_masked: str | None


class StaffAppointment(ResponseModel):
    code: str
    status: AppointmentStatus
    channel: Channel
    starts_at: Iso
    ends_at: Iso
    doctor: DoctorBrief
    patient: StaffPatientBrief
    reason: str | None
    doctor_note: str | None
    needs_action_reason: ActionReason | None
    use_bhyt: bool
    checked_in_at: Iso | None
    started_at: Iso | None
    completed_at: Iso | None
    services: list[ServiceLine]
    payment_status: PaymentStatus | None
    can_edit_services: bool
    allowed_actions: list[Literal["check_in", "cancel", "reschedule", "start", "note", "complete"]]


class BillingItem(ResponseModel):
    appointment: StaffAppointment
    amount: int
    payment: PaymentOut | None


class BillingList(ResponseModel):
    items: list[BillingItem]
    date: DateStr
    qr_enabled: bool


class ChannelStats(ResponseModel):
    web: int
    ai_chat: int
    counter: int


class DayStats(ResponseModel):
    total: int
    by_channel: ChannelStats
    confirmed: int
    checked_in: int
    in_progress: int
    completed: int
    no_show: int
    cancelled: int


class StaffAppointmentPage(Page[StaffAppointment]):
    stats: DayStats
    date: DateStr
    server_now: Iso


class StaffAppointmentList(ResponseModel):
    items: list[StaffAppointment]


class StaffSearchIn(RequestModel):
    q: Annotated[str, StringConstraints(min_length=1, max_length=100)]


class NewPatientIn(RequestModel):
    full_name: FullName
    dob: DateStr
    gender: Gender
    phone: Phone
    bhyt_number: BhytNumber | None = None


class CounterBookingIn(RequestModel):
    doctor_id: str
    starts_at: Iso
    patient_id: str | None = None
    new_patient: NewPatientIn | None = None
    reason: Reason | None = None
    use_bhyt: bool

    @model_validator(mode="after")
    def _exactly_one_patient(self) -> "CounterBookingIn":
        if (self.patient_id is None) == (self.new_patient is None):
            raise ValueError("Chọn người bệnh có sẵn hoặc nhập người bệnh mới")
        return self


class CheckInIn(RequestModel):
    qr_token: Annotated[str, StringConstraints(min_length=1, max_length=200)] | None = None
    code: Annotated[str, StringConstraints(min_length=1, max_length=50)] | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> "CheckInIn":
        if (self.qr_token is None) == (self.code is None):
            raise ValueError("Nhập mã lịch hẹn hoặc mã QR")
        return self


class CancelVisitIn(RequestModel):
    # Người bệnh đọc được lý do này trên lịch hẹn.
    reason: Annotated[str, StringConstraints(min_length=3, max_length=500)]


class RescheduleVisitIn(RequestModel):
    starts_at: Iso
    # Chỉ lưu trong sự kiện của lịch hẹn, không gửi cho người bệnh.
    reason: Annotated[str, StringConstraints(min_length=3, max_length=500)]


class NoteIn(RequestModel):
    doctor_note: DoctorNote


class QueueItem(ResponseModel):
    doctor: DoctorBrief
    current: StaffAppointment | None
    waiting: list[StaffAppointment]
    remaining_confirmed: int


class QueueOut(ResponseModel):
    items: list[QueueItem]
    server_now: Iso


class StaffPatient(StaffPatientBrief):
    dob: DateStr
    has_account: bool
    upcoming_count: int


class PatientPhone(ResponseModel):
    phone: str | None


class StaffPatientList(ResponseModel):
    items: list[StaffPatient]


class StaffPatientDetail(StaffPatient):
    appointments: list[StaffAppointment]
    # Chỉ hồ sơ do quầy nối mới gỡ được; hồ sơ người bệnh tự tạo thì không.
    can_unlink: bool


class DoctorScheduleItem(ResponseModel):
    doctor: DoctorBrief
    day: DayOut
    booked_count: int


class DoctorsSchedule(ResponseModel):
    date: DateStr
    items: list[DoctorScheduleItem]


class WeekDay(ResponseModel):
    date: DateStr
    weekday: int
    status: DayStatus
    note: str | None
    appointments: list[StaffAppointment]


class MyWeek(ResponseModel):
    from_date: DateStr = Field(alias="from")
    to_date: DateStr = Field(alias="to")
    days: list[WeekDay]
    server_now: Iso
