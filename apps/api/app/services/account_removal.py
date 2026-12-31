"""Người bệnh tự xóa tài khoản.

Xóa thông tin nhận dạng và nội dung trò chuyện; giữ lại dòng lịch hẹn, kết luận của bác sĩ, phiếu
thu và điểm đánh giá (không còn gắn với người nào) để bệnh viện đối soát và điểm bác sĩ không đổi.
Phần chữ tự do được giữ thì lọc họ tên, số điện thoại, email, số giấy tờ.
"""

import re
import secrets
from collections.abc import Callable, Iterable
from datetime import date

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.ai.privacy import redact
from app.core import clock, rate_limit
from app.core.errors import AppError, ErrorCode
from app.core.security import Actor, hash_password, revoke_sessions, verify_password
from app.enums import AccountStatus, AppointmentStatus
from app.models import (
    Account,
    AiUsage,
    Appointment,
    AppointmentEvent,
    Conversation,
    Notification,
    Otp,
    Outbox,
    Patient,
    Payment,
    Review,
    SlotClaim,
    VisitResult,
)
from app.services.catalog import invalid

_LIMIT, _WINDOW = 5, 15 * 60
_UPCOMING = (
    AppointmentStatus.confirmed,
    AppointmentStatus.checked_in,
    AppointmentStatus.in_progress,
)
REMOVED_NAME = "Tài khoản đã xóa"
REMOVED_DOMAIN = "@xoa.invalid"


def _scrubber(names: Iterable[str]) -> Callable[[str], str]:
    """Hàm lọc chữ tự do: họ tên đã biết của tài khoản, rồi tới `redact`.

    Chỉ lọc tên từ hai chữ trở lên: tên một chữ như "An" sẽ nuốt cả từ thường.
    """
    known = sorted({name.strip() for name in names if " " in name.strip()}, key=len, reverse=True)
    pattern = "|".join(re.escape(name) for name in known)
    found = re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", re.IGNORECASE) if known else None

    def scrub(text: str) -> str:
        return redact(found.sub("[tên đã ẩn]", text) if found else text)

    return scrub


def delete_own_account(db: Session, actor: Actor, password: str) -> None:
    # Cùng mức với đăng nhập, để phiên bị lấy trộm không dùng dò được mật khẩu.
    key = f"password:{actor.id}"
    rate_limit.hit(key, _LIMIT, _WINDOW)
    account = db.scalar(select(Account).where(Account.id == actor.id).with_for_update())
    if not verify_password(account.password_hash, password):
        raise AppError(ErrorCode.INVALID_CREDENTIALS, "Mật khẩu không đúng.")
    rate_limit.refund(db, key, _WINDOW)
    # Xóa rồi đăng ký lại không được là cách né khóa đặt lịch vì vắng mặt.
    if account.booking_locked_until and account.booking_locked_until > clock.now(db):
        raise invalid("password", "Tài khoản đang bị khóa đặt lịch, hết hạn khóa mới xóa được.")

    mine = Appointment.account_id == account.id
    upcoming = db.scalar(
        select(func.count()).select_from(Appointment).where(mine, Appointment.status.in_(_UPCOMING))
    )
    if upcoming:
        raise invalid("password", f"Bạn còn {upcoming} lịch hẹn chưa khám. Hãy hủy trước khi xóa.")

    appointment_ids = list(db.scalars(select(Appointment.id).where(mine)))
    # Thư giữ tên, địa chỉ và giờ khám nên xóa hẳn, kể cả thư đang chờ gửi.
    db.execute(
        delete(Outbox).where(
            or_(
                Outbox.account_id == account.id,
                Outbox.appointment_id.in_(appointment_ids),
                Outbox.to_email == account.email,
            )
        )
    )
    db.execute(delete(Otp).where(Otp.email == account.email))
    db.execute(delete(Notification).where(Notification.account_id == account.id))
    db.execute(update(AiUsage).where(AiUsage.account_id == account.id).values(account_id=None))
    # Tin nhắn và nhật ký tool xóa theo hội thoại; lịch hẹn chỉ mất liên kết.
    db.execute(delete(Conversation).where(Conversation.account_id == account.id))
    db.execute(
        delete(SlotClaim).where(
            SlotClaim.account_id == account.id, SlotClaim.appointment_id.is_(None)
        )
    )
    db.execute(
        update(Appointment).where(mine).values(reason=None, cancel_reason=None, remind_email=False)
    )
    # Đọc tên trước khi hồ sơ bị ẩn danh ở dưới.
    names = db.scalars(select(Patient.full_name).where(Patient.account_id == account.id))
    scrub = _scrubber([account.full_name, *names])
    for appointment in db.scalars(select(Appointment).where(mine)):
        if appointment.doctor_note:
            appointment.doctor_note = scrub(appointment.doctor_note)
    for result in db.scalars(
        select(VisitResult).where(VisitResult.appointment_id.in_(appointment_ids))
    ):
        result.diagnosis, result.advice = scrub(result.diagnosis), scrub(result.advice)
        result.prescription = [
            {key: scrub(value) if isinstance(value, str) else value for key, value in line.items()}
            for line in result.prescription
        ]
    # Giữ lý do hủy phiếu để đối soát.
    for payment in db.scalars(
        select(Payment).where(
            Payment.appointment_id.in_(appointment_ids), Payment.note.is_not(None)
        )
    ):
        payment.note = scrub(payment.note)
    for event in db.scalars(
        select(AppointmentEvent).where(AppointmentEvent.appointment_id.in_(appointment_ids))
    ):
        event.data = {name: value for name, value in event.data.items() if name != "reason"}
    for patient in db.scalars(select(Patient).where(Patient.account_id == account.id)):
        patient.full_name = REMOVED_NAME
        patient.phone = None
        patient.bhyt_masked = None
        patient.dob = date(patient.dob.year, 1, 1)
        patient.deleted_at = patient.deleted_at or clock.now(db)
    db.execute(
        update(Review)
        .where(Review.account_id == account.id)
        .values(account_id=None, comment="", author_label="Người dùng đã xóa")
    )

    revoke_sessions(db, account.id)
    account.email = f"da-xoa-{account.id}{REMOVED_DOMAIN}"
    account.full_name = REMOVED_NAME
    account.phone = None
    account.google_sub = None
    account.password_hash = hash_password(secrets.token_urlsafe(32))
    account.status = AccountStatus.disabled
    account.consent_at = account.consent_version = account.ai_consent_at = None
    account.booking_locked_until = None
    account.is_demo = False
