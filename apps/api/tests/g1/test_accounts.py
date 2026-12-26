"""Quản lý tài khoản, mật khẩu tạm, nhật ký thao tác và bảng giá."""

import sys
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app import create_admin
from app.core import clock
from app.models import Account, AuditLog, AuthSession, Service, SlotClaim
from app.seed import loader
from tests.g1.helpers import add_appointment, last_code, vn

NOW = vn("2026-12-23 08:00")
ADMIN = "/api/v1/admin"
AUTH = "/api/v1/auth"


@pytest.fixture
def admin(login, freeze_clock):
    freeze_clock(NOW)
    return login("admin")


def code_of(response):
    return response.status_code, response.json()["code"]


def create(admin, **body):
    return admin.post(
        f"{ADMIN}/accounts",
        json={"email": "moi@antam.example", "full_name": "Lê Mới", "role": "receptionist"} | body,
    )


def staff_login(client, email, password):
    return client.post(f"{AUTH}/staff/login", json={"email": email, "password": password})


def test_new_staff_must_change_the_temporary_password(admin, client, db):
    made = create(admin, phone="0912345678")
    assert made.status_code == 201, made.json()
    password, account = made.json()["temporary_password"], made.json()["account"]
    assert (account["must_change_password"], account["phone_masked"]) == (True, "09xx xxx 678")

    me = staff_login(client, "moi@antam.example", password).json()["me"]
    assert me["must_change_password"] is True
    assert code_of(client.get("/api/v1/staff/queue")) == (403, "PASSWORD_CHANGE_REQUIRED")
    assert client.get("/api/v1/me").json()["me"]["id"] == account["id"]

    def change(new):
        body = {"current_password": password, "new_password": new}
        return client.post("/api/v1/me/change-password", json=body)

    assert "new_password" in change(password).json()["details"]["fields"]
    assert change("matkhau789").status_code == 204
    assert client.get("/api/v1/staff/queue").status_code == 200
    actions = set(db.scalars(select(AuditLog.action)))
    assert {"account.create", "auth.login", "auth.change_password"} <= actions
    assert password not in " ".join(db.scalars(select(Account.password_hash)))


@pytest.mark.parametrize("source", ["create", "reset", "command_line"])
def test_temporary_password_expires_after_72_hours(
    admin, client, new_client, db, monkeypatch, capsys, source
):
    email = "moi@antam.example"
    if source == "command_line":
        monkeypatch.setattr(sys, "argv", ["create_admin", email, "Lê Mới"])
        assert create_admin.main() == 0
        password = capsys.readouterr().out.strip().rsplit(" ", 1)[-1]
    else:
        made = create(admin).json()
        password = made["temporary_password"]
        if source == "reset":
            path = f"{ADMIN}/accounts/{made['account']['id']}/reset-password"
            password = admin.post(path).json()["temporary_password"]
    issued = clock.real_now()

    def at(**after):
        moment = issued + timedelta(**after)
        monkeypatch.setattr(clock, "real_now", lambda: moment)

    at(hours=72, seconds=1)
    late = staff_login(client, email, password)
    wrong = staff_login(client, email, "sai-mat-khau1")
    assert late.status_code == 401
    assert late.json() == wrong.json()
    at(hours=71, minutes=59)
    assert staff_login(client, email, password).status_code == 200
    body = {"current_password": password, "new_password": "matkhau789"}
    assert client.post("/api/v1/me/change-password", json=body).status_code == 204
    # Mật khẩu tự đặt không có hạn.
    at(days=30)
    assert staff_login(new_client(), email, "matkhau789").status_code == 200


def test_create_rejects_bad_input(admin, make_doctor, make_account):
    make_doctor()
    make_account("patient", email="co@antam.example")
    for body, field in (
        ({"email": "co@antam.example"}, "email"),
        ({"role": "doctor"}, "doctor_id"),
        ({"role": "doctor", "doctor_id": "la"}, "doctor_id"),
        ({"role": "admin", "doctor_id": "le-minh"}, "doctor_id"),
        ({"role": "patient"}, "role"),
    ):
        assert field in create(admin, **body).json()["details"]["fields"], body
    assert create(admin, role="doctor", doctor_id="le-minh").status_code == 201
    again = create(admin, email="hai@antam.example", role="doctor", doctor_id="le-minh")
    assert "doctor_id" in again.json()["details"]["fields"]


def test_disable_ends_sessions_and_holds(admin, login, make_doctor, make_patient, db):
    doctor, patient = make_doctor(), login("patient")
    account_id = patient.account.id
    add_appointment(db, make_patient(patient.account), doctor, vn("2026-12-25 09:00"))
    db.add(
        SlotClaim(
            doctor_id=doctor.id,
            starts_at=vn("2026-12-25 10:00"),
            hold_id="giu",
            account_id=account_id,
            expires_at=NOW + timedelta(minutes=5),
            created_at=NOW,
        )
    )
    db.commit()
    body = admin.post(f"{ADMIN}/accounts/{account_id}/disable").json()
    assert (body["status"], body["upcoming_count"]) == ("disabled", 1)
    db.rollback()
    assert db.scalars(select(SlotClaim.hold_id)).all() == []
    assert admin.post(f"{ADMIN}/accounts/{account_id}/enable").json()["status"] == "active"
    # Phiên cũ không được sống lại sau khi mở khóa.
    assert code_of(patient.get("/api/v1/patients")) == (401, "SESSION_EXPIRED")


def test_admin_cannot_lock_or_reset_self(admin, make_account):
    own = f"{ADMIN}/accounts/{admin.account.id}"
    assert code_of(admin.post(f"{own}/disable")) == (403, "FORBIDDEN")
    assert code_of(admin.post(f"{own}/reset-password")) == (403, "FORBIDDEN")
    patient = make_account("patient")
    reset = admin.post(f"{ADMIN}/accounts/{patient.id}/reset-password")
    assert code_of(reset) == (403, "FORBIDDEN")
    assert code_of(admin.post(f"{ADMIN}/accounts/la/disable")) == (404, "NOT_FOUND")


def test_enable_keeps_unverified_account_pending(admin, make_account):
    waiting = make_account("patient", status="pending", email_verified_at=None)
    admin.post(f"{ADMIN}/accounts/{waiting.id}/disable")
    back = admin.post(f"{ADMIN}/accounts/{waiting.id}/enable").json()
    assert back["status"] == "pending"


def test_reset_password_lifts_the_login_block(admin, login, client, rate_limit_on, db):
    staff = login("receptionist")
    email = staff.account.email
    for _ in range(5):
        staff_login(client, email, "sai-mat-khau1")
    assert staff_login(client, email, "matkhau123").status_code == 429
    answer = admin.post(f"{ADMIN}/accounts/{staff.account.id}/reset-password").json()
    assert staff.get("/api/v1/staff/queue").status_code == 401
    assert staff_login(client, email, answer["temporary_password"]).status_code == 200


def test_forgotten_password_lifts_the_login_block(client, make_account, rate_limit_on, db):
    email = make_account("patient").email
    body = {"email": email, "password": "sai-mat-khau1", "remember": False}
    for _ in range(6):
        client.post(f"{AUTH}/login", json=body)
    client.post(f"{AUTH}/send-otp", json={"email": email, "purpose": "reset"})
    check = {"email": email, "purpose": "reset", "code": last_code(db, email)}
    token = client.post(f"{AUTH}/verify-otp", json=check).json()["reset_token"]
    client.post(f"{AUTH}/reset-password", json={"reset_token": token, "new_password": "matkhau789"})
    assert client.post(f"{AUTH}/login", json=body | {"password": "matkhau789"}).status_code == 200


def test_list_filters_and_unlock(admin, make_account):
    locked = make_account(
        "patient", full_name="Đỗ Khoa", booking_locked_until=NOW + timedelta(days=3)
    )
    make_account("patient", full_name="Trần Bình")

    def ids(**query):
        rows = admin.get(f"{ADMIN}/accounts", params=query).json()["items"]
        return [row["id"] for row in rows]

    assert ids(q="do khoa") == ids(q=locked.email.upper()) == [locked.id]
    assert ids(role="admin") == [admin.account.id]
    assert ids(status="disabled") == []
    assert len(ids(role="patient")) == 2
    done = admin.post(f"{ADMIN}/accounts/{locked.id}/unlock-booking").json()
    assert done["booking_locked_until"] is None


def test_audit_log_names_staff_but_not_patients(admin, make_account, make_doctor):
    make_doctor()
    patient = make_account("patient", full_name="Bệnh Nhân Kín")
    admin.post(f"{ADMIN}/accounts/{patient.id}/disable")
    admin.patch(f"{ADMIN}/doctors/le-minh", json={"fee": 1000})
    answer = admin.get(f"{ADMIN}/audit-logs")
    rows = {row["action"]: row for row in answer.json()["items"]}
    assert "Bệnh Nhân Kín" not in answer.text
    assert rows["account.disable"]["target_name"] is None
    assert rows["account.disable"]["actor_name"] == admin.account.full_name
    assert rows["doctor.update"]["target_name"]
    only = admin.get(f"{ADMIN}/audit-logs", params={"entity": "doctor"}).json()
    assert only["total"] == 1
    assert "1000" in str(only["items"][0]["detail"])


def test_stopping_a_doctor_with_visits_needs_force(admin, make_doctor, make_patient, db):
    doctor = make_doctor()
    visit = add_appointment(db, make_patient(), doctor, vn("2026-12-25 09:00"))
    url = f"{ADMIN}/doctors/{doctor.id}"
    refused = admin.patch(url, json={"active": False})
    assert code_of(refused) == (409, "LEAVE_CONFLICT")
    assert [item["code"] for item in refused.json()["details"]["appointments"]] == [visit.code]
    assert admin.patch(url, json={"active": False, "force": True}).json()["active"] is False


def test_price_list(admin, client, db):
    def add(code, group):
        body = {"code": code, "group_name": group, "name": code, "price": 1000, "bhyt": "yes"}
        return admin.post(f"{ADMIN}/services", json=body)

    assert [add(*row).status_code for row in (("A-1", "A"), ("B-1", "B"), ("A-2", "A"))] == [
        201
    ] * 3
    assert "code" in add("A-1", "A").json()["details"]["fields"]
    groups = client.get("/api/v1/services").json()["groups"]
    assert [[item["code"] for item in group["items"]] for group in groups] == [
        ["A-1", "A-2"],
        ["B-1"],
    ]
    changed = admin.patch(f"{ADMIN}/services/A-1", json={"price": 5, "note": "Ghi chú"}).json()
    assert (changed["price"], changed["note"]) == (5, "Ghi chú")
    assert admin.patch(f"{ADMIN}/services/A-1", json={"price": -1}).status_code == 400
    assert admin.delete(f"{ADMIN}/services/B-1").status_code == 204
    assert admin.delete(f"{ADMIN}/services/B-1").status_code == 404


def test_loading_again_keeps_the_price_list(db):
    with db.begin():
        loader.load(db)
    first = db.scalars(select(Service).order_by(Service.sort_order)).first()
    code, first.price = first.code, 12345
    total = db.scalar(select(func.count()).select_from(Service))
    db.commit()
    with db.begin():
        loader.load(db)
    db.expire_all()
    assert db.get_one(Service, code).price == 12345
    assert db.scalar(select(func.count()).select_from(Service)) == total


def test_first_admin_from_command_line(client, db, monkeypatch, capsys):
    argv = ["create_admin", "goc@antam.example", "Quản Trị Gốc"]
    monkeypatch.setattr(sys, "argv", argv)
    assert create_admin.main() == 0
    password = capsys.readouterr().out.strip().rsplit(" ", 1)[-1]
    assert staff_login(client, "goc@antam.example", password).json()["me"]["role"] == "admin"
    assert create_admin.main() == 1
    assert db.scalar(select(func.count()).select_from(AuthSession)) == 1
    assert clock.now(db)
