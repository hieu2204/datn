"""Lịch cần xử lý khi bệnh viện đổi lịch làm việc, đổi hộ, số điện thoại, lượt khám, nhật ký xem."""

from datetime import timedelta
from functools import partial

import pytest
from sqlalchemy import select

from app import worker
from app.core import clock, settings_store
from app.models import (
    Appointment,
    AppointmentEvent,
    AuditLog,
    DoctorLeave,
    Holiday,
    Notification,
    Outbox,
    SlotClaim,
)
from tests.g2.helpers import NOW, TODAY, assert_error, at, book, together

API = "/api/v1"
STAFF = f"{API}/staff"
ADMIN = f"{API}/admin"
MINH = f"{ADMIN}/doctors/le-minh"
NINE = at("09:00", 1)
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


@pytest.fixture
def admin(login):
    return login("admin")


@pytest.fixture
def desk(login):
    return login("receptionist")


@pytest.fixture
def item(an, db, doctor):
    return book(db, an.patient, doctor, NINE, reason="Đau ngực kín")


def add_leave(admin, session="full", day=TOMORROW):
    body = {"date": day, "session": session, "reason": "Ốm nặng", "force": True}
    response = admin.post(f"{MINH}/leaves", json=body)
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def add_holiday(admin):
    response = admin.post(f"{ADMIN}/holidays", json={"date": TOMORROW, "name": "Nghỉ bù"})
    assert response.status_code == 201, response.json()


def shifts(*removed):
    every = [(day, part) for day in range(1, 7) for part in ("morning", "afternoon")]
    return {
        "shifts": [{"weekday": d, "session": p} for d, p in every if (d, p) not in removed],
        "force": True,
    }


def fresh(db, item):
    db.rollback()
    db.expire_all()
    return db.get(Appointment, item.id)


def reason_of(db, item):
    return fresh(db, item).needs_action_reason


def letters(db, kind="booking_affected"):
    db.rollback()
    return db.scalars(select(Outbox).where(Outbox.kind == kind)).all()


def notices(db, kind="booking_affected"):
    db.rollback()
    return db.scalars(select(Notification).where(Notification.kind == kind)).all()


def move(client, code, starts_at, reason="Người bệnh gọi xin đổi"):
    body = {"starts_at": starts_at.isoformat(), "reason": reason}
    return client.post(f"{STAFF}/appointments/{code}/reschedule", json=body)


# --- Đặt và gỡ dấu -----------------------------------------------------------


def ok(response):
    assert response.status_code < 300, response.json()


@pytest.mark.parametrize(
    ("reason", "break_it", "undo"),
    [
        ("doctor_leave", add_leave, lambda a, made: ok(a.delete(f"{MINH}/leaves/{made}"))),
        ("holiday", add_holiday, lambda a, _: ok(a.delete(f"{ADMIN}/holidays/{TOMORROW}"))),
        (
            "shift_removed",
            lambda a: ok(a.put(f"{MINH}/shifts", json=shifts((5, "morning")))),
            lambda a, _: ok(a.put(f"{MINH}/shifts", json=shifts())),
        ),
        (
            "doctor_inactive",
            lambda a: ok(a.patch(MINH, json={"active": False, "force": True})),
            lambda a, _: ok(a.patch(MINH, json={"active": True})),
        ),
    ],
)
def test_every_change_marks_tells_and_can_be_undone(
    an, admin, item, db, doctor, reason, break_it, undo
):
    other_day = book(db, an.patient, doctor, at("09:00", 4))  # thứ Hai
    made = break_it(admin)
    assert reason_of(db, item) == reason
    assert item.needs_action_at == NOW
    (letter,) = [mail for mail in letters(db) if mail.appointment_id == item.id]
    (notice,) = [row for row in notices(db) if item.code in row.body]
    assert letter.to_email == an.account.email
    for secret in ("Đau ngực kín", "Ốm nặng"):
        assert secret not in letter.html + letter.text + letter.subject + notice.body
    link = f"/tai-khoan/lich-hen/{item.code}"
    # Đổi lịch giữ nguyên bác sĩ, nên bác sĩ ngừng khám thì không mời chọn giờ khác.
    if reason == "doctor_inactive":
        assert reason_of(db, other_day) == reason
        assert "/doi-lich" not in letter.html and notice.link == link
        for text in (letter.text, notice.body):
            assert "bác sĩ khác" in text and "không mất phí" in text
        assert "đã ngừng nhận khám" in letter.text
    else:
        assert reason_of(db, other_day) is None
        assert f"{link}/doi-lich" in letter.html and notice.link == f"{link}/doi-lich"
    undo(admin, made)
    row = fresh(db, item)
    assert (row.needs_action_reason, row.needs_action_at) == (None, None)
    assert [n for n in notices(db, "booking_restored") if item.code in n.body]


def test_half_day_leave_only_marks_its_session(an, admin, db, doctor):
    morning = book(db, an.patient, doctor, NINE)
    afternoon = book(db, an.patient, doctor, at("14:00", 1))
    add_leave(admin, "afternoon")
    assert (reason_of(db, morning), reason_of(db, afternoon)) == (None, "doctor_leave")


def test_two_reasons_keep_the_mark_until_both_are_gone(admin, item, db):
    leave_id = add_leave(admin)
    add_holiday(admin)
    assert reason_of(db, item) == "doctor_leave"
    ok(admin.delete(f"{MINH}/leaves/{leave_id}"))
    assert reason_of(db, item) == "holiday"
    assert len(letters(db)) == len(notices(db)) == 1, "đổi lý do thì không báo lại"
    ok(admin.delete(f"{ADMIN}/holidays/{TOMORROW}"))
    assert reason_of(db, item) is None


def test_new_event_is_told_again(admin, item, db, frozen):
    ok(admin.delete(f"{MINH}/leaves/{add_leave(admin)}"))
    frozen(NOW + timedelta(minutes=1))
    add_leave(admin)
    assert len(letters(db)) == len(notices(db)) == 2


def test_refused_change_marks_nothing(admin, item, db):
    body = {"date": TOMORROW, "session": "full", "reason": "Bận"}
    assert_error(admin.post(f"{MINH}/leaves", json=body), "LEAVE_CONFLICT")
    assert reason_of(db, item) is None
    assert letters(db) == []


def test_patient_already_late_is_marked_and_stays_marked(an, admin, db, doctor, frozen):
    """Bác sĩ báo nghỉ lúc 09:10, người hẹn 09:00 vẫn đang chờ."""
    visit = book(db, an.patient, doctor, at("09:00"))
    frozen(at("09:10"))
    leave_id = add_leave(admin, day=TODAY.isoformat())
    assert reason_of(db, visit) == "doctor_leave"
    # Dọn ngày nghỉ cũ sau giờ khám không được biến người bệnh thành vắng mặt.
    frozen(at("16:00"))
    ok(admin.delete(f"{MINH}/leaves/{leave_id}"))
    worker.tick()
    row = fresh(db, visit)
    assert (row.status, row.needs_action_reason) == ("confirmed", "doctor_leave")


def test_booking_and_leave_at_once_never_leaves_an_unmarked_visit(an, admin, hold, confirm, db):
    """Hoặc đặt xong rồi được đặt dấu, hoặc không đặt được."""
    for index in range(8):
        day = 4 + index if index < 3 else 8 + index
        if at("09:00", day).isoweekday() == 7:
            continue
        held = hold(an, at("09:00", day), replace=True).json()
        body = {
            "date": (TODAY + timedelta(days=day)).isoformat(),
            "session": "full",
            "reason": "Bận",
            "force": True,
        }
        booked, left = together(
            [
                partial(confirm, an, held["hold_id"]),
                lambda b=body: admin.post(f"{MINH}/leaves", json=b),
            ]
        )
        assert left.status_code == 201, left.json()
        db.rollback()
        if booked.status_code == 201:
            query = select(Appointment).where(Appointment.code == booked.json()["code"])
            row = db.scalars(query).one()
            assert row.needs_action_reason == "doctor_leave", index
            ok(an.post(f"{API}/appointments/{row.code}/cancel", json={}))
        else:
            assert_error(booked, "SLOT_UNAVAILABLE")


# --- Worker ------------------------------------------------------------------


def test_marked_visit_is_never_no_show_nor_reminded(an, admin, item, db, frozen):
    add_leave(admin)
    for moment in (
        NINE - timedelta(hours=24),
        NINE - timedelta(hours=2),
        NINE + timedelta(hours=3),
    ):
        frozen(moment)
        worker.tick()
    assert fresh(db, item).status == "confirmed"
    assert letters(db, "remind_24h") == letters(db, "remind_2h") == notices(db, "no_show") == []


@pytest.mark.parametrize("kind", ["leave", "holiday"])
def test_worker_checks_the_calendar_even_without_a_mark(an, item, db, doctor, frozen, kind):
    if kind == "leave":
        row = DoctorLeave(
            doctor_id=doctor.id, date=NINE.date(), session="morning", reason="Ốm", created_at=NOW
        )
    else:
        row = Holiday(date=NINE.date(), name="Lễ")
    afternoon = book(db, an.patient, doctor, at("14:00", 1))
    db.add(row)
    db.commit()
    frozen(NINE - timedelta(hours=24))
    worker.tick()
    assert reason_of(db, item) == ("doctor_leave" if kind == "leave" else "holiday")
    assert len(letters(db)) == 1 and letters(db, "remind_24h") == []
    db.execute(Appointment.__table__.update().values(needs_action_reason=None))
    db.commit()
    frozen(at("15:00", 1))
    worker.tick()
    assert fresh(db, item).status == "confirmed"
    # Chỉ nghỉ buổi sáng thì lịch buổi chiều vẫn tính vắng như thường.
    assert fresh(db, afternoon).status == ("no_show" if kind == "leave" else "confirmed")


# --- Người bệnh đổi, hủy -----------------------------------------------------


def test_patient_moves_a_marked_visit_without_limits(an, admin, item, hold, db, frozen):
    item.reschedule_count = 2
    db.commit()
    frozen(NINE - timedelta(hours=1))
    path = f"{API}/appointments/{item.code}"
    before = an.get(path).json()
    assert (before["can_cancel"], before["blocked_reason"]) == (False, "TOO_LATE")
    add_leave(admin)
    seen = an.get(path).json()
    assert (seen["can_cancel"], seen["can_reschedule"], seen["blocked_reason"]) == (
        True,
        True,
        None,
    )
    assert seen["needs_action_reason"] == "doctor_leave"
    held = hold(an, at("09:00", 4), for_appointment_code=item.code)
    assert held.status_code == 201, held.json()
    moved = an.post(f"{path}/reschedule", json={"hold_id": held.json()["hold_id"]}).json()
    assert (moved["reschedule_count"], moved["needs_action_reason"]) == (2, None)
    # Hết dấu thì luật thường áp dụng lại.
    assert (moved["can_reschedule"], moved["blocked_reason"]) == (False, "MAX_RESCHEDULES")
    assert fresh(db, item).needs_action_at is None


def test_timeline_promises_no_reminder_for_a_marked_visit(an, admin, item):
    def reminders():
        steps = an.get(f"{API}/appointments/{item.code}").json()["timeline"]
        return {step["state"] for step in steps if step["key"].startswith("remind")}

    assert reminders() == {"current", "upcoming"}
    add_leave(admin)
    assert reminders() == {"skipped"}


def test_patient_cancels_a_marked_visit_late(an, admin, item, db, frozen):
    add_leave(admin)
    frozen(NINE + timedelta(hours=2))
    cancelled = an.post(f"{API}/appointments/{item.code}/cancel", json={}).json()
    assert (cancelled["status"], cancelled["needs_action_reason"]) == ("cancelled", None)


def test_visit_of_an_inactive_doctor_can_only_be_cancelled(an, admin, desk, item, hold):
    ok(admin.patch(MINH, json={"active": False, "force": True}))
    seen = an.get(f"{API}/appointments/{item.code}").json()
    assert (seen["can_cancel"], seen["can_reschedule"], seen["blocked_reason"]) == (
        True,
        False,
        "SLOT_UNAVAILABLE",
    )
    assert_error(hold(an, at("09:00", 4), for_appointment_code=item.code), "SLOT_UNAVAILABLE")
    (row,) = desk.get(f"{STAFF}/attention").json()["items"]
    assert row["allowed_actions"] == ["cancel"]


# --- Lễ tân ------------------------------------------------------------------


def test_attention_list(an, admin, desk, item, db, doctor, login, frozen):
    late = book(db, an.patient, doctor, at("08:00"))
    book(db, an.patient, doctor, at("08:15", 1), status="cancelled")
    book(db, an.patient, doctor, at("09:00", 4))
    add_leave(admin)
    add_leave(admin, day=TODAY.isoformat())
    # Quá giờ hẹn mà chưa ai gọi thì vẫn còn trong danh sách.
    frozen(at("11:00"))
    rows = desk.get(f"{STAFF}/attention").json()["items"]
    assert [(row["code"], row["needs_action_reason"]) for row in rows] == [
        (late.code, "doctor_leave"),
        (item.code, "doctor_leave"),
    ]
    assert [row["allowed_actions"] for row in rows] == [["cancel", "reschedule"]] * 2
    assert login("doctor").get(f"{STAFF}/attention").status_code == 403


def test_check_in_settles_a_marked_visit(an, admin, desk, db, doctor):
    visit = book(db, an.patient, doctor, at("09:00"))
    add_leave(admin, day=TODAY.isoformat())
    arrived = desk.post(f"{STAFF}/check-in", json={"code": visit.code}).json()
    assert (arrived["status"], arrived["needs_action_reason"]) == ("checked_in", None)
    assert desk.get(f"{STAFF}/attention").json()["items"] == []


def test_reception_moves_a_visit(an, desk, item, db, frozen):
    item.reschedule_count = 2
    db.commit()
    frozen(NINE - timedelta(minutes=30))
    target = at("14:00", 1)
    for starts_at in (target, at("14:15", 1), target):
        moved = move(desk, item.code, starts_at)
        assert moved.status_code == 200, moved.json()
    row = fresh(db, item)
    assert (row.starts_at, row.reschedule_count, row.status) == (target, 2, "confirmed")
    assert row.ends_at == target + timedelta(minutes=15)
    (claim,) = db.scalars(select(SlotClaim)).all()
    assert (claim.starts_at, claim.appointment_id, claim.expires_at) == (target, item.id, None)
    # Số lần đổi không tăng nhưng lần đổi nào người bệnh cũng phải được báo.
    assert len(letters(db, "booking_rescheduled")) == 3
    assert "Người bệnh gọi xin đổi" not in letters(db, "booking_rescheduled")[0].text

    again = move(desk, item.code, target)
    assert again.status_code == 200
    events = db.scalars(select(AppointmentEvent)).all()
    assert [event.type for event in events] == ["rescheduled"] * 3
    assert events[0].data["reason"] == "Người bệnh gọi xin đổi"
    assert len(letters(db, "booking_rescheduled")) == 3


def test_reception_move_refusals(an, binh, desk, item, db, doctor, make_doctor, login):
    other = make_doctor("nguyen-lan", name="Nguyễn Lan")
    taken = book(db, binh.patient, doctor, at("10:00", 1))
    busy = book(db, an.patient, other, at("10:15", 1))
    body = assert_error(move(desk, item.code, at("10:00", 1)), "SLOT_TAKEN")
    assert body["details"]["suggestions"]
    assert_error(move(desk, item.code, at("10:15", 1)), "PATIENT_BUSY", code=busy.code)
    assert_error(move(desk, item.code, at("12:00", 1)), "SLOT_UNAVAILABLE", day_status="no_shift")
    assert_error(move(desk, item.code, at("07:00")), "SLOT_UNAVAILABLE", day_status="past")
    assert_error(move(desk, item.code, at("11:00", 1), "x"), "VALIDATION_ERROR")
    assert_error(move(desk, "BK-KHONG-CO", at("11:00", 1)), "NOT_FOUND")
    assert_error(move(login("doctor"), item.code, at("11:00", 1)), "FORBIDDEN")
    arrived = book(db, binh.patient, doctor, at("08:00"), status="checked_in")
    assert_error(move(desk, arrived.code, at("11:00", 1)), "INVALID_STATE", status="checked_in")
    db.rollback()
    claims = {claim.starts_at for claim in db.scalars(select(SlotClaim))}
    assert claims == {NINE, taken.starts_at, busy.starts_at, arrived.starts_at}
    assert fresh(db, item).starts_at == NINE


def test_reception_takes_over_the_patients_own_pending_hold(an, desk, item, hold, db):
    assert hold(an, at("14:00", 1), for_appointment_code=item.code).status_code == 201
    assert move(desk, item.code, at("14:00", 1)).status_code == 200
    assert an.get(f"{API}/holds/current").json()["hold"] is None
    db.rollback()
    assert len(db.scalars(select(SlotClaim)).all()) == 1


def test_reception_moves_a_marked_visit(admin, desk, item, db):
    add_leave(admin)
    assert_error(move(desk, item.code, at("10:00", 1)), "SLOT_UNAVAILABLE", day_status="leave")
    assert move(desk, item.code, at("09:00", 4)).json()["needs_action_reason"] is None
    assert desk.get(f"{STAFF}/attention").json()["items"] == []


# --- Số điện thoại -----------------------------------------------------------


def test_staff_see_the_account_phone_when_the_profile_has_none(
    an, admin, desk, db, doctor, make_patient
):
    an.account.phone = "0987000111"
    db.commit()
    child = make_patient(an.account, full_name="Bé Na", relation="child", phone="0911222333")
    guest = make_patient(None, full_name="Khách Vãng Lai")
    book(db, an.patient, doctor, NINE)
    book(db, child, doctor, at("09:15", 1))
    masked = {an.patient.id: "09xx xxx 111", child.id: "09xx xxx 333"}

    listed = desk.get(f"{STAFF}/appointments", params={"date": TOMORROW}).json()["items"]
    assert {row["patient"]["id"]: row["patient"]["phone_masked"] for row in listed} == masked
    found = desk.post(f"{STAFF}/patients/search", json={"q": "0987000111"}).json()["items"]
    assert {row["id"]: row["phone_masked"] for row in found} == masked
    detail = desk.get(f"{STAFF}/patients/{an.patient.id}").json()
    assert detail["phone_masked"] == masked[an.patient.id]
    preview = {"date": TOMORROW, "session": "full"}
    affected = admin.post(f"{MINH}/leaves/preview", json=preview).json()["affected"]
    assert [row["phone_masked"] for row in affected] == list(masked.values())

    def full(patient_id):
        return desk.post(f"{STAFF}/patients/{patient_id}/phone")

    assert full(an.patient.id).json() == {"phone": "0987000111"}
    assert full(child.id).json() == full(child.id).json() == {"phone": "0911222333"}
    assert full(guest.id).json() == {"phone": None}
    assert_error(full("khong-co"), "NOT_FOUND")
    db.rollback()
    logs = db.scalars(select(AuditLog.entity_id).where(AuditLog.action == "reveal_phone")).all()
    assert sorted(logs) == sorted([an.patient.id, child.id, child.id, guest.id])


def test_first_own_profile_takes_the_account_phone(login):
    client = login("patient")
    body = {"full_name": "Người Thử", "dob": "1990-01-01", "gender": "male"}
    child = client.post(f"{API}/patients", json=body | {"relation": "child"}).json()
    assert child["phone_masked"] is None
    mine = client.post(f"{API}/patients", json=body | {"relation": "self"}).json()
    assert mine["phone_masked"] == "09xx xxx 678"
    other = login("patient")
    typed = body | {"relation": "self", "phone": "0900000999"}
    assert other.post(f"{API}/patients", json=typed).json()["phone_masked"] == "09xx xxx 999"


# --- Lượt khám ---------------------------------------------------------------


def test_visit_queue(an, binh, db, doctor, make_doctor):
    other = make_doctor("nguyen-lan", name="Nguyễn Lan")
    visit = book(db, an.patient, doctor, at("09:00"))
    path = f"{API}/appointments/{visit.code}/queue"
    waiting = an.get(path).json()
    assert (waiting["status"], waiting["ahead"], waiting["room"]) == ("confirmed", None, "P.301")
    visit.status = "checked_in"
    db.commit()
    assert an.get(path).json()["ahead"] == 0
    book(db, binh.patient, doctor, at("07:45"), status="in_progress")
    book(db, binh.patient, doctor, at("08:00"), status="checked_in")
    book(db, binh.patient, doctor, at("08:15"))  # chưa đến
    book(db, binh.patient, doctor, at("09:15"), status="checked_in")  # sau mình
    book(db, binh.patient, other, at("08:30"), status="checked_in")
    book(db, binh.patient, doctor, at("08:00", -1), status="checked_in")  # sót từ hôm qua
    body = an.get(path).json()
    assert body["ahead"] == 2
    assert set(body) == {"status", "ahead", "room", "server_now"}
    assert_error(binh.get(path), "NOT_FOUND")


# --- Nhật ký -----------------------------------------------------------------


def actions(db):
    db.rollback()
    return sorted(db.scalars(select(AuditLog.action)))


def test_polled_lists_write_one_line_per_ten_minutes(desk, admin, login, doctor, db, monkeypatch):
    def look(client):
        assert client.get(f"{STAFF}/appointments").status_code == 200

    real = clock.real_now()
    for _ in range(3):
        look(desk)
        desk.get(f"{STAFF}/queue")
        desk.post(f"{STAFF}/appointments/search", json={"q": "Đào"})
        admin.get(f"{ADMIN}/ai-logs")
    once = ["list_ai_logs", "list_appointments", "search_appointment", "view_queue"]
    assert actions(db) == once
    look(login("receptionist"))  # người khác thì có dòng riêng
    assert actions(db).count("list_appointments") == 2
    monkeypatch.setattr(clock, "real_now", lambda: real + timedelta(minutes=9))
    look(desk)
    assert actions(db).count("list_appointments") == 2
    monkeypatch.setattr(clock, "real_now", lambda: real + timedelta(minutes=11))
    look(desk)
    assert actions(db).count("list_appointments") == 3


def test_two_tabs_write_one_line(desk, login, doctor, db):
    tabs = [login(desk.account) for _ in range(6)]
    together([partial(tab.get, f"{STAFF}/queue") for tab in tabs])
    assert actions(db) == ["view_queue"]


def test_reception_actions_are_always_audited(an, desk, db, doctor):
    for index in range(2):
        body = {
            "doctor_id": doctor.id,
            "starts_at": at("09:00", index).isoformat(),
            "patient_id": an.patient.id,
            "use_bhyt": False,
        }
        code = desk.post(f"{STAFF}/appointments", json=body).json()["code"]
        assert move(desk, code, at("10:00", index)).status_code == 200
        if index == 0:
            assert desk.post(f"{STAFF}/check-in", json={"code": code}).status_code == 200
        reason = {"reason": "Bỏ về"}
        assert desk.post(f"{STAFF}/appointments/{code}/cancel", json=reason).status_code == 200
    assert actions(db) == [
        "book_appointment",
        "book_appointment",
        "cancel_appointment",
        "cancel_appointment",
        "check_in",
        "reschedule_appointment",
        "reschedule_appointment",
    ]


def test_mail_policy_follows_settings(an, admin, item, db):
    """Thư báo không nhắc hạn đổi, vì lịch có dấu không vướng hạn."""
    settings_store.set_value(db, "booking.change_cancel_min_hours", 7)
    db.commit()
    add_leave(admin)
    (letter,) = letters(db)
    assert "7 tiếng" not in letter.text
    assert "không bị tính vắng mặt" in letter.text


def test_visits_of_an_inactive_doctor_do_not_fill_the_limit(
    an, admin, item, hold, db, doctor, make_doctor
):
    """Đủ 3 lịch với bác sĩ đã ngừng khám thì vẫn phải đặt được bác sĩ khác."""
    make_doctor("nguyen-lan", name="Nguyễn Lan")
    book(db, an.patient, doctor, at("09:15", 1))
    book(db, an.patient, doctor, at("09:30", 1))

    def take():
        return hold(an, at("10:00", 1), doctor_id="nguyen-lan")

    assert_error(take(), "LIMIT_UPCOMING")
    ok(admin.patch(MINH, json={"active": False, "force": True}))
    assert take().status_code == 201
