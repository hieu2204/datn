"""Người bệnh tự xóa tài khoản."""

from datetime import UTC, datetime

from sqlalchemy import select

from app.models import Account, Appointment, Patient
from tests.g2.helpers import at, book

PASSWORD = "matkhau123"


def _delete(client, password=PASSWORD):
    return client.post("/api/v1/me/delete", json={"password": password})


def test_removes_identity_and_ends_the_session(
    db, login, new_client, make_account, make_patient, make_doctor
):
    account = make_account(full_name="Trần Người Thật", phone="0912345678")
    patient = make_patient(account, full_name="Trần Người Thật", phone="0912345678")
    item = book(db, patient, make_doctor(), at("08:00"), status="completed", reason="đau đầu")
    db.commit()
    client = login(account)
    email = account.email

    assert _delete(client).status_code == 204
    assert client.get("/api/v1/me").json()["me"] is None

    db.expire_all()
    saved = db.get(Account, account.id)
    assert (saved.full_name, saved.phone, saved.status) == ("Tài khoản đã xóa", None, "disabled")
    assert saved.email.endswith("@xoa.invalid")
    person = db.scalar(select(Patient).where(Patient.account_id == account.id))
    assert person.full_name == "Tài khoản đã xóa" and person.phone is None and person.deleted_at
    visit = db.get(Appointment, item.id)
    assert (visit.reason, visit.status) == (None, "completed")
    again = new_client().post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD, "remember": False},
    )
    assert again.status_code == 401


def test_refuses_wrong_password_and_upcoming_visits(
    db, login, make_account, make_patient, make_doctor
):
    account = make_account()
    book(db, make_patient(account), make_doctor(), at("09:00", 1), status="confirmed")
    db.commit()
    client = login(account)

    assert _delete(client, "sai-mat-khau").json()["code"] == "INVALID_CREDENTIALS"
    blocked = _delete(client)
    assert blocked.json()["code"] == "VALIDATION_ERROR"
    assert "chưa khám" in blocked.json()["details"]["fields"]["password"]
    db.expire_all()
    assert db.get(Account, account.id).status == "active"


def test_staff_cannot_use_it(login, make_account):
    assert _delete(login(make_account("admin"))).status_code == 403


def test_locked_account_cannot_be_removed(db, login, make_account):
    account = make_account(booking_locked_until=datetime(2099, 1, 1, tzinfo=UTC))
    blocked = _delete(login(account))
    assert "khóa đặt lịch" in blocked.json()["details"]["fields"]["password"]


def test_admin_cannot_reopen_a_removed_account(login, make_account):
    account = make_account()
    assert _delete(login(account)).status_code == 204
    reply = login(make_account("admin")).post(f"/api/v1/admin/accounts/{account.id}/enable")
    assert reply.json()["code"] == "INVALID_STATE"
