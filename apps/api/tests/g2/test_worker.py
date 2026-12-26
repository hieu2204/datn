"""Worker: gửi thư, nhắc hẹn, vắng mặt, khóa đặt lịch, xóa chat."""

from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app import worker
from app.core import clock
from app.mail import outbox
from app.models import Account, Appointment, Conversation, Message, Notification, Outbox
from tests.g2.helpers import NOW, at, book

NINE = at("09:00", 1)


def mails(db, kind=None):
    db.expire_all()
    statement = select(Outbox).order_by(Outbox.created_at, Outbox.id)
    return db.scalars(statement.where(Outbox.kind == kind) if kind else statement).all()


def status_of(db, appointment):
    db.expire_all()
    return db.get(Appointment, appointment.id).status


# --- Gửi thư -----------------------------------------------------------------


def test_tick_twice_sends_once(an, booked, db, monkeypatch):
    delivered = []
    monkeypatch.setattr(outbox, "deliver", lambda mail: delivered.append(mail.id))
    code = booked(an, NINE)["code"]
    worker.tick()
    worker.tick()
    assert len(delivered) == 1
    assert [(mail.status, mail.attempts) for mail in mails(db)] == [("sent", 1)]
    timeline = an.get(f"/api/v1/appointments/{code}").json()["timeline"]
    assert timeline[1] == {
        "key": "email_sent",
        "state": "done",
        "at": "2026-12-24T07:40:00+07:00",
    }


def test_failed_mail_retries_then_gives_up(an, booked, db, monkeypatch):
    def fail(mail):
        raise OSError("mất mạng")

    monkeypatch.setattr(outbox, "deliver", fail)
    booked(an, NINE)
    real = clock.real_now()
    waits = []
    for _ in range(outbox.MAX_ATTEMPTS):
        monkeypatch.setattr(clock, "real_now", lambda moment=real: moment)
        assert outbox.send_due() == 0
        mail = mails(db)[0]
        waits.append((mail.next_attempt_at - real).total_seconds())
        assert outbox.send_due() == 0
        assert mails(db)[0].attempts == mail.attempts, "chưa tới hạn mà đã thử lại"
        real = max(real, mail.next_attempt_at) + timedelta(seconds=1)
    assert waits[:4] == [30, 60, 120, 240]
    assert (mails(db)[0].status, mails(db)[0].attempts) == ("failed", outbox.MAX_ATTEMPTS)


# --- Nhắc hẹn ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "before"), [("remind_24h", timedelta(hours=24)), ("remind_2h", timedelta(hours=2))]
)
def test_reminder_boundary_and_no_duplicates(an, db, doctor, frozen, kind, before):
    starts_at = at("09:00", 4)
    book(db, an.patient, doctor, starts_at, scheduled_at=starts_at - before)
    frozen(starts_at - before - timedelta(seconds=1))
    worker.tick()
    assert mails(db, kind) == []
    frozen(starts_at - before)
    worker.tick()
    worker.tick()
    assert len(mails(db, kind)) == 1
    assert len(db.scalars(select(Notification).where(Notification.kind == kind)).all()) == 1


def test_no_reminder_when_scheduled_after_the_mark(an, db, doctor, frozen):
    starts_at = at("09:00", 4)
    for before in (timedelta(hours=24), timedelta(hours=2)):
        item = book(
            db,
            an.patient,
            doctor,
            starts_at,
            scheduled_at=starts_at - before + timedelta(seconds=1),
        )
        frozen(starts_at - before + timedelta(minutes=1))
        worker.tick()
        assert mails(db) == []
        assert db.scalars(select(Notification)).all() == []
        db.delete(db.get(Appointment, item.id))
        db.commit()


def test_reschedule_gets_its_own_reminder(an, db, doctor, frozen):
    item = book(db, an.patient, doctor, NINE)
    frozen(NINE - timedelta(hours=24))
    worker.tick()
    item.starts_at, item.ends_at = at("09:00", 4), at("09:15", 4)
    db.commit()
    frozen(at("09:00", 3))
    worker.tick()
    assert len(mails(db, "remind_24h")) == 2


def test_missed_reminders_are_not_sent_late(an, db, doctor, frozen):
    book(db, an.patient, doctor, NINE)
    frozen(NINE - timedelta(hours=2))
    worker.tick()
    assert [mail.kind for mail in mails(db)] == ["remind_2h"]
    frozen(NINE)
    worker.tick()
    assert len(mails(db)) == 1


def test_reminder_respects_email_choice_and_status(an, binh, db, doctor, frozen, make_patient):
    book(db, an.patient, doctor, NINE, remind_email=False)
    book(db, binh.patient, doctor, at("09:15", 1), status="cancelled")
    book(db, make_patient(None), doctor, at("09:30", 1))
    frozen(NINE - timedelta(hours=23))
    worker.tick()
    assert mails(db) == []
    assert db.scalars(select(Notification.account_id)).all() == [an.account.id]


# --- Vắng mặt và khóa đặt lịch -----------------------------------------------


def test_no_show_boundary(an, db, doctor, frozen):
    item = book(db, an.patient, doctor, at("09:00"))
    frozen(at("09:30"))
    worker.tick()
    assert status_of(db, item) == "confirmed"
    frozen(at("09:30", seconds=1))
    worker.tick()
    worker.tick()
    assert status_of(db, item) == "no_show"
    assert len(db.scalars(select(Notification)).all()) == 1
    body = an.get(f"/api/v1/appointments/{item.code}").json()
    assert body["timeline"][-1]["key"] == "no_show"


@pytest.mark.parametrize("status", ["checked_in", "in_progress", "completed", "cancelled"])
def test_other_statuses_never_become_no_show(an, db, doctor, frozen, status):
    item = book(db, an.patient, doctor, at("09:00"), status=status)
    frozen(at("12:00"))
    worker.tick()
    assert status_of(db, item) == status


def locked_until(db, client):
    db.expire_all()
    return db.get(Account, client.account.id).booking_locked_until


def test_third_no_show_locks_thirty_days(an, db, doctor, frozen, hold):
    book(db, an.patient, doctor, at("08:00", -30), status="no_show")
    book(db, an.patient, doctor, at("08:00"))
    now = at("10:00")
    frozen(now)
    worker.tick()
    assert locked_until(db, an) is None  # mới 2 lần
    book(db, an.patient, doctor, at("09:15"))
    worker.tick()
    assert locked_until(db, an) == now + timedelta(days=30)
    assert hold(an, at("09:00", 1)).json()["code"] == "ACCOUNT_LOCKED"

    # Hết hạn khóa, không vắng thêm: vẫn đủ 3 lần trong 90 ngày nhưng không khóa lại.
    frozen(now + timedelta(days=30))
    worker.tick()
    assert locked_until(db, an) == now + timedelta(days=30)
    assert hold(an, at("09:00", 32)).status_code == 201


def test_no_shows_older_than_window_do_not_count(an, db, doctor, frozen):
    now = at("10:00")
    book(db, an.patient, doctor, now - timedelta(days=90, minutes=15), status="no_show")
    book(db, an.patient, doctor, at("08:00", -10), status="no_show")
    book(db, an.patient, doctor, at("09:00"))
    frozen(now)
    worker.tick()
    assert locked_until(db, an) is None


def test_no_show_exactly_ninety_days_ago_counts(an, db, doctor, frozen):
    now = at("10:00")
    book(db, an.patient, doctor, now - timedelta(days=90), status="no_show")
    book(db, an.patient, doctor, at("08:00", -10), status="no_show")
    book(db, an.patient, doctor, at("09:00"))
    frozen(now)
    worker.tick()
    assert locked_until(db, an) == now + timedelta(days=30)


# --- Xóa chat, chịu lỗi ------------------------------------------------------


def test_purge_conversations_after_retention(an, db):
    for updated_at in (NOW - timedelta(days=90), NOW - timedelta(days=90, seconds=1)):
        conversation = Conversation(
            id=uuid4().hex,
            account_id=an.account.id,
            title="Hỏi giờ khám",
            triage_level="normal",
            engine="basic",
            prompt_version="test",
            created_at=updated_at,
            updated_at=updated_at,
        )
        db.add(conversation)
        db.flush()
        db.add(
            Message(
                conversation_id=conversation.id,
                seq=1,
                role="user",
                content="Xin chào",
                created_at=updated_at,
            )
        )
    db.commit()
    worker.tick()
    assert db.scalar(select(func.count()).select_from(Conversation)) == 1
    assert db.scalar(select(func.count()).select_from(Message)) == 1


def test_one_failing_step_does_not_stop_the_others(an, booked, db, monkeypatch):
    def broken():
        raise RuntimeError("hỏng")

    booked(an, NINE)
    monkeypatch.setattr(worker, "mark_no_shows", broken)
    worker.tick()
    assert mails(db)[0].status == "sent"
