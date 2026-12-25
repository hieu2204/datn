"""Tiện ích dùng chung cho test gói 1."""

import re
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import VN_TZ
from app.enums import AppointmentStatus, Channel
from app.models import Appointment, Doctor, Outbox, Patient, new_id


def vn(text: str) -> datetime:
    """vn("2026-12-23 09:00") → giờ Việt Nam."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=VN_TZ)


def add_appointment(
    db: Session,
    patient: Patient,
    doctor: Doctor,
    starts_at: datetime,
    status: str = "confirmed",
    **fields: Any,
) -> Appointment:
    values = {
        "code": f"BK-{starts_at:%Y%m%d}-{new_id()[:6]}",
        "account_id": patient.account_id,
        "department_id": doctor.department_id,
        "ends_at": starts_at + timedelta(minutes=15),
        "channel": Channel.web,
        "use_bhyt": False,
        "fee": doctor.fee,
        "remind_email": False,
        "qr_token": new_id(),
        "created_at": starts_at - timedelta(days=1),
        "updated_at": starts_at - timedelta(days=1),
        "scheduled_at": starts_at - timedelta(days=1),
    } | fields
    appointment = Appointment(
        id=new_id(),
        patient_id=patient.id,
        doctor_id=doctor.id,
        starts_at=starts_at,
        status=AppointmentStatus(status),
        **values,
    )
    db.add(appointment)
    db.commit()
    return appointment


def mails(db: Session, email: str) -> list[Outbox]:
    db.rollback()
    return list(
        db.scalars(select(Outbox).where(Outbox.to_email == email).order_by(Outbox.created_at))
    )


def last_code(db: Session, email: str) -> str:
    """Mã OTP trong thư mới nhất."""
    letter = [mail for mail in mails(db, email) if mail.kind == "otp"][-1]
    return re.search(r"\b\d{6}\b", letter.text)[0]


def wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"
