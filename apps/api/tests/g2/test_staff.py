"""Lễ tân, bác sĩ và vòng đời lịch hẹn."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import (
    Appointment,
    AppointmentEvent,
    AuditLog,
    Notification,
    Outbox,
    Patient,
    SlotClaim,
)
from tests.g2.helpers import NOW, TODAY, assert_error, at, book

STAFF = "/api/v1/staff"


@pytest.fixture
def reception(login):
    return login("receptionist")


@pytest.fixture
def minh(login, make_account, doctor):
    return login(make_account("doctor", doctor_id=doctor.id, email="bs.minh@antam.example"))


@pytest.fixture
def lan(login, make_account, make_doctor):
    make_doctor("nguyen-lan", name="Nguyễn Lan")
    return login(make_account("doctor", doctor_id="nguyen-lan", email="bs.lan@antam.example"))


def check_in(client, **body):
    return client.post(f"{STAFF}/check-in", json=body)


def start(client, code):
    return client.post(f"{STAFF}/appointments/{code}/start")


def note(client, code, text="Huyết áp 130/85"):
    return client.put(f"{STAFF}/appointments/{code}/note", json={"doctor_note": text})


def complete(client, code, text="Ổn định"):
    return client.post(f"{STAFF}/appointments/{code}/complete", json={"doctor_note": text})


# --- Vòng đời ----------------------------------------------------------------


def test_whole_visit(an, reception, minh, db, doctor):
    item = book(db, an.patient, doctor, at("09:00"), reason="Đau ngực")
    arrived = check_in(reception, code=item.code.lower())
    assert arrived.status_code == 200, arrived.json()
    assert (arrived.json()["status"], arrived.json()["allowed_actions"]) == (
        "checked_in",
        ["start", "cancel"],
    )
    assert arrived.json()["reason"] is None

    called = start(reception, item.code).json()
    assert (called["status"], called["allowed_actions"]) == ("in_progress", [])
    seen = minh.get(f"{STAFF}/appointments/{item.code}").json()
    assert (seen["reason"], seen["allowed_actions"]) == ("Đau ngực", ["note", "complete"])
    assert note(minh, item.code).json()["doctor_note"] == "Huyết áp 130/85"
    done = complete(minh, item.code).json()
    assert (done["status"], done["doctor_note"], done["allowed_actions"]) == (
        "completed",
        "Ổn định",
        [],
    )
    hidden = reception.get(f"{STAFF}/appointments/{item.code}").json()
    assert (hidden["reason"], hidden["doctor_note"]) == (None, None)
    patient_view = an.get(f"/api/v1/appointments/{item.code}").json()
    assert patient_view["can_review"] is True
    assert "doctor_note" not in patient_view
    invite = db.scalars(select(Notification).where(Notification.kind == "review_invite")).one()
    assert invite.link == f"/tai-khoan/lich-hen/{item.code}/danh-gia"


ACTIONS = {
    "check_in": lambda reception, minh, code: check_in(reception, code=code),
    "start": lambda reception, minh, code: start(reception, code),
    "start_by_doctor": lambda reception, minh, code: start(minh, code),
    "note": lambda reception, minh, code: note(minh, code),
    "complete": lambda reception, minh, code: complete(minh, code),
}
ALLOWED = {
    "check_in": "confirmed",
    "start": "checked_in",
    "start_by_doctor": "checked_in",
    "note": "in_progress",
    "complete": "in_progress",
}
STATUSES = ["confirmed", "checked_in", "in_progress", "completed", "cancelled", "no_show"]


@pytest.mark.parametrize("action", ACTIONS)
def test_transition_table(an, reception, minh, db, doctor, action):
    """Mỗi thao tác chỉ chạy từ đúng một trạng thái, năm trạng thái còn lại bị từ chối."""
    for index, status in enumerate(STATUSES):
        starts_at = at("09:00") + timedelta(minutes=15 * index)
        code = book(db, an.patient, doctor, starts_at, status=status).code
        response = ACTIONS[action](reception, minh, code)
        if status == ALLOWED[action]:
            assert response.status_code == 200, (status, response.json())
            # Dọn ca đang khám để không vướng DOCTOR_BUSY ở vòng sau.
            db.expire_all()
            row = db.scalars(select(Appointment).where(Appointment.code == code)).one()
            row.status = "completed"
            db.commit()
        else:
            assert_error(response, "INVALID_STATE", status=status)


def test_check_in_boundary_thirty_minutes(an, reception, db, doctor, frozen):
    code = book(db, an.patient, doctor, at("09:00")).code
    frozen(at("09:30", seconds=1))
    # Worker chưa quét nên lịch vẫn là confirmed, nhưng đã quá giờ.
    assert_error(
        check_in(reception, code=code),
        "CHECKIN_TOO_LATE",
        starts_at="2026-12-24T09:00:00+07:00",
    )
    listed = reception.get(f"{STAFF}/appointments").json()["items"][0]
    assert listed["allowed_actions"] == []
    frozen(at("09:30"))
    assert check_in(reception, code=code).status_code == 200


def test_check_in_day_boundary(an, reception, db, doctor, frozen):
    code = book(db, an.patient, doctor, at("09:00", 1)).code
    frozen(at("23:59", seconds=59))
    assert_error(check_in(reception, code=code), "CHECKIN_WRONG_DAY")
    frozen(at("00:00", 1))
    assert check_in(reception, code=code).status_code == 200


def test_check_in_by_qr(an, reception, db, doctor):
    item = book(db, an.patient, doctor, at("09:00"))
    assert_error(check_in(reception, qr_token="ANTAM:sai"), "NOT_FOUND")
    assert_error(check_in(reception, qr_token="ANTAM:"), "NOT_FOUND")
    assert_error(check_in(reception, qr_token="a", code="b"), "VALIDATION_ERROR")
    assert check_in(reception, qr_token=f"ANTAM:{item.qr_token}").status_code == 200


def test_doctor_busy(an, binh, reception, db, doctor):
    first = book(db, an.patient, doctor, at("08:00"), status="in_progress").code
    second = book(db, binh.patient, doctor, at("08:15"), status="checked_in").code
    assert_error(start(reception, second), "DOCTOR_BUSY", code=first)


def test_doctor_sees_only_own_appointments(an, lan, minh, db, doctor):
    code = book(db, an.patient, doctor, at("09:00"), status="checked_in").code
    assert_error(lan.get(f"{STAFF}/appointments/{code}"), "NOT_FOUND")
    for response in (start(lan, code), note(lan, code), complete(lan, code)):
        assert_error(response, "NOT_FOUND")
    listed = lan.get(f"{STAFF}/appointments", params={"doctor_id": doctor.id}).json()
    assert (listed["items"], listed["stats"]["total"]) == ([], 0)
    assert minh.get(f"{STAFF}/appointments").json()["total"] == 1


# --- Danh sách, tìm kiếm -----------------------------------------------------


def test_day_list_and_stats(an, reception, db, doctor):
    book(db, an.patient, doctor, at("09:00"), channel="ai_chat")
    book(db, an.patient, doctor, at("09:15"), channel="counter", status="checked_in")
    book(db, an.patient, doctor, at("09:30"), status="cancelled")
    book(db, an.patient, doctor, at("00:00", 1))
    page = reception.get(f"{STAFF}/appointments").json()
    assert (page["date"], page["total"], len(page["items"])) == ("2026-12-24", 3, 3)
    stats = page["stats"]
    assert (stats["total"], stats["confirmed"], stats["cancelled"]) == (2, 1, 1)
    assert stats["by_channel"] == {"web": 0, "ai_chat": 1, "counter": 1}
    only = reception.get(f"{STAFF}/appointments", params={"status": "checked_in"}).json()
    assert (only["total"], only["stats"]["total"]) == (1, 2)


def test_search_by_code_phone_and_unaccented_name(login, reception, db, doctor, make_patient):
    owner = login("patient").account
    hoa = make_patient(owner, full_name="TRẦN Thị Đào", phone=None)
    owner.phone = "0987000111"
    lam = make_patient(None, full_name="Vũ Đình Lâm", phone="0900000501")
    later = book(db, hoa, doctor, at("10:00"), code="BK-20261224-0007")
    book(db, hoa, doctor, at("10:00", -7), code="BK-20261217-0003")
    book(db, lam, doctor, at("11:00"), code="BK-20261224-0008")

    def codes(q):
        response = reception.post(f"{STAFF}/appointments/search", json={"q": q})
        return [item["code"] for item in response.json()["items"]]

    assert codes("bk-20261224-0007") == ["BK-20261224-0007"]
    assert codes("tran thi dao") == [later.code, "BK-20261217-0003"]
    assert codes("Đào") == [later.code, "BK-20261217-0003"]
    assert codes("0900 000 501") == ["BK-20261224-0008"]
    assert len(codes("+84987000111")) == 2
    assert codes("%") == codes("_") == codes("501") == []


def test_patient_search_and_detail_are_audited(an, reception, db, doctor, make_patient):
    guest = make_patient(None, full_name="Đặng Thị Nga", phone="0900000502")
    make_patient(None, full_name="Đặng Đã Xóa", deleted_at=NOW)
    book(db, guest, doctor, at("10:00"))
    items = reception.post(f"{STAFF}/patients/search", json={"q": "dang"}).json()["items"]
    assert len(items) == 1
    assert (items[0]["has_account"], items[0]["upcoming_count"]) == (False, 1)
    assert items[0]["phone_masked"] == "09xx xxx 502"
    detail = reception.get(f"{STAFF}/patients/{guest.id}").json()
    assert len(detail["appointments"]) == 1
    actions = db.execute(select(AuditLog.action, AuditLog.entity_id)).all()
    assert sorted(actions) == [("search_patient", guest.id), ("view_patient", guest.id)]
    assert_error(reception.get(f"{STAFF}/patients/khong-co"), "NOT_FOUND")


# --- Đặt hộ ------------------------------------------------------------------


@pytest.fixture
def counter(reception, doctor):
    def call(starts_at, **fields):
        body = {"doctor_id": doctor.id, "starts_at": starts_at.isoformat(), "use_bhyt": False}
        return reception.post(f"{STAFF}/appointments", json=body | fields)

    return call


NEW_PATIENT = {
    "full_name": "Lý Văn Sáng",
    "dob": "1976-08-27",
    "gender": "male",
    "phone": "0900 000 507",
    "bhyt_number": "HT3010123456759",
}


def test_counter_booking_for_new_patient(counter, db):
    response = counter(at("09:00"), new_patient=NEW_PATIENT, reason="Tái khám")
    body = response.json()
    assert response.status_code == 201
    assert (body["code"], body["channel"]) == ("BK-20261224-0001", "counter")
    assert (body["reason"], body["allowed_actions"]) == (
        None,
        ["check_in", "cancel", "reschedule"],
    )
    patient = db.scalars(select(Patient)).one()
    assert (patient.phone, patient.bhyt_masked) == ("0900000507", "HT30xxxxxxxxx59")
    assert db.scalars(select(SlotClaim)).one().expires_at is None
    assert db.scalars(select(Outbox)).all() == []


def test_counter_booking_ignores_patient_limits_but_is_counted(an, hold, counter, db, doctor):
    an.account.booking_locked_until = NOW + timedelta(days=1)
    db.commit()
    for index in range(3):
        starts_at = at("09:00", 1) + timedelta(minutes=15 * index)
        assert counter(starts_at, patient_id=an.patient.id).status_code == 201
    assert counter(at("11:00", 1), patient_id=an.patient.id).status_code == 201
    an.account.booking_locked_until = None
    db.commit()
    assert_error(hold(an, at("13:00", 1)), "LIMIT_UPCOMING")
    assert len(db.scalars(select(Outbox)).all()) == 4


def test_counter_booking_conflicts(an, binh, hold, counter, frozen):
    hold(an, at("09:00"))
    assert_error(counter(at("09:00"), patient_id=binh.patient.id), "SLOT_TAKEN")
    assert counter(at("09:15"), patient_id=binh.patient.id).status_code == 201
    assert_error(counter(at("12:00"), patient_id=binh.patient.id), "SLOT_UNAVAILABLE")
    assert_error(counter(at("10:00"), patient_id="khong-co"), "NOT_FOUND")
    assert_error(counter(at("10:00")), "VALIDATION_ERROR")
    frozen(NOW + timedelta(minutes=10))
    assert counter(at("09:00"), patient_id=an.patient.id).status_code == 201


def test_counter_booking_patient_busy_rolls_back_new_claim(an, reception, db, doctor, make_doctor):
    other = make_doctor("nguyen-lan", name="Nguyễn Lan")
    code = book(db, an.patient, doctor, at("09:00")).code
    body = {
        "doctor_id": other.id,
        "starts_at": at("09:00").isoformat(),
        "patient_id": an.patient.id,
        "use_bhyt": False,
    }
    assert_error(reception.post(f"{STAFF}/appointments", json=body), "PATIENT_BUSY", code=code)
    assert db.scalars(select(SlotClaim).where(SlotClaim.doctor_id == other.id)).all() == []


# --- Hàng đợi, lịch bác sĩ, lịch tuần ----------------------------------------


def test_queue_order(an, binh, reception, db, doctor, make_doctor):
    idle = make_doctor("nguyen-lan", name="Nguyễn Lan")
    waiting = {"status": "checked_in"}
    book(db, an.patient, doctor, at("08:30"), checked_in_at=at("07:10"), code="B", **waiting)
    book(db, binh.patient, doctor, at("08:15"), checked_in_at=at("07:35"), code="A", **waiting)
    book(db, an.patient, doctor, at("07:45"), status="in_progress", code="C")
    book(db, an.patient, doctor, at("09:30"), code="D")
    book(db, an.patient, doctor, at("09:30", 1), code="E")
    queue = reception.get(f"{STAFF}/queue").json()["items"]
    assert len(queue) == 1
    assert queue[0]["current"]["code"] == "C"
    assert [item["code"] for item in queue[0]["waiting"]] == ["A", "B"]
    assert queue[0]["remaining_confirmed"] == 1
    empty = reception.get(f"{STAFF}/queue", params={"doctor_id": idle.id}).json()["items"]
    assert (empty[0]["current"], empty[0]["waiting"]) == (None, [])


def test_doctors_schedule(an, reception, db, doctor, make_doctor):
    make_doctor("bs-nghi", active=False)
    book(db, an.patient, doctor, at("09:00"))
    book(db, an.patient, doctor, at("09:15"), status="cancelled")
    body = reception.get(f"{STAFF}/doctors-schedule").json()
    assert body["date"] == TODAY.isoformat()
    assert [(item["doctor"]["id"], item["booked_count"]) for item in body["items"]] == [
        ("le-minh", 1)
    ]
    assert body["items"][0]["day"]["status"] == "open"
    empty = reception.get(f"{STAFF}/doctors-schedule", params={"department_id": "x"}).json()
    assert empty["items"] == []


def test_my_week(an, minh, db, doctor):
    book(db, an.patient, doctor, at("09:00"))
    book(db, an.patient, doctor, at("09:15"), status="cancelled")
    body = minh.get(f"{STAFF}/my-week").json()
    assert (body["from"], body["to"]) == ("2026-12-21", "2026-12-27")
    assert [len(day["appointments"]) for day in body["days"]] == [0, 0, 0, 1, 0, 0, 0]
    assert [day["status"] for day in body["days"]] == [
        "past",
        "past",
        "past",
        "open",
        "open",
        "open",
        "no_shift",
    ]
    moved = minh.get(f"{STAFF}/my-week", params={"from": "2026-12-28"}).json()
    assert moved["to"] == "2027-01-03"


# --- Hủy hộ ------------------------------------------------------------------


def cancel(client, code, reason="Bác sĩ nghỉ đột xuất"):
    return client.post(f"{STAFF}/appointments/{code}/cancel", json={"reason": reason})


def test_reception_cancels_inside_four_hours(an, reception, minh, db, doctor):
    item = book(db, an.patient, doctor, at("08:30"))
    assert item.code in [
        row["code"]
        for row in reception.get(f"{STAFF}/appointments").json()["items"]
        if "cancel" in row["allowed_actions"]
    ]
    assert_error(cancel(minh, item.code), "FORBIDDEN")
    assert_error(cancel(reception, item.code, ""), "VALIDATION_ERROR")
    first = cancel(reception, item.code)
    assert (first.status_code, first.json()["status"]) == (200, "cancelled"), first.json()
    assert cancel(reception, item.code).json()["status"] == "cancelled"
    db.rollback()
    assert db.scalars(select(SlotClaim)).all() == []
    assert [mail.kind for mail in db.scalars(select(Outbox))] == ["booking_cancelled"]
    seen = an.get(f"/api/v1/appointments/{item.code}").json()
    assert (seen["status"], seen["cancel_reason"]) == ("cancelled", "Bác sĩ nghỉ đột xuất")


def test_reception_cancels_a_patient_who_left_the_queue(an, reception, db, doctor):
    item = book(db, an.patient, doctor, at("09:00"))
    check_in(reception, code=item.code)
    assert cancel(reception, item.code, "Người bệnh bỏ về").json()["status"] == "cancelled"
    db.rollback()
    event = db.scalars(select(AppointmentEvent).where(AppointmentEvent.type == "cancelled")).one()
    assert event.from_status == "checked_in"
    assert db.scalars(select(SlotClaim)).all() == []
    later = book(db, an.patient, doctor, at("09:15"), status="in_progress")
    assert_error(cancel(reception, later.code), "INVALID_STATE", status="in_progress")
