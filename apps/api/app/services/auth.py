"""Đăng ký, mã xác thực, đăng nhập (hợp đồng mục 5 và 8.2).

Email lạ hoặc không hợp lệ cho mục đích đang xin vẫn được tạo dòng OTP, chỉ không gửi thư. Nhờ vậy
thời gian chờ gửi lại, số lần sai và khóa mã giống hệt nhau, không lộ email nào có thật.
"""

import secrets
from datetime import datetime, timedelta
from hmac import compare_digest
from math import ceil
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app import mail
from app.core import audit, clock, rate_limit
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.errors import AppError, ErrorCode
from app.core.masking import mask_phone
from app.core.security import (
    Actor,
    create_session,
    hash_password,
    revoke_sessions,
    sign,
    signature_matches,
    verify_password,
)
from app.enums import (
    AccountStatus,
    AppointmentStatus,
    ConsentPurpose,
    MailKind,
    OtpPurpose,
    Role,
)
from app.models import (
    Account,
    Appointment,
    AuthSession,
    Consent,
    Conversation,
    Message,
    Notification,
    Otp,
    Patient,
    Payment,
    Review,
    VisitResult,
    new_id,
)
from app.schemas.account import ExportOut, MeOut, OtpSent, RegisterIn
from app.services import payments

# Đổi khi sửa Điều khoản hoặc Chính sách bảo mật.
CONSENT_VERSION = "2026-12-31"

OTP_TTL = timedelta(minutes=10)
OTP_RESEND = timedelta(seconds=60)
OTP_MAX_ATTEMPTS = 5
OTP_LOCK = timedelta(minutes=15)
OTP_KEEP = timedelta(days=1)
# Trần theo (email, IP); trần theo riêng email cao hơn để người ngoài không chặn được chủ email.
OTP_PER_HOUR, OTP_EMAIL_PER_HOUR = 5, 15
OTP_EMAIL_MAX_ATTEMPTS = 15
RESET_TTL = timedelta(minutes=10)
LOGIN_LIMIT, LOGIN_WINDOW = 5, 15 * 60
LOGIN_EMAIL_LIMIT = 30

HOME_PATHS = {
    Role.patient: "/tai-khoan",
    Role.receptionist: "/le-tan",
    Role.doctor: "/bs",
    Role.admin: "/quan-tri",
}


def me_out(db: Session, account: Account) -> MeOut:
    locked_until = account.booking_locked_until
    if locked_until and locked_until <= clock.now(db):
        locked_until = None
    unread = db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.account_id == account.id, Notification.read_at.is_(None))
    )
    return MeOut(
        id=account.id,
        email=account.email,
        full_name=account.full_name,
        phone_masked=mask_phone(account.phone),
        role=account.role,
        doctor_id=account.doctor_id,
        booking_locked_until=locked_until,
        ai_consent=account.ai_consent_at is not None,
        unread_notifications=unread or 0,
        google_linked=account.google_sub is not None,
        must_change_password=account.must_change_password,
        home_path=HOME_PATHS[account.role],
    )


def _account_by_email(db: Session, email: str, *, lock: bool = False) -> Account | None:
    statement = select(Account).where(Account.email == email)
    return db.scalar(statement.with_for_update() if lock else statement)


# --- Mã xác thực -------------------------------------------------------------


def _seconds_until(moment: datetime, now: datetime) -> int:
    return max(1, ceil((moment - now).total_seconds()))


def _latest_otp(db: Session, email: str, purpose: OtpPurpose, *, lock: bool = False) -> Otp | None:
    statement = (
        select(Otp)
        .where(Otp.email == email, Otp.purpose == purpose)
        .order_by(Otp.created_at.desc())
        .limit(1)
    )
    return db.scalar(statement.with_for_update() if lock else statement)


def _reject_if_locked(otp: Otp | None, now: datetime) -> None:
    if otp and otp.locked_until and now < otp.locked_until:
        raise AppError(
            ErrorCode.OTP_LOCKED, details={"retry_after": _seconds_until(otp.locked_until, now)}
        )


def _issue_otp(db: Session, email: str, purpose: OtpPurpose, ip: str) -> tuple[str, str]:
    """Tạo mã mới, mã cũ hết tác dụng vì chỉ mã gần nhất được xét. Trả (id, mã)."""
    # Hai yêu cầu cùng lúc cho một email phải xếp hàng, nếu không cùng qua được mốc 60 giây.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"otp:{email}", 0))))
    now = clock.real_now()
    previous = _latest_otp(db, email, purpose)
    _reject_if_locked(previous, now)
    if previous and now < previous.created_at + OTP_RESEND:
        wait = _seconds_until(previous.created_at + OTP_RESEND, now)
        raise AppError(
            ErrorCode.RATE_LIMITED,
            f"Mã vừa được gửi. Vui lòng chờ {wait} giây rồi thử lại.",
            {"retry_after": wait},
        )
    # Không gửi được mã thì cũng không cần đếm, nên đếm chung giao dịch, khỏi mượn thêm kết nối.
    rate_limit.hit_in(db, f"otp:{email}|{ip}", OTP_PER_HOUR, 3600)
    rate_limit.hit_in(db, f"otp-ip:{ip}", settings.ip_otp_limit, 3600)
    rate_limit.hit_in(db, f"otp:{email}", OTP_EMAIL_PER_HOUR, 3600)
    db.execute(delete(Otp).where(Otp.email == email, Otp.created_at < now - OTP_KEEP))
    code = f"{secrets.randbelow(1_000_000):06d}"
    otp = Otp(
        id=new_id(),
        email=email,
        purpose=purpose,
        code_hash=sign("otp", purpose, email, code),
        attempts=0,
        expires_at=now + OTP_TTL,
        created_at=now,
    )
    db.add(otp)
    return otp.id, code


def _mail_otp(
    db: Session, email: str, account_id: str | None, purpose: OtpPurpose, otp_id: str, code: str
) -> None:
    mail.enqueue(
        db,
        MailKind.otp,
        email,
        {"code": code, "purpose": purpose, "expires_minutes": int(OTP_TTL.total_seconds() // 60)},
        f"otp:{otp_id}",
        account_id=account_id,
        is_secret=True,
    )


def _otp_sent(email: str) -> OtpSent:
    return OtpSent(
        email=email,
        expires_in=int(OTP_TTL.total_seconds()),
        resend_after=int(OTP_RESEND.total_seconds()),
    )


def _can_receive(account: Account | None, purpose: OtpPurpose) -> bool:
    if account is None or account.role != Role.patient:
        return False
    wanted = AccountStatus.pending if purpose == OtpPurpose.register else AccountStatus.active
    return account.status == wanted


def _consume_otp(email: str, purpose: OtpPurpose, code: str, ip: str) -> None:
    """Kiểm mã trong giao dịch riêng: lần sai phải được đếm dù yêu cầu kết thúc bằng lỗi.

    Số lần sai đếm theo (email, IP) để người ngoài không khóa được mã của chủ email; mã chỉ bị khóa
    khi tổng số lần sai từ mọi nơi chạm trần cao hơn. Tắt giới hạn tần suất thì không biết IP nào
    sai, nên khóa mã ngay ở mức thấp.
    """
    error = None
    per_ip = settings.rate_limit_enabled
    guess_key = f"otp-guess:{purpose}:{email}|{ip}"
    lock_seconds = int(OTP_LOCK.total_seconds())
    with SessionLocal.begin() as db:
        now = clock.real_now()
        otp = _latest_otp(db, email, purpose, lock=True)
        _reject_if_locked(otp, now)
        if per_ip:
            mine, retry_after = rate_limit.used(db, guess_key, lock_seconds)
            if mine >= OTP_MAX_ATTEMPTS:
                raise AppError(ErrorCode.OTP_LOCKED, details={"retry_after": retry_after})
        if otp is None or otp.used_at or otp.locked_until or now >= otp.expires_at:
            raise AppError(ErrorCode.OTP_EXPIRED)
        if signature_matches(otp.code_hash, "otp", purpose, email, code):
            otp.used_at = now
            return
        otp.attempts += 1
        ceiling = OTP_EMAIL_MAX_ATTEMPTS if per_ip else OTP_MAX_ATTEMPTS
        mine = rate_limit.add(db, guess_key, lock_seconds) if per_ip else otp.attempts
        if otp.attempts >= ceiling:
            otp.locked_until = now + OTP_LOCK
            error = AppError(ErrorCode.OTP_LOCKED, details={"retry_after": lock_seconds})
        elif mine >= OTP_MAX_ATTEMPTS:
            _, retry_after = rate_limit.used(db, guess_key, lock_seconds)
            error = AppError(ErrorCode.OTP_LOCKED, details={"retry_after": retry_after})
        else:
            left = min(OTP_MAX_ATTEMPTS - mine, ceiling - otp.attempts)
            error = AppError(ErrorCode.OTP_INVALID, details={"attempts_left": left})
    raise error


def send_otp(db: Session, email: str, purpose: OtpPurpose, ip: str = "") -> OtpSent:
    otp_id, code = _issue_otp(db, email, purpose, ip)
    account = _account_by_email(db, email)
    # Email lạ cũng soạn thư rồi bỏ, nếu không trả lời nhanh hơn hẳn và lộ email nào có thật.
    with db.begin_nested() as draft:
        account_id = account.id if account else None
        _mail_otp(db, email, account_id, purpose, otp_id, code)
        if not _can_receive(account, purpose):
            draft.rollback()
    return _otp_sent(email)


def verify_otp(
    db: Session, email: str, purpose: OtpPurpose, code: str, signup_proof: str = "", ip: str = ""
) -> tuple[Account, str | None]:
    """Trả tài khoản và token đặt lại mật khẩu (chỉ với mục đích `reset`)."""
    _consume_otp(email, purpose, code, ip)
    account = _account_by_email(db, email, lock=True)
    if not _can_receive(account, purpose):
        # Chỉ xảy ra khi đoán trúng mã của email lạ, hoặc tài khoản vừa bị khóa.
        raise AppError(ErrorCode.OTP_EXPIRED)
    now = clock.real_now()
    if purpose == OtpPurpose.register:
        if not compare_digest(
            _signup_proof(email, account.password_hash).encode(), signup_proof.encode()
        ):
            raise AppError(
                ErrorCode.OTP_EXPIRED,
                "Đăng ký này không bắt đầu từ trình duyệt đang dùng. Vui lòng đăng ký lại.",
            )
        account.status = AccountStatus.active
        account.email_verified_at = now
    if purpose == OtpPurpose.reset:
        return account, _reset_token(account, now + RESET_TTL)
    return account, None


# --- Đăng ký, đăng nhập, mật khẩu --------------------------------------------


def record_consent(
    db: Session, account_id: str, purpose: ConsentPurpose, granted: bool, at: datetime
) -> None:
    db.add(
        Consent(
            id=new_id(),
            account_id=account_id,
            purpose=purpose,
            granted=granted,
            version=CONSENT_VERSION,
            created_at=at,
        )
    )


def set_ai_consent(db: Session, actor: Actor, accepted: bool) -> Account:
    """Chỉ ghi lịch sử khi trạng thái đổi: bấm hai lần không thành hai lần đồng ý."""
    account = db.scalar(select(Account).where(Account.id == actor.id).with_for_update())
    if accepted != (account.ai_consent_at is not None):
        now = clock.now(db)
        account.ai_consent_at = now if accepted else None
        record_consent(db, account.id, ConsentPurpose.ai_claude, accepted, now)
    return account


def _signup_proof(email: str, password_hash: str) -> str:
    return sign("signup", email, password_hash)


def fill_patient_account(
    db: Session, *, email: str, full_name: str, phone: str, password_hash: str
) -> Account:
    """Tạo tài khoản chờ xác thực, hoặc ghi đè lần đăng ký dở của cùng email.

    Chỉ gọi khi email chưa có tài khoản nào đã xác thực và đang giữ khóa của email đó.
    """
    account = _account_by_email(db, email, lock=True)
    if account is None:
        account = Account(id=new_id(), email=email, role=Role.patient, status=AccountStatus.pending)
        account.created_at = clock.now(db)
        db.add(account)
    account.full_name = full_name
    account.phone = phone
    account.password_hash = password_hash
    account.consent_at = clock.now(db)
    account.consent_version = CONSENT_VERSION
    db.flush()
    # Lần đăng ký dở có thể là của người lạ: lời đồng ý đó không phải của chủ email.
    db.execute(delete(Consent).where(Consent.account_id == account.id))
    for purpose in (ConsentPurpose.terms, ConsentPurpose.health_data):
        record_consent(db, account.id, purpose, True, account.consent_at)
    db.flush()
    return account


def register(db: Session, body: RegisterIn, ip: str = "") -> tuple[OtpSent, str]:
    """Trả thêm dấu của lần đăng ký để đặt vào cookie; `verify_otp` đòi lại dấu này.

    Không có nó, người lạ đăng ký đè email đang chờ xác thực, rồi chủ email nhập mã mới nhất và
    mở tài khoản mang mật khẩu của người lạ.
    """
    # Băm trước mọi nhánh để thời gian trả lời không lộ email đã tồn tại.
    password_hash = hash_password(body.password)
    proof = _signup_proof(body.email, password_hash)
    otp_id, code = _issue_otp(db, body.email, OtpPurpose.register, ip)
    account = _account_by_email(db, body.email, lock=True)
    if account and account.status != AccountStatus.pending:
        mail.enqueue(
            db,
            MailKind.account_exists,
            account.email,
            {"full_name": account.full_name},
            f"account_exists:{otp_id}",
            account_id=account.id,
        )
        return _otp_sent(body.email), proof
    account = fill_patient_account(
        db,
        email=body.email,
        full_name=body.full_name,
        phone=body.phone,
        password_hash=password_hash,
    )
    _mail_otp(db, account.email, account.id, OtpPurpose.register, otp_id, code)
    return _otp_sent(body.email), proof


def login_key(email: str) -> str:
    return f"login:{email}"


def login(db: Session, email: str, password: str, *, staff: bool = False, ip: str = "") -> Account:
    """Bệnh nhân và nhân viên có trang riêng. Vào nhầm trang thì báo như sai mật khẩu, để trang công
    khai không cho biết email nào là của nhân viên."""
    # Đếm theo (email, IP) trước: bị chặn ở đây thì không tính vào trần chung của email, nên một
    # người ngoài gõ sai liên tục không khóa được tài khoản của người khác.
    key, ip_key = login_key(email), f"{login_key(email)}|{ip}"
    rate_limit.hit(ip_key, LOGIN_LIMIT, LOGIN_WINDOW)
    rate_limit.hit(key, LOGIN_EMAIL_LIMIT, LOGIN_WINDOW)
    account = _account_by_email(db, email)
    checked_hash = account.password_hash if account else None
    # Mọi lý do từ chối dưới đây đều đã qua một lần băm, nên thời gian trả lời như nhau.
    valid = verify_password(checked_hash, password)
    if not valid or (account.role != Role.patient) is not staff:
        raise AppError(ErrorCode.INVALID_CREDENTIALS)
    # So mật khẩu mất vài chục mili giây; trong lúc đó tài khoản có thể vừa bị khóa hoặc đổi mật
    # khẩu. Khóa dòng rồi xem lại, và giữ khóa tới khi phiên được ghi: lệnh khóa tài khoản đến sau
    # sẽ thấy phiên này mà xóa, không để nó sống lại lúc mở khóa.
    db.refresh(account, with_for_update=True)
    expires_at = account.temporary_password_expires_at
    if (
        account.status != AccountStatus.active
        or account.password_hash != checked_hash
        or (expires_at and clock.real_now() >= expires_at)
    ):
        raise AppError(ErrorCode.INVALID_CREDENTIALS)
    rate_limit.refund(db, ip_key, LOGIN_WINDOW)
    rate_limit.refund(db, key, LOGIN_WINDOW)
    if staff:
        audit.log(db, Actor.of(account), "auth.login", "account", account.id)
    return account


def open_session(
    db: Session, account: Account, *, remember: bool, replaces: Actor | None = None
) -> tuple[str, bool]:
    """Tạo phiên, hủy phiên cũ của chính trình duyệt này. Trả token và `remember` thực áp dụng."""
    if replaces and replaces.session_hash:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == replaces.session_hash))
    remember = remember and account.role == Role.patient
    account.last_login_at = clock.real_now()
    return create_session(db, account, remember=remember), remember


def _reset_token(account: Account, expires_at: datetime) -> str:
    """Ký kèm mã băm mật khẩu hiện tại nên dùng xong một lần là token tự hết giá trị."""
    expires = str(int(expires_at.timestamp()))
    signature = sign("reset", account.id, expires, account.password_hash)
    return f"{account.id}.{expires}.{signature}"


def reset_password(db: Session, token: str, new_password: str) -> None:
    invalid = AppError(ErrorCode.RESET_TOKEN_INVALID)
    if not token.isascii():
        raise invalid
    try:
        account_id, expires, signature = token.split(".")
        expires_at = int(expires)
    except ValueError:
        raise invalid from None
    account = db.scalar(select(Account).where(Account.id == account_id).with_for_update())
    if (
        account is None
        or not signature_matches(signature, "reset", account.id, expires, account.password_hash)
        or clock.real_now().timestamp() >= expires_at
        or account.status != AccountStatus.active
    ):
        raise invalid
    account.password_hash = hash_password(new_password)
    revoke_sessions(db, account.id)
    # Quên mật khẩu thường đi kèm nhiều lần gõ sai; đã chứng minh giữ email thì cho vào ngay.
    rate_limit.clear(db, login_key(account.email), LOGIN_WINDOW)


def change_password(db: Session, actor: Actor, current: str, new: str) -> None:
    # Cùng mức với đăng nhập, để phiên bị lấy trộm không dùng dò được mật khẩu.
    key = f"password:{actor.id}"
    rate_limit.hit(key, LOGIN_LIMIT, LOGIN_WINDOW)
    account = db.scalar(select(Account).where(Account.id == actor.id).with_for_update())
    if not verify_password(account.password_hash, current):
        raise AppError(ErrorCode.INVALID_CREDENTIALS, "Mật khẩu hiện tại không đúng.")
    rate_limit.refund(db, key, LOGIN_WINDOW)
    if account.must_change_password and new == current:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            details={"fields": {"new_password": "Mật khẩu mới phải khác mật khẩu tạm"}},
        )
    account.password_hash = hash_password(new)
    account.must_change_password = False
    account.temporary_password_expires_at = None
    if account.role != Role.patient:
        audit.log(db, actor, "auth.change_password", "account", account.id)
    revoke_sessions(db, account.id, keep_hash=actor.session_hash)


# --- Tải dữ liệu cá nhân ------------------------------------------------------


def _pick(row: Any, *names: str) -> dict[str, Any]:
    values = {name: getattr(row, name) for name in names}
    return {
        name: clock.vn_iso(value) if isinstance(value, datetime) else value
        for name, value in values.items()
    }


def export_data(db: Session, actor: Actor) -> ExportOut:
    """Mọi thứ người bệnh đã nhập, cùng kết quả khám, đơn thuốc, dịch vụ đã làm và phiếu thu của họ.

    Ghi chú nội bộ của bác sĩ (`doctor_note`) không xuất.
    """
    account = db.get_one(Account, actor.id)
    consents = db.scalars(
        select(Consent)
        .where(Consent.account_id == actor.id)
        .order_by(Consent.created_at, Consent.purpose)
    )
    patients = db.scalars(
        select(Patient)
        .where(Patient.account_id == actor.id, Patient.deleted_at.is_(None))
        .order_by(Patient.created_at)
    )
    appointments = db.scalars(
        select(Appointment)
        .options(joinedload(Appointment.doctor), joinedload(Appointment.patient))
        .where(Appointment.account_id == actor.id)
        .order_by(Appointment.starts_at)
    ).all()
    ids = [item.id for item in appointments]
    services = payments.service_lines(db, ids)
    results = {
        row.appointment_id: row
        for row in db.scalars(select(VisitResult).where(VisitResult.appointment_id.in_(ids)))
    }
    receipts: dict[str, list[dict[str, Any]]] = {item: [] for item in ids}
    for payment in db.scalars(
        select(Payment).where(Payment.appointment_id.in_(ids)).order_by(Payment.created_at)
    ):
        receipts[payment.appointment_id].append(
            _pick(payment, "status", "method", "amount", "items", "note", "created_at", "paid_at")
        )

    def result_of(item: Appointment) -> dict[str, Any] | None:
        # Như trang xem kết quả: chỉ trả sau khi khám xong.
        row = results.get(item.id)
        if row is None or item.status != AppointmentStatus.completed:
            return None
        return _pick(row, "diagnosis", "advice", "prescription", "updated_at")

    reviews = db.scalars(
        select(Review)
        .options(joinedload(Review.doctor))
        .where(Review.account_id == actor.id)
        .order_by(Review.created_at)
    )
    conversations = db.scalars(
        select(Conversation)
        .where(Conversation.account_id == actor.id)
        .order_by(Conversation.created_at)
    ).all()
    messages: dict[str, list[dict[str, Any]]] = {item.id: [] for item in conversations}
    for message in db.scalars(
        select(Message).where(Message.conversation_id.in_(messages)).order_by(Message.seq)
    ):
        messages[message.conversation_id].append(_pick(message, "role", "content", "created_at"))
    return ExportOut(
        account=_pick(
            account,
            "id",
            "email",
            "full_name",
            "created_at",
            "consent_at",
            "consent_version",
            "ai_consent_at",
        )
        | {
            "phone_masked": mask_phone(account.phone),
            "google_linked": account.google_sub is not None,
        },
        consents=[_pick(item, "purpose", "granted", "version", "created_at") for item in consents],
        patients=[
            _pick(
                patient,
                "id",
                "full_name",
                "relation",
                "dob",
                "gender",
                "bhyt_masked",
                "created_at",
            )
            | {"phone_masked": mask_phone(patient.phone)}
            for patient in patients
        ],
        appointments=[
            _pick(
                item,
                "code",
                "status",
                "channel",
                "starts_at",
                "ends_at",
                "reason",
                "use_bhyt",
                "fee",
                "reschedule_count",
                "created_at",
                "checked_in_at",
                "completed_at",
                "cancelled_at",
                "cancel_reason",
            )
            | {
                "doctor": item.doctor.display_name,
                "patient": item.patient.full_name,
                "result": result_of(item),
                "services": [
                    line.model_dump(include={"name", "price", "quantity"})
                    for line in services.get(item.id, [])
                ],
                "payments": receipts[item.id],
            }
            for item in appointments
        ],
        reviews=[
            _pick(item, "rating", "criteria", "comment", "visit_date", "status", "created_at")
            | {"doctor": item.doctor.display_name}
            for item in reviews
        ],
        conversations=[
            _pick(item, "id", "title", "created_at", "updated_at") | {"messages": messages[item.id]}
            for item in conversations
        ],
    )
