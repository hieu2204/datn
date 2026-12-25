"""Giữ chỗ qua API."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.core import settings_store
from app.models import SlotClaim
from tests.g2.helpers import NOW, assert_error, at, book

NINE = at("09:00")


def test_hold_returns_ten_minutes(an, hold):
    response = hold(an, NINE)
    body = response.json()
    assert response.status_code == 201
    assert body["starts_at"] == "2026-12-24T09:00:00+07:00"
    assert body["expires_at"] == "2026-12-24T07:50:00+07:00"
    assert body["server_now"] == "2026-12-24T07:40:00+07:00"
    assert (body["fee"], body["doctor"]["department"]["id"]) == (300_000, "tim-mach")
    current = an.get("/api/v1/holds/current").json()
    assert current["hold"] == body


def test_hold_length_follows_settings(an, hold, db):
    settings_store.set_value(db, "booking.hold_minutes", 5)
    db.commit()
    assert hold(an, NINE).json()["expires_at"] == "2026-12-24T07:45:00+07:00"


def test_same_slot_again_returns_old_hold_without_extending(an, hold, frozen):
    first = hold(an, NINE).json()
    frozen(NOW + timedelta(minutes=9))
    again = hold(an, NINE)
    assert again.status_code == 200
    assert again.json()["hold_id"] == first["hold_id"]
    assert again.json()["expires_at"] == first["expires_at"]


def test_other_person_gets_slot_taken_with_nearest_suggestions(an, binh, hold):
    hold(an, NINE)
    body = assert_error(hold(binh, NINE), "SLOT_TAKEN")
    assert [item["time"] for item in body["details"]["suggestions"]] == ["08:45", "09:15", "08:30"]


def test_hold_expires_exactly_at_expires_at(an, binh, hold, frozen):
    hold(an, NINE)
    frozen(NOW + timedelta(minutes=10, seconds=-1))
    assert_error(hold(binh, NINE), "SLOT_TAKEN")
    frozen(NOW + timedelta(minutes=10))
    # Không có worker nào chạy trong test: người khác vẫn lấy được ngay.
    assert hold(binh, NINE).status_code == 201
    assert an.get("/api/v1/holds/current").json()["hold"] is None


def test_second_slot_needs_replace(an, binh, hold, db):
    first = hold(an, NINE).json()
    body = assert_error(hold(an, at("10:00")), "HOLD_EXISTS")
    assert body["details"]["hold"]["hold_id"] == first["hold_id"]
    moved = hold(an, at("10:00"), replace=True)
    assert moved.status_code == 201
    assert moved.json()["hold_id"] != first["hold_id"]
    assert hold(binh, NINE).status_code == 201
    assert db.scalar(select(func.count()).select_from(SlotClaim)) == 2


def test_failed_replace_keeps_the_old_hold(an, binh, hold):
    first = hold(an, NINE).json()
    hold(binh, at("09:15"))
    body = assert_error(hold(an, at("09:15"), replace=True), "SLOT_TAKEN")
    assert "09:00" not in [item["time"] for item in body["details"]["suggestions"]]
    assert an.get("/api/v1/holds/current").json()["hold"]["hold_id"] == first["hold_id"]


@pytest.mark.parametrize(
    ("starts_at", "status"),
    [
        (at("07:30"), "past"),
        (at("12:00", 1), "no_shift"),
        (at("09:07", 1), "no_shift"),
        (at("09:00", 1, seconds=1), "no_shift"),
        (at("17:00", 1), "no_shift"),
        (at("09:00", 3), "no_shift"),
        (at("09:00", 31), "out_of_range"),
    ],
)
def test_unavailable_slots(an, hold, starts_at, status):
    assert_error(hold(an, starts_at), "SLOT_UNAVAILABLE", day_status=status)


def test_book_ahead_day_30_accepted(an, hold):
    assert hold(an, at("09:00", 30)).status_code == 201


def test_slot_starting_now_rejected_one_second_before_accepted(an, hold, frozen):
    frozen(NINE)
    assert_error(hold(an, NINE), "SLOT_UNAVAILABLE", day_status="past")
    frozen(NINE - timedelta(seconds=1))
    assert hold(an, NINE).status_code == 201


def test_unknown_doctor(an, hold):
    assert_error(hold(an, NINE, doctor_id="khong-co"), "NOT_FOUND")


def test_locked_account(an, hold, db):
    an.account.booking_locked_until = NOW + timedelta(seconds=1)
    db.commit()
    assert_error(hold(an, NINE), "ACCOUNT_LOCKED", locked_until="2026-12-24T07:40:01+07:00")
    an.account.booking_locked_until = NOW
    db.commit()
    assert hold(an, NINE).status_code == 201


def test_three_upcoming_limit_includes_family_but_not_other_statuses(
    an, hold, db, doctor, make_patient
):
    mother = make_patient(an.account, full_name="Trần Thị Hoa")
    book(db, an.patient, doctor, at("09:00", 1))
    book(db, mother, doctor, at("09:15", 1))
    book(db, mother, doctor, at("09:30", 1), status="cancelled")
    book(db, mother, doctor, at("07:00"))  # đã qua giờ, không còn là sắp tới
    assert hold(an, NINE).status_code == 201
    book(db, an.patient, doctor, at("10:00", 1))
    assert_error(hold(an, at("10:15"), replace=True), "LIMIT_UPCOMING", limit=3)


def test_delete_hold(an, binh, hold):
    hold_id = hold(an, NINE).json()["hold_id"]
    assert_error(binh.delete(f"/api/v1/holds/{hold_id}"), "NOT_FOUND")
    assert an.delete(f"/api/v1/holds/{hold_id}").status_code == 204
    assert an.delete(f"/api/v1/holds/{hold_id}").status_code == 204
    assert hold(binh, NINE).status_code == 201


def test_delete_does_not_touch_a_confirmed_slot(an, binh, hold, confirm):
    hold_id = hold(an, NINE).json()["hold_id"]
    assert confirm(an, hold_id).status_code == 201
    assert an.delete(f"/api/v1/holds/{hold_id}").status_code == 204
    assert_error(hold(binh, NINE), "SLOT_TAKEN")


def test_rate_limit_ten_holds(an, hold, rate_limit_on):
    codes = [hold(an, NINE).status_code for _ in range(11)]
    assert codes == [201] + [200] * 9 + [429]


def test_suggestions_reach_other_days_when_the_day_is_full(an, binh, hold, db, make_doctor):
    # Chỉ có ca sáng thứ Năm và thứ Sáu; hôm nay còn đúng 11:00 và 11:15.
    make_doctor("bs-it-ca", shifts=[(4, "morning"), (5, "morning")])
    for index in range(13):
        moment = at("07:45") + timedelta(minutes=15 * index)
        db.add(
            SlotClaim(doctor_id="bs-it-ca", starts_at=moment, hold_id=f"h{index}", created_at=NOW)
        )
    db.commit()
    assert hold(an, at("11:00"), doctor_id="bs-it-ca").status_code == 201
    body = assert_error(hold(binh, at("11:00"), doctor_id="bs-it-ca"), "SLOT_TAKEN")
    assert [item["starts_at"] for item in body["details"]["suggestions"]] == [
        "2026-12-24T11:15:00+07:00",
        "2026-12-25T07:00:00+07:00",
        "2026-12-25T07:15:00+07:00",
    ]
