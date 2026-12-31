"""Enum dùng chung cho CSDL, API và luật nghiệp vụ (hợp đồng mục 3)."""

from enum import StrEnum


class Role(StrEnum):
    patient = "patient"
    receptionist = "receptionist"
    doctor = "doctor"
    admin = "admin"


class AccountStatus(StrEnum):
    pending = "pending"
    active = "active"
    disabled = "disabled"


class AppointmentStatus(StrEnum):
    confirmed = "confirmed"
    checked_in = "checked_in"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"
    no_show = "no_show"


class EventType(StrEnum):
    created = "created"
    rescheduled = "rescheduled"
    cancelled = "cancelled"
    checked_in = "checked_in"
    started = "started"
    completed = "completed"
    no_show = "no_show"


class Channel(StrEnum):
    web = "web"
    ai_chat = "ai_chat"
    counter = "counter"


class Relation(StrEnum):
    self = "self"
    father = "father"
    mother = "mother"
    child = "child"
    spouse = "spouse"
    other = "other"


class Gender(StrEnum):
    male = "male"
    female = "female"
    other = "other"


class Session(StrEnum):
    """Buổi khám. Đừng nhầm với phiên đăng nhập hay session của SQLAlchemy."""

    morning = "morning"
    afternoon = "afternoon"


class LeaveSession(StrEnum):
    morning = "morning"
    afternoon = "afternoon"
    full = "full"


class DayStatus(StrEnum):
    open = "open"
    no_shift = "no_shift"
    leave = "leave"
    holiday = "holiday"
    full = "full"
    past = "past"
    out_of_range = "out_of_range"


class SlotStatus(StrEnum):
    available = "available"
    held = "held"
    booked = "booked"
    past = "past"


class ReviewStatus(StrEnum):
    pending = "pending"
    approved = "approved"
    hidden = "hidden"


class OtpPurpose(StrEnum):
    register = "register"
    login = "login"
    reset = "reset"


class KbKind(StrEnum):
    policy = "policy"
    regulation = "regulation"
    process = "process"
    guide = "guide"
    article = "article"


class KbStatus(StrEnum):
    approved = "approved"
    needs_check = "needs_check"
    unreviewed = "unreviewed"


class AiUse(StrEnum):
    cite = "cite"
    cite_with_notice = "cite_with_notice"
    link_only = "link_only"
    none = "none"


class TriageLevel(StrEnum):
    normal = "normal"
    yellow = "yellow"
    red = "red"


class ChatEngine(StrEnum):
    basic = "basic"
    claude = "claude"


class MessageRole(StrEnum):
    user = "user"
    assistant = "assistant"


class BhytCoverage(StrEnum):
    yes = "yes"
    no = "no"
    depends = "depends"


class MailKind(StrEnum):
    otp = "otp"
    account_exists = "account_exists"
    booking_confirmed = "booking_confirmed"
    booking_rescheduled = "booking_rescheduled"
    booking_cancelled = "booking_cancelled"
    remind_24h = "remind_24h"
    remind_2h = "remind_2h"
    booking_affected = "booking_affected"


class PaymentStatus(StrEnum):
    pending = "pending"
    paid = "paid"
    cancelled = "cancelled"
    expired = "expired"


class PaymentMethod(StrEnum):
    cash = "cash"
    qr = "qr"


class ActionReason(StrEnum):
    """Vì sao một lịch hẹn cần xử lý: bệnh viện đổi lịch làm việc sau khi đã nhận đặt."""

    doctor_leave = "doctor_leave"
    holiday = "holiday"
    shift_removed = "shift_removed"
    doctor_inactive = "doctor_inactive"


class LinkRequestStatus(StrEnum):
    """Yêu cầu nối hồ sơ lập tại quầy vào tài khoản, chờ quản trị viên duyệt."""

    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class ConsentPurpose(StrEnum):
    terms = "terms"
    health_data = "health_data"
    ai_claude = "ai_claude"


class OutboxStatus(StrEnum):
    pending = "pending"
    sent = "sent"
    failed = "failed"


class UsageStatus(StrEnum):
    reserved = "reserved"
    settled = "settled"
    failed = "failed"
