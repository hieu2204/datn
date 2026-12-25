"""Hằng số và hàm nhỏ dùng chung cho test gói 2."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta
from threading import Barrier
from uuid import uuid4

from app.core.clock import VN_TZ
from app.enums import AppointmentStatus, Channel
from app.models import Appointment, SlotClaim

TODAY = date(2026, 12, 24)  # thứ Năm


def at(clock_time: str, days: int = 0, seconds: int = 0) -> datetime:
    """at("09:00", 1) → 09:00 ngày mai theo giờ Việt Nam."""
    moment = datetime.combine(TODAY + timedelta(days=days), time.fromisoformat(clock_time), VN_TZ)
    return moment + timedelta(seconds=seconds)


NOW = at("07:40")


def assert_error(response, code: str, /, **details):
    body = response.json()
    assert body.get("code") == code, (response.status_code, body)
    for key, value in details.items():
        assert body["details"][key] == value
    return body


def book(db, patient, doctor, starts_at, **fields) -> Appointment:
    """Đặt thẳng một lịch cùng ô giờ của nó vào CSDL."""
    values = {
        "code": f"BK-{uuid4().hex[:12].upper()}",
        "status": AppointmentStatus.confirmed,
        "channel": Channel.web,
        "use_bhyt": False,
        "remind_email": True,
        "scheduled_at": NOW - timedelta(days=5),
    } | fields
    appointment = Appointment(
        id=uuid4().hex,
        patient_id=patient.id,
        account_id=patient.account_id,
        doctor_id=doctor.id,
        department_id=doctor.department_id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=15),
        fee=doctor.fee,
        qr_token=uuid4().hex,
        created_at=NOW - timedelta(days=5),
        updated_at=NOW - timedelta(days=5),
        **values,
    )
    db.add(appointment)
    db.flush()
    if appointment.status != AppointmentStatus.cancelled:
        db.add(
            SlotClaim(
                doctor_id=doctor.id,
                starts_at=starts_at,
                hold_id=uuid4().hex,
                account_id=patient.account_id,
                appointment_id=appointment.id,
                created_at=NOW,
            )
        )
    db.commit()
    return appointment


def together(calls):
    """Chạy mọi hàm trong `calls` cùng lúc, mỗi hàm một luồng, trả kết quả theo thứ tự."""
    barrier = Barrier(len(calls))

    def run(call):
        barrier.wait(timeout=30)
        return call()

    with ThreadPoolExecutor(len(calls)) as pool:
        return [future.result(timeout=60) for future in [pool.submit(run, c) for c in calls]]
