"""Sửa hồ sơ bác sĩ, phiếu hủy sau khi thu, dữ liệu khám trong demo-reset."""

from datetime import timedelta

from sqlalchemy import select

from app.enums import AppointmentStatus, PaymentStatus
from app.models import Appointment, AuditLog, Doctor, Payment, VisitResult
from app.seed import demo, loader
from tests.g2.helpers import NOW, assert_error, at, book


def test_admin_edits_doctor_profile_without_touching_bookings(db, login, an, doctor):
    item = book(db, an.patient, doctor, at("09:00", 1))
    before = (item.starts_at, item.fee, item.department_id, item.status)
    admin = login("admin")
    url = f"/api/v1/admin/doctors/{doctor.id}"
    body = {
        "name": "Trần Văn Mới",
        "title": "TS.BS",
        "room": "Phòng 305",
        "position": "Trưởng khoa",
        "focus": ["Tăng huyết áp, suy tim"],
    }
    response = admin.patch(url, json=body)
    assert response.status_code == 200, response.json()
    out = response.json()
    assert out["display_name"] == "TS.BS Trần Văn Mới"
    assert (out["name"], out["room"], out["focus"]) == (body["name"], body["room"], body["focus"])
    db.expire_all()
    saved = db.get_one(Doctor, doctor.id)
    assert "tran van moi" in saved.search_text
    db.refresh(item)
    assert (item.starts_at, item.fee, item.department_id, item.status) == before
    detail = db.scalars(select(AuditLog).where(AuditLog.action == "doctor.update")).one().detail
    assert detail["room"]["new"] == "Phòng 305"
    assert_error(admin.patch(url, json={"department_id": "khong-co"}), "VALIDATION_ERROR")
    assert_error(admin.patch(url, json={"name": None}), "VALIDATION_ERROR")


def test_admin_moves_doctor_to_another_department(db, login, make_doctor):
    doctor = make_doctor()
    admin = login("admin")
    body = {
        "name": "Khoa Mới",
        "short_name": "Mới",
        "group": "Nội",
        "location": "Tầng 1",
        "description": "Mô tả",
        "symptoms": [],
    }
    department = admin.post("/api/v1/admin/departments", json=body).json()
    url = f"/api/v1/admin/doctors/{doctor.id}"
    response = admin.patch(url, json={"department_id": department["id"]})
    assert response.status_code == 200, response.json()
    assert response.json()["department"]["name"] == "Khoa Mới"
    db.expire_all()
    assert "khoa moi" in db.get_one(Doctor, doctor.id).search_text


def test_revenue_lists_receipts_voided_after_payment(db, login, an, doctor):
    item = book(
        db, an.patient, doctor, at("07:00"), status=AppointmentStatus.completed, completed_at=NOW
    )
    desk = login("receptionist")
    base = f"/api/v1/staff/appointments/{item.code}/payment"
    assert desk.post(base, json={"method": "cash"}).status_code == 201
    assert desk.post(f"{base}/void", json={"reason": "Bấm nhầm"}).status_code == 200
    body = login("admin").get("/api/v1/admin/revenue?days=1").json()
    assert (body["total"], body["receipts"], body["unpaid"]) == (0, 0, 1)
    assert (body["voided_count"], body["voided_amount"]) == (1, item.fee)
    (row,) = body["voided"]
    assert (row["code"], row["method"], row["reason"]) == (item.code, "cash", "Bấm nhầm")


def test_demo_reset_creates_paid_visits_with_results(db):
    # Lấy giờ của kế hoạch: đồng hồ test đang đứng yên, không theo độ lệch demo-reset đặt.
    now = demo.reset(db, at("08:00")).now
    db.commit()
    paid = db.scalars(select(Payment).where(Payment.status == PaymentStatus.paid)).all()
    assert len(paid) == len(demo.DEMO_VISITS) + 1
    assert {row.method for row in paid} == {"cash", "qr"}
    recent = [row for row in paid if now - row.paid_at < timedelta(days=7)]
    assert len(recent) >= len(demo.DEMO_VISITS)
    for row in paid:
        visit = db.get_one(Appointment, row.appointment_id)
        assert visit.status == AppointmentStatus.completed
        assert row.paid_at <= now and row.amount > 0
        assert db.get(VisitResult, visit.id) is not None


def test_loading_seed_again_keeps_the_admin_profile_edits(db):
    loader.load(db)
    doctor = db.get_one(Doctor, "le-minh")
    doctor.room = "Phòng 999"
    db.commit()
    loader.load(db)
    db.commit()
    db.refresh(doctor)
    assert doctor.room == "Phòng 999"
