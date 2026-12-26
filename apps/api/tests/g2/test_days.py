"""Ngày và ô giờ trống."""

from datetime import timedelta
from uuid import uuid4

from sqlalchemy import event

from app.core.db import engine
from app.enums import LeaveSession
from app.models import DoctorLeave, Holiday, SlotClaim
from app.services import booking
from tests.g2.helpers import NOW, TODAY, at, book


def day(db, doctor, offset, **kwargs):
    target = TODAY + timedelta(days=offset)
    return booking.list_days(db, doctor.id, target, target, **kwargs)[0]


def leave(db, doctor, offset, session):
    db.add(
        DoctorLeave(
            doctor_id=doctor.id,
            date=TODAY + timedelta(days=offset),
            session=LeaveSession(session),
            reason="Họp",
            created_at=NOW,
        )
    )
    db.commit()


def claim(db, doctor, starts_at, account, expires_at):
    db.add(
        SlotClaim(
            doctor_id=doctor.id,
            starts_at=starts_at,
            hold_id=uuid4().hex,
            account_id=account.id,
            expires_at=expires_at,
            created_at=NOW,
        )
    )
    db.commit()


def test_grid_has_18_morning_and_16_afternoon_slots(db, doctor):
    tomorrow = day(db, doctor, 1)
    times = [slot.time for slot in tomorrow.slots]
    assert (times[0], times[17], times[18], times[-1]) == ("07:00", "11:15", "13:00", "16:45")
    assert len(times) == tomorrow.available_count == 34
    assert (tomorrow.status, tomorrow.weekday) == ("open", 5)


def test_day_statuses(db, doctor):
    db.add(Holiday(date=TODAY + timedelta(days=8), name="Tết Dương lịch"))
    leave(db, doctor, 5, "full")
    assert day(db, doctor, -1).status == "past"
    assert day(db, doctor, 3).status == "no_shift"  # Chủ nhật
    assert (day(db, doctor, 5).status, day(db, doctor, 5).note) == ("leave", "Bác sĩ nghỉ")
    assert (day(db, doctor, 8).status, day(db, doctor, 8).note) == ("holiday", "Tết Dương lịch")
    assert day(db, doctor, 30).status == "open"
    assert day(db, doctor, 31).status == "out_of_range"
    assert day(db, doctor, 31).slots == []


def test_half_day_leave_keeps_the_other_session(db, doctor):
    leave(db, doctor, 1, "morning")
    result = day(db, doctor, 1)
    assert result.status == "open"
    assert {slot.session for slot in result.slots} == {"afternoon"}
    assert result.note == "Bác sĩ nghỉ buổi sáng"


def test_two_half_leaves_close_the_day(db, doctor):
    leave(db, doctor, 1, "morning")
    leave(db, doctor, 1, "afternoon")
    assert day(db, doctor, 1).status == "leave"


def test_slot_starting_now_is_past(db, doctor, frozen):
    frozen(at("09:00"))
    slots = {slot.time: slot.status for slot in day(db, doctor, 0).slots}
    assert (slots["08:45"], slots["09:00"], slots["09:15"]) == ("past", "past", "available")


def test_day_without_future_slots_is_past(db, doctor, frozen):
    frozen(at("16:45"))
    assert day(db, doctor, 0).status == "past"


def test_booked_day_is_past_not_full_after_hours(db, doctor, an, frozen):
    book(db, an.patient, doctor, at("16:45"))
    frozen(at("16:30"))
    assert day(db, doctor, 0).status == "full"
    frozen(at("16:45"))
    today = day(db, doctor, 0)
    assert (today.status, today.note) == ("past", "Đã hết giờ khám")


def test_held_booked_and_expired_slots(db, doctor, an, binh):
    book(db, an.patient, doctor, at("09:00", 1))
    claim(db, doctor, at("09:15", 1), an.account, NOW + timedelta(seconds=1))
    claim(db, doctor, at("09:30", 1), binh.account, NOW)
    result = day(db, doctor, 1, account_id=an.account.id)
    slots = {slot.time: (slot.status, slot.held_by_me) for slot in result.slots}
    assert slots["09:00"] == ("booked", False)
    assert slots["09:15"] == ("held", True)
    assert slots["09:30"] == ("available", False)  # now == expires_at là đã hết hạn
    assert result.available_count == 32
    other = day(db, doctor, 1, account_id=binh.account.id)
    assert not any(slot.held_by_me for slot in other.slots)


def test_full_day(db, make_doctor, an, make_patient):
    busy = make_doctor("bs-kin", shifts=[(5, "morning")])
    for index in range(18):
        patient = make_patient(None, full_name=f"Người {index}")
        book(db, patient, busy, at("07:00", 1) + timedelta(minutes=15 * index))
    assert (day(db, busy, 1).status, day(db, busy, 1).available_count) == ("full", 0)


def test_inactive_doctor_has_no_slots(db, make_doctor):
    assert day(db, make_doctor("bs-nghi", active=False), 1).status == "no_shift"


def test_bulk_matches_single_and_uses_constant_queries(db, make_doctor, an):
    doctors = [make_doctor(f"bs-{index}") for index in range(12)]
    book(db, an.patient, doctors[3], at("10:00", 2))
    ids = [doctor.id for doctor in doctors]
    statements = []

    def count(*args):
        statements.append(args[2])

    last = TODAY + timedelta(days=6)
    event.listen(engine, "before_cursor_execute", count)
    try:
        booking.list_days_bulk(db, ids[:1], TODAY, last)
        single = len(statements)
        result = booking.list_days_bulk(db, ids, TODAY, last)
        assert len(statements) - single == single <= 6
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert list(result) == ids
    assert result["bs-3"] == booking.list_days(db, "bs-3", TODAY, last)
    assert result["bs-3"][2].available_count == 33
    assert booking.list_days_bulk(db, [], TODAY, last) == {}
