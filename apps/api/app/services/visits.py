"""Kết quả khám, đơn thuốc và các lần khám trước. Hàm không commit."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit, clock
from app.core.errors import AppError, ErrorCode
from app.core.security import Actor
from app.enums import AppointmentStatus
from app.models import Appointment, VisitResult
from app.schemas.visit import (
    PastVisit,
    PastVisitList,
    PatientResult,
    ResultIn,
    StaffResult,
    VisitResultOut,
)
from app.services import booking, notifications, payments

# Sau khi hoàn thành, bác sĩ còn từng này thời gian để sửa lỗi ghi chép.
EDIT_WINDOW = timedelta(hours=24)
HISTORY_LIMIT = 10


def _own(db: Session, actor: Actor, code: str, *, lock: bool = False) -> Appointment:
    """Lịch của chính bác sĩ; của người khác coi như không tồn tại."""
    conditions = (
        Appointment.code == code.strip().upper(),
        Appointment.doctor_id == (actor.doctor_id or ""),
    )
    if lock:
        return booking.lock_appointment(db, *conditions)
    appointment = db.scalars(select(Appointment).where(*conditions)).one_or_none()
    if appointment is None:
        raise AppError(ErrorCode.NOT_FOUND)
    return appointment


def _can_edit(db: Session, appointment: Appointment) -> bool:
    if appointment.status == AppointmentStatus.in_progress:
        return True
    return (
        appointment.status == AppointmentStatus.completed
        and clock.now(db) - appointment.completed_at <= EDIT_WINDOW
    )


def _out(row: VisitResult | None) -> VisitResultOut | None:
    if row is None:
        return None
    return VisitResultOut(
        diagnosis=row.diagnosis,
        advice=row.advice,
        prescription=row.prescription,
        updated_at=row.updated_at,
    )


def staff_result(db: Session, actor: Actor, code: str) -> StaffResult:
    appointment = _own(db, actor, code)
    audit.log_view(db, actor, "view_result", "appointment", appointment.id)
    return StaffResult(
        result=_out(db.get(VisitResult, appointment.id)), can_edit=_can_edit(db, appointment)
    )


def save_result(db: Session, actor: Actor, code: str, body: ResultIn) -> StaffResult:
    appointment = _own(db, actor, code, lock=True)
    if not _can_edit(db, appointment):
        raise AppError(ErrorCode.INVALID_STATE, details={"status": appointment.status})
    row = db.get(VisitResult, appointment.id)
    if not (body.diagnosis or body.advice or body.prescription):
        if row:
            db.delete(row)
            row = None
    else:
        # Lấy giờ trước khi thêm dòng: truy vấn giữa chừng sẽ ghi dòng còn thiếu cột.
        now = clock.now(db)
        if row is None:
            row = VisitResult(appointment_id=appointment.id)
        row.diagnosis, row.advice = body.diagnosis, body.advice
        row.prescription = [item.model_dump() for item in body.prescription]
        row.updated_by, row.updated_at = actor.id, now
        db.add(row)
    audit.log(db, actor, "record_result", "appointment", appointment.id)
    db.flush()
    if row and appointment.status == AppointmentStatus.completed:
        notify_result(db, appointment)
    return StaffResult(result=_out(row), can_edit=True)


def notify_result(db: Session, appointment: Appointment) -> None:
    """Báo một lần cho người bệnh khi đã khám xong và có kết quả."""
    if not appointment.account_id or db.get(VisitResult, appointment.id) is None:
        return
    notifications.notify(
        db,
        appointment.account_id,
        "visit_result",
        "Đã có kết quả khám",
        f"Kết quả khám của lịch {appointment.code} đã sẵn sàng để xem.",
        booking.appointment_link(appointment.code),
        f"visit_result:{appointment.id}",
    )


def patient_result(db: Session, actor: Actor, code: str) -> PatientResult:
    appointment = db.scalars(
        select(Appointment).where(
            Appointment.code == code.strip().upper(), Appointment.account_id == actor.id
        )
    ).one_or_none()
    if appointment is None:
        raise AppError(ErrorCode.NOT_FOUND)
    if appointment.status != AppointmentStatus.completed:
        return PatientResult(result=None)
    return PatientResult(result=_out(db.get(VisitResult, appointment.id)))


def history(db: Session, actor: Actor, code: str) -> PastVisitList:
    """Các lần khám xong trước đó của người này với chính bác sĩ đang xem."""
    current = _own(db, actor, code)
    rows = db.scalars(
        select(Appointment)
        .where(
            Appointment.patient_id == current.patient_id,
            Appointment.doctor_id == current.doctor_id,
            Appointment.status == AppointmentStatus.completed,
            Appointment.starts_at < current.starts_at,
        )
        .order_by(Appointment.starts_at.desc())
        .limit(HISTORY_LIMIT)
    ).all()
    audit.log_view(db, actor, "view_history", "appointment", current.id)
    ids = [row.id for row in rows]
    services = payments.service_lines(db, ids)
    results = {
        row.appointment_id: row
        for row in db.scalars(select(VisitResult).where(VisitResult.appointment_id.in_(ids)))
    }
    return PastVisitList(
        items=[
            PastVisit(
                code=row.code,
                starts_at=row.starts_at,
                reason=row.reason,
                doctor_note=row.doctor_note,
                services=services.get(row.id, []),
                result=_out(results.get(row.id)),
            )
            for row in rows
        ]
    )
