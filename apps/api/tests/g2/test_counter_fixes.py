"""Ca bỏ quên, sửa hồ sơ tại quầy, đánh vắng nhầm, duyệt nối hồ sơ, báo giờ sớm."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.enums import AppointmentStatus
from app.models import AuditLog, Notification
from tests.g2.helpers import NOW, assert_error, at, book

STAFF = "/api/v1/staff"
REASON = {"reason": "Người bệnh đã đến đúng giờ"}


@pytest.fixture
def desk(login):
    return login("receptionist")


@pytest.fixture
def admin(login):
    return login("admin")


@pytest.fixture
def minh(login, make_account, doctor):
    return login(make_account("doctor", doctor_id=doctor.id))


@pytest.fixture
def walk_in(make_patient):
    return make_patient(None, full_name="Người Tại Quầy")


@pytest.fixture
def visit(db, an, doctor):
    def make(status, when, patient=None, **fields):
        return book(db, patient or an.patient, doctor, when, status=status, **fields)

    return make


def codes(rows):
    return [row["code"] for row in rows]


def test_doctor_can_finish_a_visit_left_open_yesterday(minh, desk, visit):
    old = visit(AppointmentStatus.in_progress, at("09:00", -1))
    page = minh.get(f"{STAFF}/appointments").json()
    assert page["items"] == [] and codes(page["unfinished"]) == [old.code]
    assert desk.get(f"{STAFF}/appointments").json()["unfinished"] == []
    done = minh.post(f"{STAFF}/appointments/{old.code}/complete", json={"doctor_note": ""})
    assert done.status_code == 200, done.json()
    assert minh.get(f"{STAFF}/appointments").json()["unfinished"] == []
    assert codes([row["appointment"] for row in desk.get(f"{STAFF}/payments").json()["items"]]) == [
        old.code
    ]


def test_counter_profile_can_be_corrected(db, desk, an, walk_in):
    url = f"{STAFF}/patients/{walk_in.id}"
    body = {"full_name": "Tên Đúng", "phone": "0911 222 333", "bhyt_number": "DN4010123456721"}
    shown = desk.patch(url, json=body).json()
    assert (shown["full_name"], shown["phone_masked"], shown["bhyt_masked"], shown["can_edit"]) == (
        "Tên Đúng",
        "09xx xxx 333",
        "DN40xxxxxxxxx21",
        True,
    )
    assert desk.patch(url, json={"bhyt_number": None}).json()["bhyt_masked"] is None
    log = db.scalars(select(AuditLog).where(AuditLog.action == "update_patient")).first()
    assert "Tên Đúng" not in str(log.detail)
    assert_error(desk.patch(url, json={"dob": "2027-01-01"}), "VALIDATION_ERROR")
    assert_error(desk.patch(url, json={"phone": None}), "VALIDATION_ERROR")
    own = desk.patch(f"{STAFF}/patients/{an.patient.id}", json={"full_name": "Đổi Tên"})
    assert_error(own, "INVALID_STATE")


def test_same_day_no_show_goes_back_to_the_queue(desk, visit):
    item = visit(AppointmentStatus.no_show, at("07:00"))
    url = f"{STAFF}/appointments/{item.code}"
    assert desk.get(url).json()["allowed_actions"] == ["restore_arrival", "excuse_no_show"]
    arrived = desk.post(f"{url}/arrived", json=REASON).json()
    assert (arrived["status"], arrived["allowed_actions"]) == ("checked_in", ["start", "cancel"])


def test_excusing_an_old_no_show_lifts_the_lock(db, desk, an, visit):
    items = [visit(AppointmentStatus.no_show, at("09:00", -day)) for day in (1, 2, 3)]
    an.account.booking_locked_until = NOW + timedelta(days=29)
    db.commit()
    url = f"{STAFF}/appointments/{items[0].code}"
    assert_error(desk.post(f"{url}/arrived", json=REASON), "CHECKIN_WRONG_DAY")
    excused = desk.post(f"{url}/excuse-no-show", json=REASON).json()
    assert (excused["status"], excused["no_show_excused"], excused["allowed_actions"]) == (
        "no_show",
        True,
        [],
    )
    db.refresh(an.account)
    assert an.account.booking_locked_until is None
    assert db.scalars(select(Notification.kind)).all() == ["booking_unlocked"]


def test_arrived_but_never_seen_leaves_the_upcoming_tab(desk, an, visit):
    item = visit(AppointmentStatus.checked_in, at("09:00", -1))
    page = an.get("/api/v1/appointments").json()
    assert page["items"] == [] and page["counts"]["upcoming"] == 0
    closed = an.get("/api/v1/appointments?tab=cancelled").json()
    assert codes(closed["items"]) == [item.code] and closed["counts"]["cancelled"] == 1
    assert codes(desk.get(f"{STAFF}/attention").json()["items"]) == [item.code]


def test_link_waits_for_the_admin(db, desk, admin, an, visit, walk_in):
    item = visit(AppointmentStatus.completed, at("07:00"), patient=walk_in, completed_at=NOW)
    url = f"{STAFF}/patients/{walk_in.id}/link"
    sent = desk.post(url, json={"email": an.account.email}).json()
    assert not sent["has_account"]
    assert sent["pending_link"]["account_name"] == an.account.full_name
    assert_error(desk.post(url, json={"email": an.account.email}), "VALIDATION_ERROR")
    assert_error(an.get(f"/api/v1/appointments/{item.code}"), "NOT_FOUND")
    assert db.scalars(select(Notification)).all() == []

    (row,) = admin.get("/api/v1/admin/link-requests").json()["items"]
    approve = f"/api/v1/admin/link-requests/{row['id']}/approve"
    assert_error(desk.post(approve), "FORBIDDEN")
    assert admin.post(approve).json()["status"] == "approved"
    assert_error(admin.post(approve), "INVALID_STATE")
    assert an.get(f"/api/v1/appointments/{item.code}").status_code == 200
    db.rollback()
    assert db.scalars(select(Notification.kind)).all() == ["profile_linked"]


def test_rejected_link_changes_nothing(desk, admin, an, walk_in):
    url = f"{STAFF}/patients/{walk_in.id}/link"
    desk.post(url, json={"email": an.account.email})
    (row,) = admin.get("/api/v1/admin/link-requests").json()["items"]
    reject = f"/api/v1/admin/link-requests/{row['id']}/reject"
    assert admin.post(reject, json={"reason": "Sai email"}).json()["status"] == "rejected"
    shown = desk.get(f"{STAFF}/patients/{walk_in.id}").json()
    assert not shown["has_account"] and shown["pending_link"] is None
    assert desk.post(url, json={"email": an.account.email}).status_code == 200


def test_earlier_slot_cannot_be_enabled_once_the_visit_is_fixed(an, visit):
    item = visit(AppointmentStatus.confirmed, at("09:00", 5), reschedule_count=2)
    url = f"/api/v1/appointments/{item.code}/notify-earlier"
    assert_error(an.put(url, json={"enabled": True}), "MAX_RESCHEDULES")
    assert an.put(url, json={"enabled": False}).status_code == 200
    late = visit(AppointmentStatus.confirmed, at("09:00"))
    url = f"/api/v1/appointments/{late.code}/notify-earlier"
    assert_error(an.put(url, json={"enabled": True}), "TOO_LATE")
