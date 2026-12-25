"""Xác nhận, xem, đổi, hủy lịch của bệnh nhân."""

from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.enums import ChatEngine, TriageLevel
from app.models import (
    Appointment,
    AppointmentEvent,
    BookingCounter,
    Conversation,
    DoctorLeave,
    Notification,
    Outbox,
    Review,
    SlotClaim,
)
from app.services import booking
from tests.g2.helpers import NOW, TODAY, assert_error, at, book

NINE = at("09:00", 1)
PATH = "/api/v1/appointments"


def cancel(client, code, **body):
    return client.post(f"{PATH}/{code}/cancel", json=body)


def reschedule(client, code, hold_id):
    return client.post(f"{PATH}/{code}/reschedule", json={"hold_id": hold_id})


# --- Xác nhận ----------------------------------------------------------------


def test_confirm_creates_everything_once(an, hold, confirm, db):
    db.add(BookingCounter(date=TODAY + timedelta(days=1), last_no=41))
    db.commit()
    hold_id = hold(an, NINE).json()["hold_id"]
    first = confirm(an, hold_id, reason="Đau ngực khi leo cầu thang")
    body = first.json()
    assert first.status_code == 201
    assert body["code"] == "BK-20261225-0042"
    assert (body["status"], body["channel"], body["fee"]) == ("confirmed", "web", 300_000)
    assert (body["can_cancel"], body["can_reschedule"], body["blocked_reason"]) == (
        True,
        True,
        None,
    )
    assert body["qr_token"]
    assert body["patient"]["upcoming_count"] == 1

    again = confirm(an, hold_id)
    assert (again.status_code, again.json()["code"]) == (200, body["code"])
    for model in (Appointment, AppointmentEvent, Outbox, Notification, SlotClaim):
        assert db.scalar(select(func.count()).select_from(model)) == 1, model
    claim = db.scalars(select(SlotClaim)).one()
    assert (claim.expires_at, claim.appointment_id is not None) == (None, True)
    assert an.get("/api/v1/holds/current").json()["hold"] is None


def test_confirm_boundary_of_hold(an, hold, confirm, frozen):
    hold_id = hold(an, NINE).json()["hold_id"]
    frozen(NOW + timedelta(minutes=10))
    assert_error(confirm(an, hold_id), "HOLD_EXPIRED")
    frozen(NOW + timedelta(minutes=10, seconds=-1))
    assert confirm(an, hold_id).status_code == 201


def test_confirm_someone_elses_hold_is_404(an, binh, hold, confirm):
    hold_id = hold(an, NINE).json()["hold_id"]
    assert_error(confirm(binh, hold_id), "NOT_FOUND")
    assert confirm(an, hold_id).status_code == 201
    assert_error(confirm(binh, hold_id), "NOT_FOUND")


def test_confirm_after_someone_took_the_expired_hold(an, binh, hold, confirm, frozen):
    hold_id = hold(an, NINE).json()["hold_id"]
    frozen(NOW + timedelta(minutes=10))
    assert hold(binh, NINE).status_code == 201
    assert_error(confirm(an, hold_id), "HOLD_EXPIRED")


def test_confirm_with_other_peoples_patient(an, binh, hold, confirm):
    hold_id = hold(an, NINE).json()["hold_id"]
    assert_error(confirm(an, hold_id, patient_id=binh.patient.id), "NOT_FOUND")


def test_bhyt_needs_a_doctor_who_accepts_it(an, hold, confirm, db, doctor):
    doctor.accepts_bhyt = False
    db.commit()
    hold_id = hold(an, NINE).json()["hold_id"]
    response = confirm(an, hold_id, use_bhyt=True)
    assert response.status_code == 400
    assert "use_bhyt" in response.json()["details"]["fields"]
    assert confirm(an, hold_id, use_bhyt=False).status_code == 201


def test_confirm_requires_policy(an, hold, confirm):
    hold_id = hold(an, NINE).json()["hold_id"]
    assert_error(confirm(an, hold_id, policy_accepted=False), "VALIDATION_ERROR")


def test_confirm_rechecks_leave(an, hold, confirm, db, doctor):
    hold_id = hold(an, NINE).json()["hold_id"]
    db.add(
        DoctorLeave(
            doctor_id=doctor.id, date=NINE.date(), session="full", reason="Ốm", created_at=NOW
        )
    )
    db.commit()
    assert_error(confirm(an, hold_id), "SLOT_UNAVAILABLE", day_status="leave")


def test_confirm_rechecks_limit_and_lock(an, hold, confirm, db, doctor):
    hold_id = hold(an, NINE).json()["hold_id"]
    for index in range(3):
        book(db, an.patient, doctor, at("13:00", 2 + 2 * index))
    assert_error(confirm(an, hold_id), "LIMIT_UPCOMING", limit=3)
    an.account.booking_locked_until = NOW + timedelta(days=1)
    db.commit()
    assert_error(confirm(an, hold_id), "ACCOUNT_LOCKED")


def test_third_upcoming_accepted_fourth_rejected(an, booked, hold):
    for index in range(3):
        booked(an, at("09:00", 1) + timedelta(minutes=15 * index))
    assert_error(hold(an, at("11:00", 1)), "LIMIT_UPCOMING", limit=3)


def test_patient_busy(an, hold, confirm, make_doctor, db):
    other = make_doctor("nguyen-lan", name="Nguyễn Lan")
    existing = book(db, an.patient, other, NINE)
    hold_id = hold(an, NINE).json()["hold_id"]
    assert_error(confirm(an, hold_id), "PATIENT_BUSY", code=existing.code)


def make_conversation(db, account):
    conversation = Conversation(
        id=uuid4().hex,
        account_id=account.id,
        title="Đau ngực",
        triage_level=TriageLevel.normal,
        engine=ChatEngine.basic,
        prompt_version="test",
        created_at=NOW,
        updated_at=NOW,
    )
    db.add(conversation)
    db.commit()
    return conversation.id


def test_conversation_sets_channel_and_lock(an, binh, hold, confirm, db, monkeypatch):
    hold_id = hold(an, NINE).json()["hold_id"]
    foreign = make_conversation(db, binh.account)
    assert_error(confirm(an, hold_id, conversation_id=foreign), "NOT_FOUND")
    mine = make_conversation(db, an.account)
    monkeypatch.setattr(booking.redflags, "is_conversation_locked", lambda *args: True)
    assert_error(confirm(an, hold_id, conversation_id=mine), "CONVERSATION_LOCKED")
    monkeypatch.setattr(booking.redflags, "is_conversation_locked", lambda *args: False)
    assert confirm(an, hold_id, conversation_id=mine).json()["channel"] == "ai_chat"


# --- Xem ---------------------------------------------------------------------


def test_list_tabs_and_counts(an, binh, db, doctor):
    late = book(db, an.patient, doctor, at("09:00", 2))
    soon = book(db, an.patient, doctor, at("09:00", 1))
    book(db, an.patient, doctor, at("08:00", -3), status="completed", completed_at=NOW)
    book(db, an.patient, doctor, at("08:00", -4), status="no_show")
    book(db, an.patient, doctor, at("08:00", -5), status="cancelled", cancelled_at=NOW)
    book(db, binh.patient, doctor, at("10:00", 1))
    page = an.get(PATH).json()
    assert [item["code"] for item in page["items"]] == [soon.code, late.code]
    assert page["counts"] == {"upcoming": 2, "completed": 1, "cancelled": 2}
    assert an.get(PATH, params={"tab": "cancelled"}).json()["total"] == 2
    done = an.get(PATH, params={"tab": "completed"}).json()["items"][0]
    assert (done["qr_token"], done["can_review"], done["can_cancel"]) == (None, True, False)


def test_detail_belongs_to_owner(an, binh, db, doctor):
    code = book(db, an.patient, doctor, NINE).code
    assert an.get(f"{PATH}/{code}").json()["server_now"] == "2026-12-24T07:40:00+07:00"
    assert_error(binh.get(f"{PATH}/{code}"), "NOT_FOUND")
    assert_error(cancel(binh, code), "NOT_FOUND")
    assert_error(reschedule(binh, code, "x"), "NOT_FOUND")


def test_review_window_and_existing_review(an, db, doctor, frozen):
    item = book(db, an.patient, doctor, at("08:00"), status="completed", completed_at=at("08:20"))
    frozen(at("23:59", 30))
    assert an.get(f"{PATH}/{item.code}").json()["can_review"] is True
    frozen(at("00:00", 31))
    assert an.get(f"{PATH}/{item.code}").json()["can_review"] is False
    frozen(at("10:00"))
    db.add(
        Review(
            doctor_id=doctor.id,
            appointment_id=item.id,
            account_id=an.account.id,
            rating=5,
            criteria={"chuyen_mon": 5, "thai_do": 5, "giai_thich": 5, "thoi_gian_cho": 4},
            comment="Tốt",
            author_label="N.V.A",
            visit_date=TODAY,
            status="pending",
            created_at=NOW,
        )
    )
    db.commit()
    body = an.get(f"{PATH}/{item.code}").json()
    assert (body["can_review"], body["review"]["rating"]) == (False, 5)


def test_timeline_of_new_appointment(an, booked):
    timeline = {item["key"]: item for item in booked(an, at("09:00", 3 + 1))["timeline"]}
    assert timeline["created"]["state"] == "done"
    assert timeline["email_sent"]["state"] == "current"
    assert timeline["remind_24h"] == {
        "key": "remind_24h",
        "state": "upcoming",
        "at": "2026-12-27T09:00:00+07:00",
    }
    assert timeline["completed"]["state"] == "upcoming"


def test_timeline_skips_reminder_booked_too_late(an, booked):
    timeline = {item["key"]: item["state"] for item in booked(an, at("16:00"))["timeline"]}
    assert (timeline["remind_24h"], timeline["remind_2h"]) == ("skipped", "upcoming")


# --- Hủy ---------------------------------------------------------------------


def test_cancel_boundary_four_hours(an, db, doctor, frozen):
    code = book(db, an.patient, doctor, NINE).code
    frozen(NINE - timedelta(hours=4) + timedelta(seconds=1))
    assert_error(cancel(an, code), "TOO_LATE", min_hours=4)
    assert an.get(f"{PATH}/{code}").json()["blocked_reason"] == "TOO_LATE"
    frozen(NINE - timedelta(hours=4))
    assert cancel(an, code).status_code == 200


def test_cancel_frees_slot_and_is_idempotent(an, binh, booked, hold, db):
    code = booked(an, NINE)["code"]
    first = cancel(an, code, reason="Bận việc")
    assert (first.json()["status"], first.json()["cancel_reason"]) == ("cancelled", "Bận việc")
    again = cancel(an, code, reason="Lý do khác")
    assert (again.status_code, again.json()) == (200, first.json())
    assert [item["key"] for item in first.json()["timeline"]] == ["created", "cancelled"]
    assert db.scalar(select(func.count()).where(Outbox.kind == "booking_cancelled")) == 1
    assert hold(binh, NINE).status_code == 201


@pytest.mark.parametrize("status", ["checked_in", "in_progress", "completed", "no_show"])
def test_cancel_and_reschedule_wrong_state(an, db, doctor, hold, status):
    code = book(db, an.patient, doctor, NINE, status=status).code
    assert_error(cancel(an, code), "INVALID_STATE", status=status)
    assert_error(
        hold(an, at("10:00", 1), for_appointment_code=code), "INVALID_STATE", status=status
    )


# --- Đổi ---------------------------------------------------------------------


def test_reschedule_keeps_code_and_fee_and_frees_old_slot(an, binh, booked, hold, db, doctor):
    code = booked(an, NINE)["code"]
    doctor.fee = 999_000
    db.commit()
    held = hold(an, at("14:00", 2), for_appointment_code=code)
    assert (held.status_code, held.json()["for_appointment_code"]) == (201, code)
    assert held.json()["fee"] == 300_000
    moved = reschedule(an, code, held.json()["hold_id"])
    body = moved.json()
    assert (moved.status_code, body["code"], body["fee"]) == (200, code, 300_000)
    assert (body["starts_at"], body["reschedule_count"]) == ("2026-12-26T14:00:00+07:00", 1)
    # Gửi lại cùng giữ chỗ không đổi lần nữa.
    again = reschedule(an, code, held.json()["hold_id"])
    assert (again.status_code, again.json()["reschedule_count"]) == (200, 1)
    assert hold(binh, NINE).status_code == 201
    assert_error(hold(binh, at("14:00", 2), replace=True), "SLOT_TAKEN")
    assert db.scalar(select(func.count()).where(Outbox.kind == "booking_rescheduled")) == 1


def test_reschedule_twice_then_rejected(an, booked, hold):
    code = booked(an, NINE)["code"]
    for index in (1, 2):
        held = hold(an, at("14:00", 3 * index - 1), for_appointment_code=code)
        assert reschedule(an, code, held.json()["hold_id"]).status_code == 200
    assert_error(hold(an, at("15:00", 1), for_appointment_code=code), "MAX_RESCHEDULES", limit=2)
    body = an.get(f"{PATH}/{code}").json()
    assert (body["can_cancel"], body["can_reschedule"], body["blocked_reason"]) == (
        True,
        False,
        "MAX_RESCHEDULES",
    )


def test_reschedule_boundary_four_hours(an, db, doctor, hold, frozen):
    code = book(db, an.patient, doctor, NINE).code
    frozen(NINE - timedelta(hours=4) + timedelta(seconds=1))
    assert_error(hold(an, at("14:00", 2), for_appointment_code=code), "TOO_LATE")
    frozen(NINE - timedelta(hours=4))
    held = hold(an, at("14:00", 2), for_appointment_code=code)
    assert reschedule(an, code, held.json()["hold_id"]).status_code == 200


def snapshot(db, code):
    db.expire_all()
    item = db.scalars(select(Appointment).where(Appointment.code == code)).one()
    claim = db.scalars(select(SlotClaim).where(SlotClaim.appointment_id == item.id)).one()
    return item.starts_at, item.reschedule_count, item.updated_at, claim.starts_at


def test_failed_reschedule_leaves_the_appointment_untouched(
    an, db, doctor, hold, make_doctor, frozen
):
    code = book(db, an.patient, doctor, NINE).code
    before = snapshot(db, code)
    held = hold(an, at("14:00", 2), for_appointment_code=code).json()

    other = make_doctor("nguyen-lan", name="Nguyễn Lan")
    busy = book(db, an.patient, other, at("14:00", 2))
    assert_error(reschedule(an, code, held["hold_id"]), "PATIENT_BUSY", code=busy.code)
    assert snapshot(db, code) == before

    frozen(NOW + timedelta(minutes=10))
    assert_error(reschedule(an, code, held["hold_id"]), "HOLD_EXPIRED")
    assert_error(reschedule(an, code, "khong-co"), "HOLD_EXPIRED")
    assert snapshot(db, code) == before


def test_reschedule_needs_its_own_hold(an, binh, db, doctor, hold):
    code = book(db, an.patient, doctor, NINE).code
    plain = hold(an, at("14:00", 2)).json()
    assert_error(reschedule(an, code, plain["hold_id"]), "VALIDATION_ERROR")
    foreign = hold(binh, at("15:00", 2)).json()
    assert_error(reschedule(an, code, foreign["hold_id"]), "NOT_FOUND")


def test_reschedule_hold_rules(an, binh, db, doctor, hold, confirm, make_doctor):
    make_doctor("nguyen-lan", name="Nguyễn Lan")
    code = book(db, an.patient, doctor, NINE).code
    for index in range(2):
        book(db, an.patient, doctor, at("08:00", 4 + index))
    # Đang đủ 3 lịch vẫn đổi được, vì đổi lịch không thêm lịch mới.
    held = hold(an, at("14:00", 2), for_appointment_code=code)
    assert held.status_code == 201
    assert_error(confirm(an, held.json()["hold_id"]), "VALIDATION_ERROR")
    assert_error(
        hold(an, at("14:15", 2), for_appointment_code=code, doctor_id="nguyen-lan"),
        "VALIDATION_ERROR",
    )
    assert_error(hold(binh, at("14:15", 2), for_appointment_code=code), "NOT_FOUND")


def test_cancel_drops_the_pending_reschedule_hold(an, binh, db, doctor, hold):
    code = book(db, an.patient, doctor, NINE).code
    hold(an, at("14:00", 2), for_appointment_code=code)
    assert cancel(an, code).status_code == 200
    assert hold(binh, at("14:00", 2)).status_code == 201
