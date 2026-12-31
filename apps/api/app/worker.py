"""Tiến trình nền: python -m app.worker. Chạy lại bao nhiêu lần cũng không gửi trùng."""

import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select

from app import mail
from app.core import clock, heartbeat, safe_logs, settings_store
from app.core.db import SessionLocal, engine
from app.enums import AppointmentStatus, EventType, MailKind
from app.mail import outbox
from app.models import (
    Account,
    Appointment,
    AuthSession,
    Conversation,
    Notification,
    Otp,
    RateLimit,
)
from app.services import booking, notifications, payments

logger = logging.getLogger("antam.worker")
safe_logs.install()

INTERVAL_SECONDS = 15
BATCH = 500

REMINDER_TITLES = {
    MailKind.remind_24h: "Nhắc lịch khám trong 24 giờ tới",
    MailKind.remind_2h: "Sắp tới giờ khám",
}


def tick() -> None:
    """Một vòng quét: vắng mặt và khóa đặt lịch, nhắc hẹn, gửi thư, xóa dữ liệu quá hạn."""
    steps: tuple[Callable[[], int], ...] = (
        heartbeat.beat,
        mark_no_shows,
        queue_reminders,
        outbox.send_due,
        reconcile_payments,
        offer_earlier_slots,
        purge_conversations,
        purge_expired_access,
    )
    for step in steps:
        try:
            count = step()
        except Exception:
            # Một việc lỗi không được chặn các việc còn lại.
            logger.exception("Bước %s lỗi, thử lại ở vòng sau", step.__name__)
        else:
            if count:
                logger.info("%s: %s", step.__name__, count)


def mark_no_shows() -> int:
    """Lịch đã xác nhận mà quá giờ hẹn cộng thời gian chờ thì thành vắng mặt."""
    with SessionLocal() as db:
        wait = booking.no_show_wait(db)
        overdue = db.scalars(
            select(Appointment.id)
            .where(
                Appointment.status == AppointmentStatus.confirmed,
                Appointment.needs_action_reason.is_(None),
                Appointment.starts_at < clock.now(db) - wait,
            )
            .order_by(Appointment.starts_at)
            .limit(BATCH)
        ).all()
    marked = 0
    for appointment_id in overdue:
        with SessionLocal.begin() as db:
            appointment = booking.lock_appointment(db, Appointment.id == appointment_id)
            now = clock.now(db)
            if appointment.status != AppointmentStatus.confirmed:
                continue  # Vừa được check-in hoặc hủy.
            if now <= appointment.starts_at + wait:
                continue
            if booking.mark_if_doctor_away(db, appointment, now):
                continue  # Lỗi của bệnh viện, không tính vắng cho người bệnh.
            appointment.status = AppointmentStatus.no_show
            appointment.updated_at = now
            booking.add_event(
                db,
                appointment,
                EventType.no_show,
                now,
                from_status=AppointmentStatus.confirmed,
            )
            db.flush()
            if appointment.account_id:
                notifications.notify(
                    db,
                    appointment.account_id,
                    "no_show",
                    "Lịch hẹn bị tính vắng mặt",
                    booking.summary_line(appointment),
                    booking.appointment_link(appointment.code),
                    f"no_show:{appointment.id}",
                )
                _lock_after_no_show(db, appointment, now)
            marked += 1
    return marked


def _lock_after_no_show(db, appointment: Appointment, now: datetime) -> None:
    """Chỉ gọi khi vừa có lần vắng mới, nên hết hạn khóa mà không vắng thêm thì không khóa lại."""
    policy = settings_store.get_group(db, "booking")
    window_start = now - timedelta(days=policy["no_show_lock_window_days"])
    count = db.scalar(
        select(func.count()).where(
            Appointment.account_id == appointment.account_id,
            Appointment.status == AppointmentStatus.no_show,
            Appointment.no_show_excused_at.is_(None),
            Appointment.starts_at >= window_start,
        )
    )
    if count < policy["no_show_lock_count"]:
        return
    account = db.get_one(Account, appointment.account_id)
    account.booking_locked_until = now + timedelta(days=policy["no_show_lock_days"])
    notifications.notify(
        db,
        account.id,
        "account_locked",
        "Tài khoản tạm khóa đặt lịch",
        f"Bạn đã vắng mặt {count} lần trong {policy['no_show_lock_window_days']} ngày. "
        f"Có thể đặt lịch lại sau {clock.to_vn(account.booking_locked_until):%H:%M %d/%m/%Y}.",
        None,
        f"account_locked:{appointment.id}",
    )


def queue_reminders() -> int:
    """Nhắc trước 24 giờ và 2 giờ: thông báo cho mọi người, email cho ai đã chọn nhận."""
    return sum(_remind(kind) for kind in booking.REMINDERS)


def _remind(kind: MailKind) -> int:
    before, until = booking.REMINDERS[kind]
    with SessionLocal() as db:
        now = clock.now(db)
        rows = db.scalars(
            select(Appointment).where(
                Appointment.status == AppointmentStatus.confirmed,
                Appointment.account_id.is_not(None),
                Appointment.needs_action_reason.is_(None),
                Appointment.starts_at > now + until,
                Appointment.starts_at <= now + before,
                Appointment.scheduled_at <= Appointment.starts_at - before,
            )
        ).all()
        keys = {booking.reminder_key(kind, row): row.id for row in rows}
        # Mỗi lần nhắc luôn ghi một thông báo, nên thông báo là dấu đã nhắc.
        done = set(
            db.scalars(select(Notification.dedupe_key).where(Notification.dedupe_key.in_(keys)))
        )
    todo = [appointment_id for key, appointment_id in keys.items() if key not in done]
    return sum(_remind_one(kind, appointment_id) for appointment_id in todo)


def _remind_one(kind: MailKind, appointment_id: str) -> int:
    with SessionLocal.begin() as db:
        appointment = booking.lock_appointment(db, Appointment.id == appointment_id)
        now = clock.now(db)
        due = now >= appointment.starts_at - booking.REMINDERS[kind][0]
        if (
            appointment.status != AppointmentStatus.confirmed
            or not due
            or not booking.reminder_applies(kind, appointment, now)
        ):
            return 0  # Vừa bị hủy hoặc đổi giờ.
        if booking.mark_if_doctor_away(db, appointment, now):
            return 0  # Nhắc người bệnh đến lúc bác sĩ nghỉ thì họ đi về không.
        account = db.get_one(Account, appointment.account_id)
        key = booking.reminder_key(kind, appointment)
        if appointment.remind_email:
            mail.enqueue(
                db,
                kind,
                account.email,
                {
                    "appointment": booking.to_appointment_out(db, appointment, now),
                    "full_name": account.full_name,
                },
                key,
                account_id=account.id,
                appointment_id=appointment.id,
            )
        notifications.notify(
            db,
            account.id,
            kind,
            REMINDER_TITLES[kind],
            booking.summary_line(appointment),
            booking.appointment_link(appointment.code),
            key,
        )
        return 1


def reconcile_payments() -> int:
    """Người trả đóng trang rồi vẫn phải ghi nhận: hỏi payOS từng phiếu QR đang chờ."""
    with SessionLocal() as db:
        waiting = payments.pending_qr(db, BATCH)
    for payment_id in waiting:
        with SessionLocal() as db:
            payments.refresh(db, payment_id)
    return 0


def offer_earlier_slots() -> int:
    """Báo người bệnh đã bật nhắc khi bác sĩ của họ còn giờ trống sớm hơn."""
    with SessionLocal() as db:
        waiting = db.scalars(
            select(Appointment.id).where(
                Appointment.notify_earlier,
                Appointment.status == AppointmentStatus.confirmed,
                Appointment.account_id.is_not(None),
                Appointment.starts_at > clock.now(db),
            )
        ).all()
    for appointment_id in waiting:
        with SessionLocal.begin() as db:
            booking.notify_earlier_slot(db, db.get_one(Appointment, appointment_id))
    return 0


def purge_conversations() -> int:
    """Xóa hội thoại quá hạn lưu; tin nhắn và nhật ký tool bị xóa theo."""
    with SessionLocal.begin() as db:
        keep = timedelta(days=settings_store.get(db, "ai.retention_days"))
        result = db.execute(
            delete(Conversation).where(Conversation.updated_at < clock.now(db) - keep)
        )
        return result.rowcount


def purge_expired_access() -> int:
    """Xóa phiên, mã xác thực, bộ đếm đã hết hạn quá một ngày.

    Khách chưa đăng nhập cũng tạo được mã và bộ đếm cho email bất kỳ, không dọn thì phình mãi.
    """
    before = clock.real_now() - timedelta(days=1)
    with SessionLocal.begin() as db:
        return sum(
            db.execute(delete(model).where(moment < before)).rowcount
            for model, moment in (
                (AuthSession, AuthSession.expires_at),
                (Otp, Otp.expires_at),
                (RateLimit, RateLimit.window_start),
            )
        )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger.info("Worker bắt đầu, quét mỗi %s giây", INTERVAL_SECONDS)
    try:
        while True:
            tick()
            time.sleep(INTERVAL_SECONDS)
    except KeyboardInterrupt:
        logger.info("Worker dừng")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
