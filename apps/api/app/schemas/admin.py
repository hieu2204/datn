"""Quản trị vận hành (hợp đồng mục 8.5)."""

from enum import StrEnum
from typing import Annotated, ClassVar, Literal

from pydantic import Field, StringConstraints

from app.enums import (
    AiUse,
    BhytCoverage,
    Gender,
    KbStatus,
    LeaveSession,
    MailKind,
    OutboxStatus,
    PaymentMethod,
)
from app.schemas.base import DateStr, Email, Iso, Page, PatchModel, RequestModel, ResponseModel
from app.schemas.common import AffectedAppointment, DoctorBrief, LeaveOut, ReviewOut, Shift

ShortText = Annotated[str, StringConstraints(min_length=1, max_length=200)]
Percent = Annotated[int, Field(ge=1, le=100)]
Usd = Annotated[float, Field(ge=0, le=10_000)]


class OverviewAppointments(ResponseModel):
    total: int
    ai_chat: int
    no_show: int


class OverviewDay(ResponseModel):
    date: DateStr
    web: int
    ai_chat: int
    counter: int
    closed: bool


class OverviewAi(ResponseModel):
    conversations: int
    tool_calls: int
    tool_errors: int
    avg_latency_ms: float
    unanswered: int
    cost_usd: float
    monthly_budget_usd: float


class RecentTool(ResponseModel):
    at: Iso
    name: str
    ok: bool
    error_code: str | None
    latency_ms: int


class OverviewKb(ResponseModel):
    id: str
    title: str
    chunk_count: int
    status: KbStatus
    ai_use: AiUse


class OverviewOut(ResponseModel):
    from_date: DateStr = Field(alias="from")
    to_date: DateStr = Field(alias="to")
    appointments: OverviewAppointments
    by_day: list[OverviewDay]
    ai: OverviewAi
    recent_tools: list[RecentTool]
    kb: list[OverviewKb]


class RevenueDay(ResponseModel):
    date: DateStr
    cash: int
    qr: int


class VoidedReceipt(ResponseModel):
    """Phiếu đã thu rồi bị hủy, để đối soát két."""

    code: str
    amount: int
    method: PaymentMethod
    paid_at: Iso
    reason: str


class RevenueOut(ResponseModel):
    from_date: DateStr = Field(alias="from")
    to_date: DateStr = Field(alias="to")
    cash: int
    qr: int
    total: int
    receipts: int
    # Lịch đã khám trong khoảng này mà chưa có phiếu đã thu.
    unpaid: int
    by_day: list[RevenueDay]
    # Phiếu hủy sau khi thu, theo ngày thu; không nằm trong các tổng ở trên.
    voided_count: int
    voided_amount: int
    voided: list[VoidedReceipt]


class BookingSettings(ResponseModel):
    hold_minutes: int
    book_ahead_days: int
    max_reschedules: int
    change_cancel_min_hours: int
    no_show_after_minutes: int
    no_show_lock_count: int
    no_show_lock_window_days: int
    no_show_lock_days: int
    max_upcoming: int
    max_patient_profiles: int
    review_window_days: int
    slot_minutes: int


class AiEffort(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class AiSettings(ResponseModel):
    model: str
    effort: AiEffort
    monthly_budget_usd: float
    warn_percent: int
    daily_budget_usd: float
    claude_turns_per_user_day: int
    allow_guest: bool
    allow_booking: bool
    retention_days: int
    has_api_key: bool
    month_cost_usd: float
    model_options: list[str]


class EmailSettings(ResponseModel):
    sender_name: str
    reply_to: str
    sent_7d: int
    failed_7d: int


class SettingsOut(ResponseModel):
    booking: BookingSettings
    ai: AiSettings
    email: EmailSettings
    updated_at: Iso | None


class BookingSettingsUpdate(PatchModel):
    hold_minutes: Annotated[int, Field(ge=1, le=60)] | None = None
    book_ahead_days: Annotated[int, Field(ge=1, le=90)] | None = None
    max_reschedules: Annotated[int, Field(ge=0, le=10)] | None = None
    change_cancel_min_hours: Annotated[int, Field(ge=0, le=72)] | None = None
    no_show_after_minutes: Annotated[int, Field(ge=5, le=240)] | None = None
    no_show_lock_count: Annotated[int, Field(ge=1, le=20)] | None = None
    no_show_lock_window_days: Annotated[int, Field(ge=1, le=365)] | None = None
    no_show_lock_days: Annotated[int, Field(ge=1, le=365)] | None = None
    max_upcoming: Annotated[int, Field(ge=1, le=20)] | None = None
    max_patient_profiles: Annotated[int, Field(ge=1, le=20)] | None = None
    review_window_days: Annotated[int, Field(ge=1, le=365)] | None = None


class AiSettingsUpdate(PatchModel):
    # Dịch vụ kiểm `model` nằm trong model_options.
    model: ShortText | None = None
    effort: AiEffort | None = None
    monthly_budget_usd: Usd | None = None
    warn_percent: Percent | None = None
    daily_budget_usd: Usd | None = None
    claude_turns_per_user_day: Annotated[int, Field(ge=0, le=1000)] | None = None
    allow_guest: bool | None = None
    allow_booking: bool | None = None
    retention_days: Annotated[int, Field(ge=1, le=365)] | None = None


class EmailSettingsUpdate(PatchModel):
    sender_name: ShortText | None = None
    reply_to: Email | None = None


class SettingsUpdate(PatchModel):
    booking: BookingSettingsUpdate | None = None
    ai: AiSettingsUpdate | None = None
    email: EmailSettingsUpdate | None = None


class AdminReview(ReviewOut):
    doctor: DoctorBrief
    created_at: Iso


class AdminReviewPage(Page[AdminReview]):
    pass


class ModerateReviewIn(RequestModel):
    status: Literal["approved", "hidden"]


class AdminDoctor(DoctorBrief):
    name: str
    position: str
    focus: list[str]
    bio: str
    active: bool
    accepts_bhyt: bool
    shifts: list[Shift]
    upcoming_leaves: list[LeaveOut]


class AdminDoctorPage(Page[AdminDoctor]):
    pass


DoctorTitle = Literal["GS.TS.BS", "PGS.TS.BS", "TS.BS", "ThS.BS", "BS.CKII", "BS.CKI", "BS"]
Fee = Annotated[int, Field(ge=0, le=100_000_000)]
Tags = Annotated[list[ShortText], Field(max_length=20)]


class DoctorUpdate(PatchModel):
    name: ShortText | None = None
    title: DoctorTitle | None = None
    department_id: str | None = None
    position: ShortText | None = None
    focus: Tags | None = None
    room: ShortText | None = None
    fee: Fee | None = None
    accepts_bhyt: bool | None = None
    active: bool | None = None
    bio: Annotated[str, StringConstraints(max_length=5000)] | None = None
    # Vẫn ngừng nhận khám dù còn lịch hẹn sắp tới.
    force: bool = False


class DepartmentCreate(RequestModel):
    name: ShortText
    short_name: ShortText
    group: ShortText
    location: ShortText
    description: Annotated[str, StringConstraints(min_length=1, max_length=1000)]
    # Trợ lý AI dựa vào các triệu chứng này để gợi ý khoa.
    symptoms: Tags


class DepartmentUpdate(PatchModel):
    name: ShortText | None = None
    short_name: ShortText | None = None
    group: ShortText | None = None
    location: ShortText | None = None
    description: Annotated[str, StringConstraints(min_length=1, max_length=1000)] | None = None
    symptoms: Tags | None = None


class DoctorCreate(RequestModel):
    name: ShortText
    title: DoctorTitle
    gender: Gender
    department_id: str
    years_experience: Annotated[int, Field(ge=0, le=70)]
    position: ShortText
    focus: Tags
    fee: Fee
    accepts_bhyt: bool
    room: ShortText
    bio: Annotated[str, StringConstraints(max_length=5000)]


class PhotoUpload(RequestModel):
    # base64 của ảnh đã thu nhỏ ở trình duyệt; vừa trong giới hạn thân yêu cầu 1 MB.
    image: Annotated[str, StringConstraints(min_length=1, max_length=900_000)]


class ShiftsUpdate(RequestModel):
    shifts: Annotated[list[Shift], Field(max_length=14)]
    force: bool = False


class LeavePreviewIn(RequestModel):
    date: DateStr
    session: LeaveSession


class LeavePreviewOut(ResponseModel):
    affected: list[AffectedAppointment]


class LeaveCreate(LeavePreviewIn):
    reason: ShortText
    force: bool = False


ServiceNote = Annotated[str, StringConstraints(max_length=300)]
Price = Annotated[int, Field(ge=0, le=100_000_000)]


class AdminService(ResponseModel):
    code: str
    group_name: str
    name: str
    price: int
    price_from: bool
    note: str | None
    bhyt: BhytCoverage


class AdminServiceList(ResponseModel):
    items: list[AdminService]


class ServiceCreate(RequestModel):
    code: Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9-]{1,29}$")]
    group_name: ShortText
    name: ShortText
    price: Price
    price_from: bool = False
    note: ServiceNote | None = None
    bhyt: BhytCoverage


class ServiceUpdate(PatchModel):
    nullable: ClassVar[frozenset[str]] = frozenset({"note"})

    name: ShortText | None = None
    price: Price | None = None
    price_from: bool | None = None
    note: ServiceNote | None = None
    bhyt: BhytCoverage | None = None


class HolidayIn(RequestModel):
    date: DateStr
    name: ShortText


class HolidayOut(ResponseModel):
    date: DateStr
    name: str


class HolidayList(ResponseModel):
    items: list[HolidayOut]


class HolidayCreated(HolidayOut):
    affected_count: int


class OutboxItem(ResponseModel):
    """Không có nội dung thư: thư OTP chứa mã bí mật."""

    id: str
    kind: MailKind
    to_email: str
    subject: str
    status: OutboxStatus
    attempts: int
    created_at: Iso
    sent_at: Iso | None
    is_secret: bool


class OutboxPage(Page[OutboxItem]):
    pass
