"""Ca ranh giới và chịu lỗi bổ sung sau khi soát tiêu chí gói 2."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from psycopg.errors import DeadlockDetected
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app import worker
from app.core import clock
from app.mail import outbox
from app.models import Account, Appointment, AppointmentEvent, DoctorLeave, Notification, Outbox
from app.services import booking
from tests.g2.helpers import NOW, assert_error, at, book, together

NINE = at("09:00", 1)
PATH = "/api/v1/appointments"


def reschedule(client, code, hold_id):
    return client.post(f"{PATH}/{code}/reschedule", json={"hold_id": hold_id})


def test_confirm_boundary_ten_minutes(an, binh, hold, confirm, frozen):
    mine, other = hold(an, NINE).json(), hold(binh, at("10:00", 1)).json()
    frozen(NOW + timedelta(minutes=10, seconds=-1))
    assert confirm(an, mine["hold_id"]).status_code == 201
    # Đúng giây hết hạn thì từ chối, dù chưa ai lấy ô giờ đó.
    frozen(NOW + timedelta(minutes=10))
    assert_error(confirm(binh, other["hold_id"]), "HOLD_EXPIRED")


def test_locked_account_cannot_reschedule_but_can_view_and_cancel(an, hold, db, doctor):
    code = book(db, an.patient, doctor, NINE).code
    an.account.booking_locked_until = NOW + timedelta(days=1)
    db.commit()
    assert_error(hold(an, at("14:00", 2), for_appointment_code=code), "ACCOUNT_LOCKED")
    body = an.get(f"{PATH}/{code}").json()
    assert (body["can_cancel"], body["can_reschedule"]) == (True, False)
    assert body["blocked_reason"] == "ACCOUNT_LOCKED"
    assert an.post(f"{PATH}/{code}/cancel", json={}).status_code == 200


def test_reschedule_rechecks_rules_at_the_last_step(an, hold, db, doctor, frozen):
    """Giữ chỗ hợp lệ nhưng lúc bấm đổi thì bác sĩ nghỉ, hoặc đã quá mốc 4 giờ."""
    item = book(db, an.patient, doctor, NINE)
    frozen(NINE - timedelta(hours=4))
    held = hold(an, at("14:00", 2), for_appointment_code=item.code).json()
    frozen(NINE - timedelta(hours=4) + timedelta(seconds=1))
    assert_error(reschedule(an, item.code, held["hold_id"]), "TOO_LATE", min_hours=4)
    frozen(NINE - timedelta(hours=4))
    db.add(
        DoctorLeave(
            doctor_id=doctor.id,
            date=at("14:00", 2).date(),
            session="afternoon",
            reason="Họp",
            created_at=NOW,
        )
    )
    db.commit()
    assert_error(reschedule(an, item.code, held["hold_id"]), "SLOT_UNAVAILABLE", day_status="leave")
    db.expire_all()
    kept = db.get(Appointment, item.id)
    assert (kept.starts_at, kept.reschedule_count, kept.status) == (NINE, 0, "confirmed")


def deadlock():
    return OperationalError("", {}, DeadlockDetected())


def test_deadlock_is_retried_exactly_once(db):
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise deadlock()
        return "xong"

    assert booking.run_transaction(db, flaky) == "xong"
    assert len(calls) == 2
    calls.clear()

    def always():
        calls.append(1)
        raise deadlock()

    with pytest.raises(OperationalError):
        booking.run_transaction(db, always)
    assert len(calls) == 2


def test_new_no_show_after_the_lock_ended_locks_again(an, db, doctor, frozen):
    for days in (-40, -39):
        book(db, an.patient, doctor, at("08:00", days), status="no_show")
    an.account.booking_locked_until = NOW - timedelta(days=1)
    db.commit()
    book(db, an.patient, doctor, at("08:00"))
    now = at("08:30", seconds=1)
    frozen(now)
    worker.tick()
    db.expire_all()
    account = db.get(Account, an.account.id)
    assert account.booking_locked_until == now + timedelta(days=30)


def test_two_workers_at_once_do_not_duplicate(an, db, doctor, frozen, monkeypatch):
    delivered = []
    monkeypatch.setattr(outbox, "deliver", lambda mail: delivered.append(mail.id))
    for index in range(4):
        starts_at = NINE + timedelta(minutes=15 * index)
        book(db, an.patient, doctor, starts_at)
        book(db, an.patient, doctor, at("08:00", -index - 1), status="confirmed")
    frozen(NINE - timedelta(hours=23))
    together([worker.tick] * 4)
    worker.tick()

    def count(model, *conditions):
        return db.scalar(select(func.count()).select_from(model).where(*conditions))

    db.expire_all()
    assert count(Outbox) == count(Outbox, Outbox.status == "sent") == 4
    assert len(delivered) == len(set(delivered)) == 4
    assert count(Notification, Notification.kind == "remind_24h") == 4
    assert count(AppointmentEvent, AppointmentEvent.type == "no_show") == 4
    assert count(Notification, Notification.kind == "no_show") == 4


def test_odd_input_never_becomes_a_server_error(an, login):
    desk = login("receptionist")
    calls = [
        an.get(f"{PATH}/%00"),
        an.post(f"{PATH}/%00/cancel", json={}),
        an.delete("/api/v1/holds/%00"),
        desk.get("/api/v1/staff/appointments/%00"),
        desk.get("/api/v1/staff/patients/%00"),
        desk.get("/api/v1/staff/queue", params={"doctor_id": "\x00"}),
        desk.get("/api/v1/staff/appointments", params={"date": "2100-12-31"}),
        desk.get("/api/v1/staff/appointments", params={"date": "1900-01-01"}),
        desk.get("/api/v1/staff/appointments", params={"page": 10_000}),
        desk.get("/api/v1/staff/doctors-schedule", params={"date": "2100-12-31"}),
    ]
    assert [call.status_code for call in calls if call.status_code >= 500] == []


def test_sending_mail_does_not_wait_for_the_account_row(an, booked, db, monkeypatch):
    """Cập nhật thư hai lần trong một giao dịch sẽ khóa cả tài khoản, gây khóa chéo với nhắc hẹn."""
    booked(an, NINE)
    # Đồng hồ đứng không đọc CSDL; đồng hồ thật có đọc, và chính lần đọc đó gây UPDATE sớm.
    monkeypatch.setattr(clock, "now", lambda db: NOW + timedelta(seconds=clock.offset_seconds(db)))
    booking.lock_account(db, an.account.id)
    with ThreadPoolExecutor(1) as pool:
        sending = pool.submit(outbox.send_due)
        try:
            assert sending.result(timeout=10) == 1
        finally:
            db.rollback()
