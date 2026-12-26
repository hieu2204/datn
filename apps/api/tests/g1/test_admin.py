from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core import clock, settings_store
from app.models import AiUsage, AuditLog, Conversation, DoctorLeave, KbDocument, ToolLog, new_id
from tests.g1.helpers import add_appointment, vn

NOW = vn("2026-12-23 08:00")  # thứ Tư
API = "/api/v1/admin"


@pytest.fixture
def admin(login, freeze_clock):
    freeze_clock(NOW)
    return login("admin")


def audited(db):
    db.rollback()
    return [(log.action, log.entity_id) for log in db.scalars(select(AuditLog))]


def details(db):
    """`detail` mới nhất theo đối tượng."""
    db.rollback()
    logs = db.scalars(select(AuditLog).order_by(AuditLog.created_at))
    return {log.entity_id: log.detail for log in logs}


# --- Cài đặt ---


def test_settings_defaults(admin):
    body = admin.get(f"{API}/settings").json()
    assert (body["booking"]["hold_minutes"], body["booking"]["slot_minutes"]) == (10, 15)
    assert (body["ai"]["has_api_key"], body["ai"]["month_cost_usd"]) == (False, 0)
    assert body["ai"]["model"] in body["ai"]["model_options"]
    assert body["updated_at"] is None


def test_update_settings_applies_at_once(admin, client, db):
    answer = admin.put(
        f"{API}/settings",
        json={"booking": {"hold_minutes": 5}, "ai": {"effort": "high", "allow_guest": False}},
    )
    body = answer.json()
    assert answer.status_code == 200, body
    assert (body["booking"]["hold_minutes"], body["booking"]["max_upcoming"]) == (5, 3)
    assert (body["ai"]["effort"], body["ai"]["allow_guest"]) == ("high", False)
    assert body["updated_at"] == "2026-12-23T08:00:00+07:00"
    assert settings_store.get(db, "booking.hold_minutes") == 5
    assert client.get("/api/v1/hospital").json()["policies"]["hold_minutes"] == 5
    assert ("settings.update", "booking.hold_minutes") in audited(db)
    assert details(db)["booking.hold_minutes"] == {"booking.hold_minutes": {"old": 10, "new": 5}}


def test_settings_audit_skips_unchanged_and_hides_emails(admin, db):
    body = {
        "booking": {"hold_minutes": 10, "max_upcoming": 4},
        "email": {"reply_to": "rieng@antam.example"},
    }
    assert admin.put(f"{API}/settings", json=body).status_code == 200
    assert details(db) == {
        "booking.max_upcoming": {"booking.max_upcoming": {"old": 3, "new": 4}},
        "email.reply_to": None,
    }


def test_price_changes_are_audited(admin, make_doctor, db):
    make_doctor()
    service = {"code": "KB-MOI", "group_name": "Khám", "name": "Khám", "price": 100, "bhyt": "no"}
    assert admin.post(f"{API}/services", json=service).status_code == 201
    assert details(db)["KB-MOI"]["price"] == {"old": None, "new": 100}
    admin.patch(f"{API}/services/KB-MOI", json={"price": 200, "name": "Khám", "bhyt": "yes"})
    assert details(db)["KB-MOI"] == {
        "price": {"old": 100, "new": 200},
        "bhyt": {"old": "no", "new": "yes"},
    }
    admin.delete(f"{API}/services/KB-MOI")
    assert details(db)["KB-MOI"]["price"] == {"old": 200, "new": None}
    admin.patch(f"{API}/doctors/le-minh", json={"fee": 350000, "bio": "Tiểu sử mới"})
    assert details(db)["le-minh"] == {"fee": {"old": 300000, "new": 350000}}


@pytest.mark.parametrize(
    "body",
    [
        {"booking": {"slot_minutes": 30}},
        {"booking": {"hold_minutes": 0}},
        {"booking": {"hold_minutes": None}},
        {"ai": {"has_api_key": True}},
        {"ai": {"month_cost_usd": 0}},
        {"ai": {"model": "gpt-x"}},
        {"email": {"sent_7d": 1}},
        # Một trường sai thì cả yêu cầu không được lưu.
        {"booking": {"hold_minutes": 7}, "ai": {"model": "gpt-x"}},
    ],
)
def test_update_settings_rejects(admin, db, body):
    answer = admin.put(f"{API}/settings", json=body)
    assert (answer.status_code, answer.json()["code"]) == (400, "VALIDATION_ERROR")
    assert settings_store.get(db, "booking.hold_minutes") == 10


def test_month_cost(admin, db):
    now = clock.real_now()
    for cost, age in ((1.25, 0), (0.5, 0), (9, 40)):
        db.add(
            AiUsage(
                model="m", cost_usd=cost, status="settled", created_at=now - timedelta(days=age)
            )
        )
    db.commit()
    assert admin.get(f"{API}/settings").json()["ai"]["month_cost_usd"] == 1.75


# --- Bác sĩ, ca, ngày nghỉ ---


def test_list_and_update_doctor(admin, client, make_doctor, db):
    make_doctor()
    make_doctor("nguyen-lan", name="Nguyễn Lan")
    found = admin.get(f"{API}/doctors", params={"q": "lan"}).json()
    assert [item["id"] for item in found["items"]] == ["nguyen-lan"]
    assert len(found["items"][0]["shifts"]) == 12
    changed = admin.patch(f"{API}/doctors/le-minh", json={"fee": 320000, "active": False}).json()
    assert (changed["fee"], changed["active"]) == (320000, False)
    assert client.get("/api/v1/doctors/le-minh").status_code == 404
    assert admin.get(f"{API}/doctors").json()["total"] == 2
    assert ("doctor.update", "le-minh") in audited(db)
    assert admin.patch(f"{API}/doctors/x", json={"fee": 1}).status_code == 404


def test_removing_a_shift_with_visits_needs_force(admin, make_doctor, make_patient, db):
    doctor = make_doctor()
    visit = add_appointment(db, make_patient(phone="0912345678"), doctor, vn("2026-12-25 09:00"))
    add_appointment(db, make_patient(), doctor, vn("2026-12-25 14:00"))
    add_appointment(db, make_patient(), doctor, vn("2026-12-25 09:15"), "cancelled")
    keep = [
        {"weekday": day, "session": part}
        for day in range(1, 7)
        for part in ("morning", "afternoon")
        if (day, part) != (5, "morning")
    ]
    path = f"{API}/doctors/le-minh/shifts"
    conflict = admin.put(path, json={"shifts": keep})
    assert (conflict.status_code, conflict.json()["code"]) == (409, "LEAVE_CONFLICT")
    assert conflict.json()["details"]["appointments"] == [
        {
            "code": visit.code,
            "starts_at": "2026-12-25T09:00:00+07:00",
            "patient_name": "Nguyễn Văn An",
            "phone_masked": "09xx xxx 678",
        }
    ]
    forced = admin.put(path, json={"shifts": [*keep, keep[0]], "force": True})
    assert forced.status_code == 200 and len(forced.json()["shifts"]) == 11
    db.refresh(visit)
    assert visit.status == "confirmed"


def test_leave_preview_conflict_and_force(admin, make_doctor, make_patient, db):
    visit = add_appointment(db, make_patient(), make_doctor(), vn("2026-12-28 09:00"))
    path = f"{API}/doctors/le-minh/leaves"
    body = {"date": "2026-12-28", "session": "afternoon"}
    assert admin.post(f"{path}/preview", json=body).json() == {"affected": []}
    body["session"] = "full"
    affected = admin.post(f"{path}/preview", json=body).json()["affected"]
    assert [item["code"] for item in affected] == [visit.code]
    body["reason"] = "Nghỉ phép"
    assert admin.post(path, json=body).json()["code"] == "LEAVE_CONFLICT"
    db.rollback()
    assert db.scalar(select(DoctorLeave)) is None
    created = admin.post(path, json=body | {"force": True})
    assert created.status_code == 201
    db.refresh(visit)
    assert visit.status == "confirmed"
    listed = admin.get(f"{API}/doctors").json()["items"][0]["upcoming_leaves"]
    assert listed == [created.json()]
    assert "date" in admin.post(path, json=body).json()["details"]["fields"]
    assert admin.delete(f"{path}/{created.json()['id']}").status_code == 204
    assert admin.delete(f"{path}/{created.json()['id']}").status_code == 404


def test_leave_in_the_past(admin, make_doctor):
    make_doctor()
    body = {"date": "2026-12-22", "session": "full", "reason": "x"}
    assert admin.post(f"{API}/doctors/le-minh/leaves", json=body).status_code == 400
    assert admin.post(f"{API}/doctors/x/leaves/preview", json={
        "date": "2026-12-28", "session": "full"
    }).status_code == 404  # fmt: skip


def test_holidays(admin, make_doctor, make_patient, db):
    add_appointment(db, make_patient(), make_doctor(), vn("2026-12-28 09:00"))
    created = admin.post(f"{API}/holidays", json={"date": "2026-12-28", "name": "Nghỉ bù"})
    assert created.status_code == 201
    assert created.json() == {"date": "2026-12-28", "name": "Nghỉ bù", "affected_count": 1}
    again = admin.post(f"{API}/holidays", json={"date": "2026-12-28", "name": "x"})
    assert again.status_code == 400
    assert len(admin.get(f"{API}/holidays").json()["items"]) == 1
    assert admin.delete(f"{API}/holidays/2026-12-28").status_code == 204
    assert admin.delete(f"{API}/holidays/2026-12-28").status_code == 404


# --- Tổng quan, hộp thư đi ---


def test_overview(admin, make_doctor, make_patient, db):
    doctor = make_doctor()
    for time, status, channel in (
        ("2026-12-23 09:00", "confirmed", "ai_chat"),
        ("2026-12-22 09:00", "completed", "web"),
        ("2026-12-22 09:15", "no_show", "counter"),
        ("2026-12-22 09:30", "cancelled", "web"),
        ("2026-12-16 09:00", "completed", "web"),  # ngoài 7 ngày
    ):
        add_appointment(db, make_patient(), doctor, vn(time), status, channel=channel)
    chat = Conversation(
        id=new_id(), title="t", triage_level="normal", engine="basic", prompt_version="1",
        created_at=NOW, updated_at=NOW,
    )  # fmt: skip
    db.add(chat)
    db.flush()
    for name, ok, output in (
        ("search_knowledge", True, {"answered": False}),
        ("search_knowledge", True, {"answered": True}),
        ("find_doctors", False, {}),
    ):
        db.add(
            ToolLog(
                conversation_id=chat.id, name=name, input={}, output=output, ok=ok,
                error_code=None if ok else "INTERNAL", latency_ms=30, created_at=NOW,
            )
        )  # fmt: skip
    db.add(
        KbDocument(
            id="d", title="Tài liệu", kind="policy", status="approved", ai_use="cite",
            source_label="s", sources=[], summary="", body_md="", updated_at=NOW,
        )
    )  # fmt: skip
    db.commit()
    body = admin.get(f"{API}/overview").json()
    assert (body["from"], body["to"]) == ("2026-12-17", "2026-12-23")
    assert body["appointments"] == {"total": 3, "ai_chat": 1, "no_show": 1}
    days = {day["date"]: day for day in body["by_day"]}
    assert len(days) == 7
    assert days["2026-12-22"] | {"date": ""} == {
        "date": "", "web": 1, "ai_chat": 0, "counter": 1, "closed": False,
    }  # fmt: skip
    assert days["2026-12-20"]["closed"]  # Chủ nhật
    ai = body["ai"]
    assert (ai["conversations"], ai["tool_calls"], ai["tool_errors"]) == (1, 3, 1)
    assert (ai["unanswered"], ai["avg_latency_ms"]) == (1, 30)
    assert len(body["recent_tools"]) == 3
    assert body["kb"][0]["chunk_count"] == 0
    assert len(admin.get(f"{API}/overview", params={"days": 30}).json()["by_day"]) == 30


def test_outbox_never_leaks_otp(admin, client, db):
    from tests.g1.helpers import last_code

    email = "moi@antam.example"
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Người Mới", "email": email, "phone": "0912345678",
            "password": "matkhau123", "consent": True, "health_consent": True,
        },
    )  # fmt: skip
    answer = admin.get(f"{API}/outbox")
    (item,) = answer.json()["items"]
    assert item["is_secret"] and item["kind"] == "otp"
    assert set(item) == {
        "id", "kind", "to_email", "subject", "status", "attempts", "created_at", "sent_at",
        "is_secret",
    }  # fmt: skip
    assert last_code(db, email) not in answer.text


def test_admin_only(login):
    for role in ("patient", "receptionist", "doctor"):
        assert login(role).get(f"{API}/outbox").status_code == 403
