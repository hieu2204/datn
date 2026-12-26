import json
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import (
    Account,
    Consent,
    Conversation,
    Message,
    Notification,
    Patient,
    Review,
    new_id,
)
from tests.g1.helpers import add_appointment, vn

NOW = vn("2026-12-23 08:00")
BODY = {"full_name": "Trần Thị Hoa", "relation": "mother", "dob": "1965-08-05", "gender": "female"}


@pytest.fixture
def me(login, freeze_clock):
    freeze_clock(NOW)
    return login("patient")


def test_me_for_guest(client):
    answer = client.get("/api/v1/me")
    assert answer.status_code == 200
    assert answer.json()["me"] is None and answer.json()["server_now"].endswith("+07:00")


def test_me_shows_lock_and_unread(me, db):
    account = db.get_one(Account, me.account.id)
    account.booking_locked_until = NOW + timedelta(days=1)
    db.add_all(
        Notification(
            id=new_id(),
            account_id=account.id,
            kind="test",
            title="t",
            body="b",
            dedupe_key=new_id(),
            read_at=read_at,
            created_at=NOW,
        )
        for read_at in (None, None, NOW)
    )
    db.commit()
    body = me.get("/api/v1/me").json()["me"]
    assert body["booking_locked_until"] == "2026-12-24T08:00:00+07:00"
    assert body["unread_notifications"] == 2
    account.booking_locked_until = NOW
    db.commit()
    assert me.get("/api/v1/me").json()["me"]["booking_locked_until"] is None


def test_update_me(me):
    answer = me.patch("/api/v1/me", json={"full_name": "Tên Mới", "phone": "+84 987 654 321"})
    assert answer.json()["me"]["full_name"] == "Tên Mới"
    assert answer.json()["me"]["phone_masked"] == "09xx xxx 321"
    assert me.patch("/api/v1/me", json={"phone": None}).json()["me"]["phone_masked"] is None
    assert me.patch("/api/v1/me", json={"role": "admin"}).status_code == 400


def test_ai_consent_history_has_only_real_changes(me, db):
    """Từ chối khi chưa từng đồng ý không phải là rút lại; bấm hai lần chỉ là một lần đồng ý."""
    for accepted in (False, True, True, False, False):
        me.post("/api/v1/me/ai-consent", json={"accepted": accepted})
    rows = db.scalars(select(Consent).order_by(Consent.granted.desc())).all()
    assert [row.granted for row in rows] == [True, False]
    assert {row.created_at for row in rows} == {NOW}


def test_ai_consent(me, login, freeze_clock):
    assert me.post("/api/v1/me/ai-consent", json={"accepted": True}).json()["me"]["ai_consent"]
    freeze_clock(NOW + timedelta(minutes=1))
    assert not me.post("/api/v1/me/ai-consent", json={"accepted": False}).json()["me"]["ai_consent"]
    history = me.get("/api/v1/me/export").json()["consents"]
    assert [(row["purpose"], row["granted"]) for row in history] == [
        ("ai_claude", True),
        ("ai_claude", False),
    ]
    staff = login("admin")
    assert staff.post("/api/v1/me/ai-consent", json={"accepted": True}).status_code == 403


def test_create_patient_masks_sensitive_numbers(me, db):
    answer = me.post(
        "/api/v1/patients",
        json=BODY | {"phone": "0912345678", "bhyt_number": "dn 40101-23456721"},
    )
    assert answer.status_code == 201
    body = answer.json()
    assert body["bhyt_masked"] == "DN40xxxxxxxxx21"
    assert body["phone_masked"] == "09xx xxx 678"
    assert (body["age"], body["upcoming_count"]) == (61, 0)
    assert db.get_one(Patient, body["id"]).bhyt_masked == "DN40xxxxxxxxx21"


def test_fifth_profile_ok_sixth_rejected(me):
    for _ in range(5):
        assert me.post("/api/v1/patients", json=BODY).status_code == 201
    sixth = me.post("/api/v1/patients", json=BODY)
    assert (sixth.status_code, sixth.json()["code"]) == (409, "LIMIT_PROFILES")
    assert sixth.json()["details"] == {"limit": 5}
    listed = me.get("/api/v1/patients").json()
    assert (len(listed["items"]), listed["limit"]) == (5, 5)
    assert me.delete(f"/api/v1/patients/{listed['items'][0]['id']}").status_code == 204
    assert me.post("/api/v1/patients", json=BODY).status_code == 201


def test_only_one_self_profile(me):
    own = me.post("/api/v1/patients", json=BODY | {"relation": "self"}).json()
    again = me.post("/api/v1/patients", json=BODY | {"relation": "self"})
    assert "relation" in again.json()["details"]["fields"]
    mother = me.post("/api/v1/patients", json=BODY).json()
    assert (
        me.patch(f"/api/v1/patients/{mother['id']}", json={"relation": "self"}).status_code == 400
    )
    assert me.patch(f"/api/v1/patients/{own['id']}", json={"relation": "other"}).status_code == 400
    assert me.delete(f"/api/v1/patients/{own['id']}").json()["code"] == "INVALID_STATE"
    assert [item["relation"] for item in me.get("/api/v1/patients").json()["items"]] == [
        "self",
        "mother",
    ]


@pytest.mark.parametrize("dob", ["2026-12-24", "12/03/1992", "1992-02-30"])
def test_bad_birthday(me, dob):
    answer = me.post("/api/v1/patients", json=BODY | {"dob": dob})
    assert (answer.status_code, list(answer.json()["details"]["fields"])) == (400, ["dob"])


def test_update_patient(me):
    path = f"/api/v1/patients/{me.post('/api/v1/patients', json=BODY).json()['id']}"
    changed = me.patch(path, json={"dob": "1966-01-02", "bhyt_number": "HT3010123456708"}).json()
    assert (changed["dob"], changed["bhyt_masked"]) == ("1966-01-02", "HT30xxxxxxxxx08")
    assert changed["full_name"] == BODY["full_name"]
    assert me.patch(path, json={"bhyt_number": None}).json()["bhyt_masked"] is None


def test_other_peoples_profiles_are_not_found(me, login):
    patient = login("patient").post("/api/v1/patients", json=BODY).json()
    path = f"/api/v1/patients/{patient['id']}"
    for answer in (me.patch(path, json={"full_name": "Kẻ Lạ"}), me.delete(path)):
        assert (answer.status_code, answer.json()["code"]) == (404, "NOT_FOUND")


def test_delete_patient_with_upcoming_visit(me, db, make_patient, make_doctor):
    patient = make_patient(me.account, relation="mother")
    visit = add_appointment(db, patient, make_doctor(), vn("2026-12-25 09:00"))
    path = f"/api/v1/patients/{patient.id}"
    assert me.get("/api/v1/patients").json()["items"][0]["upcoming_count"] == 1
    assert me.delete(path).json()["code"] == "PATIENT_IN_USE"
    visit.status = "cancelled"
    db.commit()
    assert me.delete(path).status_code == 204
    assert me.get("/api/v1/patients").json()["items"] == []
    assert me.delete(path).status_code == 404
    db.refresh(patient)
    assert patient.deleted_at is not None


def test_export(me, db, make_patient, make_doctor):
    patient = make_patient(me.account)
    doctor = make_doctor()
    visit = add_appointment(
        db, patient, doctor, vn("2026-12-20 09:00"), "completed", doctor_note="ghi chú kín"
    )
    stranger = make_patient()
    add_appointment(db, stranger, doctor, vn("2026-12-20 09:15"), reason="lý do người khác")
    db.add(
        Review(
            doctor_id=doctor.id,
            appointment_id=visit.id,
            account_id=me.account.id,
            rating=5,
            criteria={},
            comment="Tốt",
            author_label="Anh A.",
            visit_date=NOW.date(),
            status="pending",
            created_at=NOW,
        )
    )
    chat = Conversation(
        id=new_id(),
        account_id=me.account.id,
        title="Hỏi giờ khám",
        triage_level="normal",
        engine="basic",
        prompt_version="1",
        created_at=NOW,
        updated_at=NOW,
    )
    db.add(chat)
    db.flush()
    db.add(Message(conversation_id=chat.id, seq=1, role="user", content="xin chào", created_at=NOW))
    db.commit()
    answer = me.get("/api/v1/me/export")
    assert answer.headers["content-disposition"].startswith("attachment; filename=")
    body = answer.json()
    assert body["account"]["email"] == me.account.email
    assert [item["code"] for item in body["appointments"]] == [visit.code]
    assert body["appointments"][0]["starts_at"] == "2026-12-20T09:00:00+07:00"
    assert body["reviews"][0]["comment"] == "Tốt"
    assert body["conversations"][0]["messages"][0]["content"] == "xin chào"
    raw = json.dumps(body, ensure_ascii=False)
    for secret in ("password", "ghi chú kín", "lý do người khác", me.account.phone):
        assert secret not in raw
    assert db.scalar(select(Patient.phone).where(Patient.id == patient.id)) is None
