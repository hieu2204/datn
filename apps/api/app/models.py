"""Bảng CSDL (hợp đồng mục 4). Đổi bảng nào thì thêm migration Alembic mới.

Cột thời gian không có mặc định: mỗi nơi ghi phải tự chọn `clock.now(db)` hay
`clock.real_now()` theo bảng ở hợp đồng mục 2.
"""

import datetime as dt
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any
from uuid import uuid4

from sqlalchemy import (
    ARRAY,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import UserDefinedType

from app.enums import (
    AccountStatus,
    ActionReason,
    AiUse,
    AppointmentStatus,
    BhytCoverage,
    Channel,
    ChatEngine,
    ConsentPurpose,
    EventType,
    Gender,
    KbKind,
    KbStatus,
    LeaveSession,
    LinkRequestStatus,
    MailKind,
    MessageRole,
    OtpPurpose,
    OutboxStatus,
    PaymentMethod,
    PaymentStatus,
    Relation,
    ReviewStatus,
    Role,
    Session,
    TriageLevel,
    UsageStatus,
)


def new_id() -> str:
    return uuid4().hex


def enum_type(enum: type[StrEnum], name: str | None = None) -> Enum:
    """Lưu chuỗi kèm CHECK, không dùng kiểu ENUM của PostgreSQL để dễ thêm giá trị.

    Bảng có hai cột cùng enum phải đặt `name` riêng cho từng cột.
    """
    return Enum(
        enum,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [member.value for member in members],
        name=name or enum.__name__.lower(),
    )


class Vector(UserDefinedType[list[float]]):
    """Kiểu `vector` của pgvector; chỉ ghi và so khoảng cách nên không cần thêm thư viện."""

    cache_ok = True

    def __init__(self, size: int) -> None:
        self.size = size

    def get_col_spec(self, **_: Any) -> str:
        return f"vector({self.size})"

    def bind_processor(self, dialect: Any) -> Any:
        return lambda value: None if value is None else str([float(item) for item in value])

    def result_processor(self, dialect: Any, coltype: Any) -> Any:
        return lambda value: None if value is None else [float(v) for v in value[1:-1].split(",")]


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {
        str: Text,
        dt.datetime: DateTime(timezone=True),
        dt.date: Date,
        dict[str, Any]: JSONB,
        list[Any]: JSONB,
        list[str]: ARRAY(Text),
    } | {
        enum: enum_type(enum)
        for enum in (
            AccountStatus,
            ActionReason,
            AiUse,
            AppointmentStatus,
            BhytCoverage,
            Channel,
            ChatEngine,
            ConsentPurpose,
            EventType,
            Gender,
            KbKind,
            KbStatus,
            LeaveSession,
            LinkRequestStatus,
            MailKind,
            MessageRole,
            OtpPurpose,
            OutboxStatus,
            PaymentMethod,
            PaymentStatus,
            Relation,
            ReviewStatus,
            Role,
            Session,
            TriageLevel,
            UsageStatus,
        )
    }


StrPk = Annotated[str, mapped_column(primary_key=True, default=new_id)]


def fk(target: str, ondelete: str | None = None, **kwargs: Any) -> Any:
    return mapped_column(ForeignKey(target, ondelete=ondelete), **kwargs)


# --- Tài khoản ---------------------------------------------------------------


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)

    id: Mapped[StrPk]
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    # Trường `sub` của Google: cố định cả khi người dùng đổi địa chỉ Gmail.
    google_sub: Mapped[str | None] = mapped_column(unique=True)
    full_name: Mapped[str]
    phone: Mapped[str | None]
    role: Mapped[Role]
    doctor_id: Mapped[str | None] = fk("doctors.id", unique=True)
    status: Mapped[AccountStatus]
    email_verified_at: Mapped[dt.datetime | None]
    booking_locked_until: Mapped[dt.datetime | None]
    consent_at: Mapped[dt.datetime | None]
    consent_version: Mapped[str | None]
    ai_consent_at: Mapped[dt.datetime | None]
    is_demo: Mapped[bool] = mapped_column(default=False)
    # Mật khẩu do quản trị viên cấp: phải đổi trước khi dùng chức năng khác.
    must_change_password: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    last_login_at: Mapped[dt.datetime | None]
    # Mật khẩu tạm quá hạn này thì không đăng nhập được nữa, phải cấp lại.
    temporary_password_expires_at: Mapped[dt.datetime | None]
    created_at: Mapped[dt.datetime]


class Consent(Base):
    """Lịch sử đồng ý và rút đồng ý, mỗi lần một dòng, không sửa dòng cũ."""

    __tablename__ = "consents"
    __table_args__ = (Index(None, "account_id", "purpose", "created_at"),)

    id: Mapped[StrPk]
    account_id: Mapped[str] = fk("accounts.id", "CASCADE")
    purpose: Mapped[ConsentPurpose]
    granted: Mapped[bool]
    version: Mapped[str]
    created_at: Mapped[dt.datetime]


class AuthSession(Base):
    """Phiên đăng nhập (bảng sessions)."""

    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(primary_key=True)
    account_id: Mapped[str] = fk("accounts.id", "CASCADE", index=True)
    remember: Mapped[bool]
    created_at: Mapped[dt.datetime]
    last_seen_at: Mapped[dt.datetime]
    expires_at: Mapped[dt.datetime]


class Otp(Base):
    __tablename__ = "otps"
    __table_args__ = (Index(None, "email", "purpose", "created_at"),)

    id: Mapped[StrPk]
    email: Mapped[str]
    purpose: Mapped[OtpPurpose]
    code_hash: Mapped[str]
    attempts: Mapped[int] = mapped_column(default=0)
    expires_at: Mapped[dt.datetime]
    used_at: Mapped[dt.datetime | None]
    locked_until: Mapped[dt.datetime | None]
    created_at: Mapped[dt.datetime]


class RateLimit(Base):
    __tablename__ = "rate_limits"

    key: Mapped[str] = mapped_column(primary_key=True)
    window_start: Mapped[dt.datetime] = mapped_column(primary_key=True)
    count: Mapped[int]


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[StrPk]
    account_id: Mapped[str | None] = fk("accounts.id", index=True)
    full_name: Mapped[str]
    relation: Mapped[Relation]
    dob: Mapped[dt.date]
    gender: Mapped[Gender]
    phone: Mapped[str | None]
    bhyt_masked: Mapped[str | None]
    created_by: Mapped[str | None] = fk("accounts.id", "SET NULL")
    deleted_at: Mapped[dt.datetime | None]
    created_at: Mapped[dt.datetime]


class LinkRequest(Base):
    """Lễ tân xin nối hồ sơ lập tại quầy vào tài khoản; chỉ khi duyệt mới gắn lịch."""

    __tablename__ = "link_requests"
    __table_args__ = (
        Index(
            "uq_link_requests_one_pending",
            "patient_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index(None, "status", "requested_at"),
    )

    id: Mapped[StrPk]
    patient_id: Mapped[str] = fk("patients.id", "CASCADE")
    account_id: Mapped[str] = fk("accounts.id", "CASCADE")
    status: Mapped[LinkRequestStatus]
    requested_by: Mapped[str | None] = fk("accounts.id", "SET NULL")
    requested_at: Mapped[dt.datetime]
    decided_by: Mapped[str | None] = fk("accounts.id", "SET NULL")
    decided_at: Mapped[dt.datetime | None]
    reject_reason: Mapped[str | None]


# --- Danh mục ----------------------------------------------------------------


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[StrPk]
    name: Mapped[str]
    short_name: Mapped[str]
    group_name: Mapped[str]
    location: Mapped[str]
    description: Mapped[str]
    symptoms: Mapped[list[str]]
    sort_order: Mapped[int]
    search_text: Mapped[str]


class Doctor(Base):
    __tablename__ = "doctors"
    __table_args__ = (
        CheckConstraint("fee >= 0", name="fee_not_negative"),
        CheckConstraint("rating BETWEEN 0 AND 5", name="rating_range"),
    )

    id: Mapped[StrPk]
    name: Mapped[str]
    title: Mapped[str]
    display_name: Mapped[str]
    gender: Mapped[Gender]
    department_id: Mapped[str] = fk("departments.id", index=True)
    years_experience: Mapped[int]
    position: Mapped[str]
    focus: Mapped[list[str]]
    fee: Mapped[int]
    accepts_bhyt: Mapped[bool]
    photo_url: Mapped[str | None]
    bio: Mapped[str]
    career: Mapped[list[Any]]
    education: Mapped[list[Any]]
    room: Mapped[str]
    rating: Mapped[Decimal] = mapped_column(Numeric(2, 1), default=0)
    rating_sum: Mapped[Decimal] = mapped_column(Numeric, default=0)
    review_count: Mapped[int] = mapped_column(default=0)
    rating_distribution: Mapped[dict[str, Any]]
    active: Mapped[bool] = mapped_column(default=True)
    search_text: Mapped[str]

    department: Mapped[Department] = relationship()


class DoctorShift(Base):
    __tablename__ = "doctor_shifts"
    __table_args__ = (
        UniqueConstraint("doctor_id", "weekday", "session"),
        CheckConstraint("weekday BETWEEN 1 AND 7", name="weekday_range"),
    )

    id: Mapped[StrPk]
    doctor_id: Mapped[str] = fk("doctors.id", "CASCADE")
    weekday: Mapped[int] = mapped_column(SmallInteger)
    session: Mapped[Session]


class DoctorLeave(Base):
    __tablename__ = "doctor_leaves"
    __table_args__ = (UniqueConstraint("doctor_id", "date", "session"),)

    id: Mapped[StrPk]
    doctor_id: Mapped[str] = fk("doctors.id", "CASCADE")
    date: Mapped[dt.date]
    session: Mapped[LeaveSession]
    reason: Mapped[str]
    created_by: Mapped[str | None] = fk("accounts.id", "SET NULL")
    created_at: Mapped[dt.datetime]


class Holiday(Base):
    __tablename__ = "holidays"

    date: Mapped[dt.date] = mapped_column(primary_key=True)
    name: Mapped[str]


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (CheckConstraint("price >= 0", name="price_not_negative"),)

    code: Mapped[str] = mapped_column(primary_key=True)
    group_name: Mapped[str]
    name: Mapped[str]
    price: Mapped[int]
    price_from: Mapped[bool] = mapped_column(default=False)
    note: Mapped[str | None]
    bhyt: Mapped[BhytCoverage]
    sort_order: Mapped[int]


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB(none_as_null=False))
    updated_by: Mapped[str | None] = fk("accounts.id", "SET NULL")
    updated_at: Mapped[dt.datetime]


class AppClock(Base):
    __tablename__ = "app_clock"
    __table_args__ = (CheckConstraint("id = 1", name="single_row"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    offset_seconds: Mapped[int] = mapped_column(BigInteger)
    # Giờ thật của vòng quét gần nhất, để biết tiến trình nền còn sống.
    worker_seen_at: Mapped[dt.datetime | None]


# --- Đặt lịch ----------------------------------------------------------------


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        Index(
            "uq_appointments_doctor_slot",
            "doctor_id",
            "starts_at",
            unique=True,
            postgresql_where=text("status <> 'cancelled'"),
        ),
        Index(
            "uq_appointments_patient_slot",
            "patient_id",
            "starts_at",
            unique=True,
            postgresql_where=text("status <> 'cancelled'"),
        ),
        Index(
            "uq_appointments_doctor_in_progress",
            "doctor_id",
            unique=True,
            postgresql_where=text("status = 'in_progress'"),
        ),
        Index(None, "account_id", "starts_at"),
        Index(None, "status", "starts_at"),
        Index(None, "starts_at"),
        Index(None, "patient_id", "starts_at"),
        Index(
            "ix_appointments_needs_action",
            "starts_at",
            postgresql_where=text("needs_action_reason IS NOT NULL"),
        ),
        CheckConstraint("fee >= 0", name="fee_not_negative"),
        CheckConstraint("ends_at > starts_at", name="ends_after_start"),
    )

    id: Mapped[StrPk]
    code: Mapped[str] = mapped_column(unique=True)
    hold_id: Mapped[str | None] = mapped_column(unique=True)
    patient_id: Mapped[str] = fk("patients.id")
    account_id: Mapped[str | None] = fk("accounts.id")
    doctor_id: Mapped[str] = fk("doctors.id")
    department_id: Mapped[str] = fk("departments.id")
    starts_at: Mapped[dt.datetime]
    ends_at: Mapped[dt.datetime]
    status: Mapped[AppointmentStatus]
    channel: Mapped[Channel]
    reason: Mapped[str | None]
    use_bhyt: Mapped[bool]
    fee: Mapped[int]
    reschedule_count: Mapped[int] = mapped_column(default=0)
    remind_email: Mapped[bool]
    # Người bệnh muốn được báo khi bác sĩ còn giờ trống sớm hơn.
    notify_earlier: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    qr_token: Mapped[str] = mapped_column(unique=True)
    conversation_id: Mapped[str | None] = fk("conversations.id", "SET NULL", index=True)
    doctor_note: Mapped[str | None]
    cancel_reason: Mapped[str | None]
    created_by: Mapped[str | None] = fk("accounts.id", "SET NULL")
    created_at: Mapped[dt.datetime]
    updated_at: Mapped[dt.datetime]
    scheduled_at: Mapped[dt.datetime]
    checked_in_at: Mapped[dt.datetime | None]
    started_at: Mapped[dt.datetime | None]
    completed_at: Mapped[dt.datetime | None]
    cancelled_at: Mapped[dt.datetime | None]
    # Khác null: bác sĩ nghỉ, ngày lễ, bỏ ca hoặc ngừng nhận khám sau khi lịch đã đặt. Lịch này
    # không bị tính vắng mặt, và người bệnh đổi hay hủy không vướng hạn giờ, số lần đổi.
    needs_action_reason: Mapped[ActionReason | None]
    needs_action_at: Mapped[dt.datetime | None]
    # Lần vắng được lễ tân gỡ (đánh nhầm, có lý do): vẫn là no_show nhưng không tính vào khóa.
    no_show_excused_at: Mapped[dt.datetime | None]

    doctor: Mapped[Doctor] = relationship()
    patient: Mapped[Patient] = relationship()


class SlotClaim(Base):
    """Ai đang chiếm một ô giờ. expires_at null = đã đặt, khác null = đang giữ."""

    __tablename__ = "slot_claims"
    __table_args__ = (
        CheckConstraint(
            "mod(extract(epoch from starts_at)::bigint, 900) = 0", name="slot_grid_15_minutes"
        ),
        Index(
            "uq_slot_claims_one_hold_per_account",
            "account_id",
            unique=True,
            postgresql_where=text("expires_at IS NOT NULL"),
        ),
    )

    doctor_id: Mapped[str] = fk("doctors.id", primary_key=True)
    starts_at: Mapped[dt.datetime] = mapped_column(primary_key=True)
    hold_id: Mapped[str] = mapped_column(unique=True)
    account_id: Mapped[str | None] = fk("accounts.id")
    appointment_id: Mapped[str | None] = fk("appointments.id", "CASCADE", index=True)
    for_appointment_id: Mapped[str | None] = fk("appointments.id", "CASCADE", index=True)
    expires_at: Mapped[dt.datetime | None]
    created_at: Mapped[dt.datetime]


class AppointmentEvent(Base):
    __tablename__ = "appointment_events"

    id: Mapped[StrPk]
    appointment_id: Mapped[str] = fk("appointments.id", "CASCADE", index=True)
    type: Mapped[EventType]
    from_status: Mapped[AppointmentStatus | None] = mapped_column(
        enum_type(AppointmentStatus, "from_status")
    )
    to_status: Mapped[AppointmentStatus] = mapped_column(enum_type(AppointmentStatus, "to_status"))
    actor_id: Mapped[str | None] = fk("accounts.id", "SET NULL")
    actor_role: Mapped[Role | None]
    hold_id: Mapped[str | None] = mapped_column(unique=True)
    data: Mapped[dict[str, Any]] = mapped_column(default=dict)
    at: Mapped[dt.datetime]


class AppointmentService(Base):
    """Dịch vụ bác sĩ ghi đã làm. Tên và giá chụp lúc ghi."""

    __tablename__ = "appointment_services"
    __table_args__ = (
        UniqueConstraint("appointment_id", "service_code"),
        CheckConstraint("price >= 0", name="price_not_negative"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    id: Mapped[StrPk]
    appointment_id: Mapped[str] = fk("appointments.id", "CASCADE", index=True)
    service_code: Mapped[str]
    name: Mapped[str]
    price: Mapped[int]
    quantity: Mapped[int]
    created_by: Mapped[str | None] = fk("accounts.id", "SET NULL")
    created_at: Mapped[dt.datetime]


class VisitResult(Base):
    """Kết quả khám và đơn thuốc người bệnh xem được. Khác `doctor_note` (nội bộ)."""

    __tablename__ = "visit_results"

    appointment_id: Mapped[str] = mapped_column(
        ForeignKey("appointments.id", ondelete="CASCADE"), primary_key=True
    )
    diagnosis: Mapped[str]
    advice: Mapped[str]
    prescription: Mapped[list[Any]]
    updated_by: Mapped[str | None] = fk("accounts.id", "SET NULL")
    updated_at: Mapped[dt.datetime]


class Payment(Base):
    """Phiếu thu. `amount` là số ghi trên phiếu, `charge_amount` là số QR thật sự thu."""

    __tablename__ = "payments"
    __table_args__ = (
        Index(
            "uq_payments_one_active",
            "appointment_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'paid')"),
        ),
        CheckConstraint("amount >= 0", name="amount_not_negative"),
    )

    id: Mapped[StrPk]
    appointment_id: Mapped[str] = fk("appointments.id", "CASCADE", index=True)
    items: Mapped[list[Any]] = mapped_column(JSONB)
    amount: Mapped[int]
    charge_amount: Mapped[int]
    method: Mapped[PaymentMethod]
    status: Mapped[PaymentStatus]
    note: Mapped[str | None]
    order_code: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    payment_link_id: Mapped[str | None]
    qr_code: Mapped[str | None]
    bin: Mapped[str | None]
    account_number: Mapped[str | None]
    account_name: Mapped[str | None]
    description: Mapped[str | None]
    # Giờ thật (không phải đồng hồ nghiệp vụ): payOS tính hạn theo giờ thật.
    expires_at: Mapped[dt.datetime | None]
    checked_at: Mapped[dt.datetime | None]
    paid_at: Mapped[dt.datetime | None]
    created_by: Mapped[str | None] = fk("accounts.id", "SET NULL")
    created_at: Mapped[dt.datetime]


class BookingCounter(Base):
    __tablename__ = "booking_counters"

    date: Mapped[dt.date] = mapped_column(primary_key=True)
    last_no: Mapped[int]


class Outbox(Base):
    __tablename__ = "outbox"
    __table_args__ = (Index(None, "status", "next_attempt_at"), Index(None, "created_at"))

    id: Mapped[StrPk]
    kind: Mapped[MailKind]
    to_email: Mapped[str]
    subject: Mapped[str]
    html: Mapped[str]
    text: Mapped[str]
    dedupe_key: Mapped[str] = mapped_column(unique=True)
    status: Mapped[OutboxStatus]
    attempts: Mapped[int] = mapped_column(default=0)
    next_attempt_at: Mapped[dt.datetime]
    sent_at: Mapped[dt.datetime | None]
    is_secret: Mapped[bool] = mapped_column(default=False)
    account_id: Mapped[str | None] = fk("accounts.id", "SET NULL")
    appointment_id: Mapped[str | None] = fk("appointments.id", "SET NULL", index=True)
    created_at: Mapped[dt.datetime]


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index(None, "account_id", "created_at"),)

    id: Mapped[StrPk]
    account_id: Mapped[str] = fk("accounts.id", "CASCADE")
    kind: Mapped[str]
    title: Mapped[str]
    body: Mapped[str]
    link: Mapped[str | None]
    dedupe_key: Mapped[str] = mapped_column(unique=True)
    read_at: Mapped[dt.datetime | None]
    created_at: Mapped[dt.datetime]


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        Index(None, "doctor_id", "status", "visit_date"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),
    )

    id: Mapped[StrPk]
    doctor_id: Mapped[str] = fk("doctors.id")
    appointment_id: Mapped[str | None] = fk("appointments.id", "SET NULL", unique=True)
    account_id: Mapped[str | None] = fk("accounts.id", "SET NULL")
    rating: Mapped[int]
    criteria: Mapped[dict[str, Any]]
    comment: Mapped[str]
    author_label: Mapped[str]
    visit_date: Mapped[dt.date]
    status: Mapped[ReviewStatus]
    moderated_by: Mapped[str | None] = fk("accounts.id", "SET NULL")
    moderated_at: Mapped[dt.datetime | None]
    created_at: Mapped[dt.datetime]

    doctor: Mapped[Doctor] = relationship()


# --- Trợ lý AI ---------------------------------------------------------------


class KbDocument(Base):
    __tablename__ = "kb_documents"

    id: Mapped[StrPk]
    title: Mapped[str]
    kind: Mapped[KbKind]
    status: Mapped[KbStatus]
    ai_use: Mapped[AiUse]
    source_label: Mapped[str]
    sources: Mapped[list[Any]]
    summary: Mapped[str]
    body_md: Mapped[str]
    slug: Mapped[str | None] = mapped_column(unique=True)
    department_id: Mapped[str | None] = fk("departments.id")
    read_minutes: Mapped[int | None]
    image_url: Mapped[str | None]
    updated_at: Mapped[dt.datetime]
    updated_by: Mapped[str | None] = fk("accounts.id", "SET NULL")


class KbChunk(Base):
    __tablename__ = "kb_chunks"

    id: Mapped[StrPk]
    document_id: Mapped[str] = fk("kb_documents.id", "CASCADE", index=True)
    position: Mapped[int]
    heading: Mapped[str]
    content: Mapped[str]
    search_text: Mapped[str]
    ai_use: Mapped[AiUse]
    # Chỉ tải khi cần: đa số truy vấn không dùng tới.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(384), deferred=True)


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        Index(None, "account_id", "updated_at"),
        Index(None, "guest_id", "updated_at"),
        Index(None, "updated_at"),
    )

    id: Mapped[StrPk]
    account_id: Mapped[str | None] = fk("accounts.id", "CASCADE")
    guest_id: Mapped[str | None]
    title: Mapped[str]
    triage_level: Mapped[TriageLevel]
    triage_pending: Mapped[bool] = mapped_column(default=False)
    state: Mapped[dict[str, Any]] = mapped_column(default=dict)
    engine: Mapped[ChatEngine]
    model: Mapped[str | None]
    prompt_version: Mapped[str]
    created_at: Mapped[dt.datetime]
    updated_at: Mapped[dt.datetime]


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("conversation_id", "seq"),
        UniqueConstraint("conversation_id", "client_message_id"),
    )

    id: Mapped[StrPk]
    conversation_id: Mapped[str] = fk("conversations.id", "CASCADE")
    seq: Mapped[int]
    role: Mapped[MessageRole]
    content: Mapped[str]
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    raw_content: Mapped[list[Any] | None] = mapped_column(JSONB(none_as_null=True))
    client_message_id: Mapped[str | None]
    engine: Mapped[ChatEngine | None]
    stop_reason: Mapped[str | None]
    created_at: Mapped[dt.datetime]


class ToolLog(Base):
    __tablename__ = "tool_logs"
    __table_args__ = (Index(None, "created_at"),)

    id: Mapped[StrPk]
    conversation_id: Mapped[str] = fk("conversations.id", "CASCADE", index=True)
    # Không đặt khóa ngoại: tool chạy xong trước khi tin trả lời được lưu.
    message_id: Mapped[str | None]
    name: Mapped[str]
    input: Mapped[dict[str, Any]]
    output: Mapped[dict[str, Any]]
    ok: Mapped[bool]
    error_code: Mapped[str | None]
    latency_ms: Mapped[int]
    created_at: Mapped[dt.datetime]


class AiUsage(Base):
    """Giữ lại khi xóa hội thoại để ngân sách tháng vẫn đúng."""

    __tablename__ = "ai_usage"
    __table_args__ = (Index(None, "created_at"), Index(None, "account_id", "created_at"))

    id: Mapped[StrPk]
    conversation_id: Mapped[str | None] = fk("conversations.id", "SET NULL", index=True)
    account_id: Mapped[str | None] = fk("accounts.id", "SET NULL")
    model: Mapped[str]
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    cache_read_tokens: Mapped[int] = mapped_column(default=0)
    cache_write_tokens: Mapped[int] = mapped_column(default=0)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 6), default=0)
    status: Mapped[UsageStatus]
    created_at: Mapped[dt.datetime]


class AuditLog(Base):
    """Không khóa ngoại tới accounts: nhật ký phải còn dù tài khoản bị xóa."""

    __tablename__ = "audit_logs"
    __table_args__ = (Index(None, "created_at"),)

    id: Mapped[StrPk]
    actor_id: Mapped[str]
    actor_role: Mapped[Role]
    action: Mapped[str]
    entity: Mapped[str]
    entity_id: Mapped[str]
    # Tên trường và giá trị cũ, mới của cấu hình. Không ghi dữ liệu cá nhân.
    detail: Mapped[dict[str, Any] | None]
    created_at: Mapped[dt.datetime]
