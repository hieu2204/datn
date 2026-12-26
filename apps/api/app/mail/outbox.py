"""Gửi thư đang chờ.

Mỗi thư đi qua ba bước: nhận thư (giao dịch ngắn, đẩy `next_attempt_at` ra xa để worker khác không
lấy), gửi khi không giữ kết nối CSDL nào, rồi ghi kết quả.

Giới hạn: đây là "gửi ít nhất một lần". Worker chết, hoặc mất mạng, đúng giữa lúc máy chủ thư đã
nhận và lúc ghi kết quả thì thư được gửi lại. Message-ID không đổi giữa các lần nên một số hộp thư
tự gộp bản trùng, nhưng không có gì bảo đảm.
"""

import logging
import smtplib
import ssl
import time
from contextlib import suppress
from datetime import timedelta
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import format_datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock, settings_store
from app.core.config import settings
from app.core.db import SessionLocal
from app.enums import AppointmentStatus, MailKind, OutboxStatus
from app.models import Appointment, Outbox

logger = logging.getLogger("antam.mail")

# 30 giây, 1, 2, 4... phút: lần cuối cách lần đầu khoảng 4 giờ 15 phút.
MAX_ATTEMPTS = 10
FIRST_RETRY = timedelta(seconds=30)
# Áp cho từng bước mạng; cả lượt gửi khoảng chục bước nên phải ngắn hơn nhiều so với LEASE.
SMTP_TIMEOUT_SECONDS = 10
LEASE = timedelta(minutes=5)
# Hết khoảng này thì để thư còn lại cho vòng sau, để worker còn nhắc hẹn và báo nhịp.
BUDGET_SECONDS = 20
# Bằng hạn của mã xác thực (services/auth.py): gửi mã đã hết hạn chỉ làm người nhận rối.
SECRET_TTL = timedelta(minutes=10)

REMINDERS = (MailKind.remind_24h, MailKind.remind_2h)


def warn_if_not_sending() -> None:
    if settings.mail_mode == "outbox":
        logger.warning(
            "MAIL_MODE=outbox: KHÔNG gửi email thật. Người dùng sẽ không nhận được mã xác thực "
            "và thư nhắc hẹn. Hãy đặt MAIL_MODE=smtp và các biến SMTP_*."
        )


# --- SMTP --------------------------------------------------------------------


def _one_line(value: str) -> str:
    """Xuống dòng trong tiêu đề là cách chèn thêm người nhận hay nội dung giả."""
    return " ".join("".join(char if char.isprintable() else " " for char in value).split())


def build_message(mail: Outbox, sender_name: str, reply_to: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = Address(display_name=_one_line(sender_name), addr_spec=settings.smtp_from)
    message["To"] = Address(addr_spec=mail.to_email)
    message["Reply-To"] = Address(addr_spec=reply_to)
    message["Subject"] = _one_line(mail.subject)
    message["Date"] = format_datetime(clock.real_now())
    message["Message-ID"] = f"<{mail.id}@{settings.smtp_from.rpartition('@')[2]}>"
    # Báo máy nhận đừng gửi thư "đang đi vắng" trả lời lại.
    message["Auto-Submitted"] = "auto-generated"
    message.set_content(mail.text)
    message.add_alternative(mail.html, subtype="html")
    return message


def _connect() -> smtplib.SMTP:
    where = {"host": settings.smtp_host, "port": settings.smtp_port}
    if settings.smtp_security == "ssl":
        context = ssl.create_default_context()
        return smtplib.SMTP_SSL(**where, timeout=SMTP_TIMEOUT_SECONDS, context=context)
    return smtplib.SMTP(**where, timeout=SMTP_TIMEOUT_SECONDS)


def deliver(mail: Outbox) -> None:
    """Gửi một thư, lỗi thì ném ngoại lệ.

    MAIL_MODE=outbox: thư nằm sẵn trong bảng, /dev/mailbox đọc trực tiếp nên không gửi đi đâu.
    """
    if settings.mail_mode == "outbox":
        return
    with SessionLocal() as db:
        sender = settings_store.get_group(db, "email")
    message = build_message(mail, sender["sender_name"], sender["reply_to"])
    smtp = _connect()
    try:
        if settings.smtp_security == "starttls":
            # Máy chủ không có STARTTLS thì lệnh này ném lỗi, không lùi về gửi không mã hóa.
            smtp.starttls(context=ssl.create_default_context())
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password.get_secret_value())
        smtp.send_message(message, settings.smtp_from, [mail.to_email])
        # Thư đã được nhận: lỗi lúc chào không được tính là gửi hỏng, nếu không sẽ gửi lại.
        with suppress(OSError):
            smtp.quit()
    finally:
        smtp.close()


# --- Hàng đợi ----------------------------------------------------------------


def _outdated(db: Session, mail: Outbox) -> bool:
    """Thư gửi muộn thành vô ích hoặc gây hiểu nhầm."""
    if settings.mail_mode == "outbox":
        return False
    now = clock.now(db)
    if mail.is_secret:
        return now >= mail.created_at + SECRET_TTL
    if mail.kind in REMINDERS and mail.appointment_id:
        visit = db.get_one(Appointment, mail.appointment_id)
        return (
            visit.status != AppointmentStatus.confirmed
            or visit.needs_action_reason is not None
            or visit.starts_at <= now
        )
    return False


def _claim() -> Outbox | None:
    """Nhận thư tới hạn. Lần thử được đếm ngay ở đây, nên thư làm chết worker không lặp mãi."""
    with SessionLocal.begin() as db:
        mail = db.scalars(
            select(Outbox)
            .where(
                Outbox.status == OutboxStatus.pending,
                Outbox.next_attempt_at <= clock.real_now(),
            )
            .order_by(Outbox.next_attempt_at, Outbox.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).one_or_none()
        if mail is None:
            return None
        if mail.attempts >= MAX_ATTEMPTS or _outdated(db, mail):
            mail.status = OutboxStatus.failed
        else:
            mail.attempts += 1
            mail.next_attempt_at = clock.real_now() + LEASE
        return mail


def _finish(claimed: Outbox, error: Exception | None) -> None:
    with SessionLocal.begin() as db:
        # Đọc giờ trước khi sửa thư: đọc sau sẽ tách thành hai lần UPDATE, và lần thứ hai
        # khiến PostgreSQL khóa cả dòng tài khoản, dễ khóa chéo với bước nhắc hẹn.
        now = clock.now(db)
        mail = db.get_one(Outbox, claimed.id, with_for_update=True)
        if mail.status != OutboxStatus.pending or mail.attempts != claimed.attempts:
            return  # Quá LEASE nên worker khác đã nhận thư này.
        if error is None:
            mail.status = OutboxStatus.sent
            mail.sent_at = now
        elif mail.attempts >= MAX_ATTEMPTS or _refused_for_good(error):
            mail.status = OutboxStatus.failed
        else:
            mail.next_attempt_at = clock.real_now() + FIRST_RETRY * 2 ** (mail.attempts - 1)


def _refused_for_good(error: Exception) -> bool:
    """Địa chỉ không tồn tại (5xx): thử lại chỉ làm giảm uy tín của địa chỉ gửi."""
    return isinstance(error, smtplib.SMTPRecipientsRefused) and all(
        code >= 500 for code, _ in error.recipients.values()
    )


def _only_this_mail(error: Exception) -> bool:
    refused = (smtplib.SMTPRecipientsRefused, smtplib.SMTPDataError)
    # Lỗi của smtplib cũng là OSError; còn lại là hỏng kết nối, đăng nhập hay cấu hình.
    return isinstance(error, refused) or not isinstance(error, OSError)


def send_due(limit: int = 200) -> int:
    """Gửi các thư tới hạn, trả số thư đã gửi."""
    sent = 0
    deadline = time.monotonic() + BUDGET_SECONDS
    for _ in range(limit):
        mail = _claim()
        if mail is None:
            break
        if mail.status == OutboxStatus.failed:
            logger.warning("Bỏ thư %s: quá hạn hoặc hết lượt thử", mail.id)
            continue
        error = None
        try:
            deliver(mail)
        except Exception as failure:
            error = failure
            # Chỉ ghi loại lỗi: nội dung lỗi có thể chứa địa chỉ người nhận.
            logger.warning("Gửi thư %s lỗi: %s", mail.id, type(failure).__name__)
        else:
            sent += 1
        _finish(mail, error)
        if error and not _only_this_mail(error):
            break  # Máy chủ thư hỏng: đừng đốt lượt thử của các thư còn lại.
        if time.monotonic() >= deadline:
            break
    return sent
