"""Hủy phiếu, doanh thu, kết quả khám, lần khám trước, nối hồ sơ, nhắc giờ sớm, cẩm nang."""

from datetime import timedelta

import pytest
from sqlalchemy import literal, select

from app import worker
from app.core import clock
from app.enums import AppointmentStatus
from app.models import Notification
from tests.g2.helpers import NOW, assert_error, at, book


@pytest.fixture
def desk(login):
    return login("receptionist")


@pytest.fixture
def minh(login, make_account, doctor):
    return login(make_account("doctor", doctor_id=doctor.id))


@pytest.fixture
def visit(db, an, doctor):
    def make(status=AppointmentStatus.completed, when=None, patient=None, **fields):
        done = {"completed_at": NOW} if status == AppointmentStatus.completed else {}
        starts = when or at("07:00")
        return book(db, patient or an.patient, doctor, starts, status=status, **done | fields)

    return make


def staff(item, suffix):
    return f"/api/v1/staff/appointments/{item.code}/{suffix}"


def kinds(db):
    db.rollback()
    return sorted(row.kind for row in db.query(Notification))


RESULT = {
    "diagnosis": "Viêm họng",
    "advice": "Uống nhiều nước",
    "prescription": [{"name": "Paracetamol", "dose": "500mg", "quantity": "10 viên"}],
}


def test_cash_receipt_can_be_voided_once(db, desk, visit):
    item = visit()
    desk.post(staff(item, "payment"), json={"method": "cash"})
    body = {"reason": "Bấm nhầm"}
    response = desk.post(staff(item, "payment/void"), json=body)
    assert response.status_code == 200, response.json()
    assert response.json()["payment"]["status"] == "cancelled"
    assert_error(desk.post(staff(item, "payment/void"), json=body), "INVALID_STATE")
    assert desk.post(staff(item, "payment"), json={"method": "cash"}).status_code == 201
    assert kinds(db) == ["payment", "payment", "payment"]


def test_unpaid_list_keeps_earlier_days(desk, visit):
    old = visit(when=at("07:00", -3), completed_at=NOW - timedelta(days=3))
    paid = visit()
    desk.post(staff(paid, "payment"), json={"method": "cash"})
    today = desk.get("/api/v1/staff/payments").json()["items"]
    assert [row["appointment"]["code"] for row in today] == [paid.code]
    owing = desk.get("/api/v1/staff/payments?unpaid=true").json()["items"]
    assert [row["appointment"]["code"] for row in owing] == [old.code]


def test_revenue_counts_paid_receipts_only(login, desk, visit):
    item = visit()
    visit(when=at("07:15"))
    desk.post(staff(item, "payment"), json={"method": "cash"})
    body = login("admin").get("/api/v1/admin/revenue?days=1").json()
    assert (body["cash"], body["qr"], body["receipts"], body["unpaid"]) == (item.fee, 0, 1, 1)


def test_result_is_shown_to_the_patient_after_completion(db, minh, an, visit):
    item = visit(AppointmentStatus.in_progress)
    assert minh.put(staff(item, "result"), json=RESULT).status_code == 200
    url = f"/api/v1/appointments/{item.code}/result"
    assert an.get(url).json()["result"] is None
    minh.post(staff(item, "complete"), json={"doctor_note": "nội bộ"})
    shown = an.get(url).json()["result"]
    assert shown["diagnosis"] == "Viêm họng" and shown["prescription"][0]["instruction"] == ""
    assert "nội bộ" not in an.get(url).text
    assert "visit_result" in kinds(db)


def test_result_is_locked_a_day_after_completion(minh, visit):
    item = visit(completed_at=NOW - timedelta(hours=25))
    assert_error(minh.put(staff(item, "result"), json=RESULT), "INVALID_STATE")


def test_history_lists_only_earlier_visits_with_this_doctor(minh, visit):
    old = visit(when=at("07:00", -10), doctor_note="Lần trước")
    current = visit(AppointmentStatus.in_progress)
    items = minh.get(staff(current, "history")).json()["items"]
    assert [(row["code"], row["doctor_note"]) for row in items] == [(old.code, "Lần trước")]


def test_counter_profile_moves_to_the_account(login, desk, an, visit, make_patient):
    walk_in = make_patient(None, full_name="Người Tại Quầy")
    item = visit(patient=walk_in)
    url = f"/api/v1/staff/patients/{walk_in.id}/link"
    assert_error(desk.post(url, json={"email": "khong-co@antam.example"}), "VALIDATION_ERROR")
    response = desk.post(url, json={"email": an.account.email.upper()})
    assert response.status_code == 200, response.json()
    approve(login("admin"))
    assert desk.get(f"/api/v1/staff/patients/{walk_in.id}").json()["has_account"]
    codes = [row["code"] for row in an.get("/api/v1/appointments?tab=completed").json()["items"]]
    assert item.code in codes
    assert_error(desk.post(url, json={"email": an.account.email}), "VALIDATION_ERROR")


def test_earlier_slot_is_announced_once(db, an, visit):
    item = visit(AppointmentStatus.confirmed, when=at("09:00", 5))
    url = f"/api/v1/appointments/{item.code}/notify-earlier"
    assert an.put(url, json={"enabled": True}).json()["notify_earlier"]
    worker.offer_earlier_slots()
    worker.offer_earlier_slots()
    assert kinds(db) == ["earlier_slot"]


def test_new_article_gets_a_public_address(login):
    admin = login("admin")
    body = {
        "title": "Ngủ đủ giấc",
        "kind": "article",
        "status": "approved",
        "ai_use": "link_only",
        "source_label": "Bệnh viện",
        "body_md": "# Ngủ\n\nNgủ đủ 7 giờ.",
    }
    for _ in range(2):
        assert admin.post("/api/v1/admin/kb", json=body).status_code == 201
    slugs = sorted(row["slug"] for row in admin.get("/api/v1/articles").json()["items"])
    assert slugs == ["ngu-du-giac", "ngu-du-giac-2"]


def test_first_save_survives_a_clock_that_reads_the_database(monkeypatch, minh, visit):
    # Đồng hồ thật truy vấn CSDL nên ép ghi (autoflush); đồng hồ đóng băng của test thì không.
    item = visit(AppointmentStatus.in_progress)
    monkeypatch.setattr(clock, "now", lambda db: db.scalar(select(literal(NOW))))
    assert minh.put(staff(item, "result"), json=RESULT).status_code == 200


@pytest.fixture
def walk_in(make_patient):
    return make_patient(None, full_name="Người Tại Quầy")


def test_earlier_slot_at_most_once_a_day_as_time_passes(db, an, visit, monkeypatch):
    item = visit(AppointmentStatus.confirmed, when=at("09:00", 5))
    an.put(f"/api/v1/appointments/{item.code}/notify-earlier", json={"enabled": True})
    for hours in (0, 3, 6):
        monkeypatch.setattr(clock, "now", lambda db, hours=hours: NOW + timedelta(hours=hours))
        worker.offer_earlier_slots()
    rows = db.scalars(select(Notification).where(Notification.kind == "earlier_slot")).all()
    assert len(rows) == 1


def approve(admin):
    (row,) = admin.get("/api/v1/admin/link-requests").json()["items"]
    response = admin.post(f"/api/v1/admin/link-requests/{row['id']}/approve")
    assert response.status_code == 200, response.json()


def test_wrong_link_can_be_undone(login, desk, an, visit, walk_in):
    item = visit(patient=walk_in)
    url = f"/api/v1/staff/patients/{walk_in.id}/link"
    holder = desk.post("/api/v1/staff/accounts/lookup", json={"email": an.account.email})
    assert holder.json() == {"full_name": an.account.full_name}
    desk.post(url, json={"email": an.account.email})
    approve(login("admin"))
    assert desk.get(f"/api/v1/staff/patients/{walk_in.id}").json()["can_unlink"]
    assert an.get(f"/api/v1/appointments/{item.code}").status_code == 200
    undone = desk.delete(url).json()
    assert not undone["has_account"] and not undone["can_unlink"]
    assert_error(an.get(f"/api/v1/appointments/{item.code}"), "NOT_FOUND")
    assert_error(desk.delete(url), "VALIDATION_ERROR")


def test_own_profile_cannot_be_unlinked(desk, an):
    url = f"/api/v1/staff/patients/{an.patient.id}/link"
    assert not desk.get(f"/api/v1/staff/patients/{an.patient.id}").json()["can_unlink"]
    assert_error(desk.delete(url), "VALIDATION_ERROR")


def test_older_visit_paid_today_stays_on_the_billing_list(desk, visit):
    item = visit(when=at("09:00", -1), completed_at=NOW - timedelta(days=1))
    assert desk.get("/api/v1/staff/payments").json()["items"] == []
    pay = desk.post(f"/api/v1/staff/appointments/{item.code}/payment", json={"method": "cash"})
    assert pay.status_code == 201, pay.json()
    rows = desk.get("/api/v1/staff/payments").json()["items"]
    assert [row["appointment"]["code"] for row in rows] == [item.code]
