"""Đưa CSDL về trạng thái đầu buổi demo (hợp đồng mục 12)."""

from datetime import datetime, timedelta
from math import ceil

from sqlalchemy import delete, insert
from sqlalchemy.orm import Session

from app.core import clock
from app.core.settings_store import SLOT_MINUTES
from app.enums import AppointmentStatus, Channel, EventType, Role
from app.models import (
    Account,
    AiUsage,
    Appointment,
    AppointmentEvent,
    Base,
    BookingCounter,
    Doctor,
    DoctorLeave,
    Patient,
    SlotClaim,
    new_id,
)
from app.seed import loader
from app.seed.timeline import Plan, Planned, build

SLOT = timedelta(minutes=SLOT_MINUTES)
NO_SHOW_AFTER = timedelta(minutes=30)
LOCK = timedelta(days=30)


def reset(db: Session, real_now: datetime | None = None) -> Plan:
    """Xóa sạch rồi nạp lại trong giao dịch hiện tại. `real_now` để test giả ngày chạy."""
    for table in reversed(Base.metadata.sorted_tables):
        # Tiền đã trả cho Claude là thật, xóa đi thì ngân sách tháng sai.
        if table is not AiUsage.__table__:
            db.execute(delete(table))
    plan = build(clock.to_vn(real_now or clock.real_now()).date())
    clock.set_offset(db, ceil((plan.now - clock.real_now()).total_seconds()))
    loader.load(db)
    _leaves(db, plan)
    _appointments(db, plan)
    db.execute(
        insert(BookingCounter),
        [{"date": day, "last_no": last_no} for day, last_no in plan.counters.items()],
    )
    return plan


def _leaves(db: Session, plan: Plan) -> None:
    db.add_all(
        DoctorLeave(**leave, created_by="acc-admin", created_at=plan.now) for leave in plan.leaves
    )


def _appointments(db: Session, plan: Plan) -> None:
    lock_from: dict[str, datetime] = {}
    for item in plan.appointments:
        patient = db.get_one(Patient, item.patient_id)
        doctor = db.get_one(Doctor, item.doctor_id)
        appointment = _appointment(item, patient, doctor)
        db.add(appointment)
        db.flush()
        db.add_all(_events(item, appointment))
        if appointment.status != AppointmentStatus.cancelled:
            db.add(
                SlotClaim(
                    doctor_id=doctor.id,
                    starts_at=appointment.starts_at,
                    hold_id=appointment.hold_id or new_id(),
                    account_id=appointment.account_id,
                    appointment_id=appointment.id,
                    expires_at=None,
                    created_at=appointment.scheduled_at,
                )
            )
        if appointment.status == AppointmentStatus.no_show and patient.account_id:
            marked_at = item.starts_at + NO_SHOW_AFTER + timedelta(minutes=1)
            latest = lock_from.get(patient.account_id, marked_at)
            lock_from[patient.account_id] = max(latest, marked_at)
    # Chỉ acc-khoa có lịch vắng (validate_seed kiểm đúng 3 lần trong 90 ngày).
    for account_id, marked_at in lock_from.items():
        db.get_one(Account, account_id).booking_locked_until = marked_at + LOCK
    db.flush()


def _appointment(item: Planned, patient: Patient, doctor: Doctor) -> Appointment:
    start = item.starts_at
    status = AppointmentStatus(item.status)
    arrived = status in (AppointmentStatus.completed, AppointmentStatus.checked_in)
    done = status == AppointmentStatus.completed
    cancelled_at = None
    if status == AppointmentStatus.cancelled:
        cancelled_at = item.created_at + (start - item.created_at) / 3
    scheduled_at = item.created_at + timedelta(days=1) if item.moved_from else item.created_at
    return Appointment(
        id=new_id(),
        code=item.code,
        hold_id=None if item.channel == Channel.counter else new_id(),
        patient_id=patient.id,
        account_id=patient.account_id,
        doctor_id=doctor.id,
        department_id=doctor.department_id,
        starts_at=start,
        ends_at=start + SLOT,
        status=status,
        channel=Channel(item.channel),
        reason=item.reason,
        use_bhyt=bool(patient.bhyt_masked) and doctor.accepts_bhyt,
        fee=doctor.fee,
        reschedule_count=1 if item.moved_from else 0,
        remind_email=patient.account_id is not None,
        qr_token=new_id(),
        doctor_note=item.doctor_note,
        cancel_reason=item.cancel_reason,
        created_by="acc-letan" if item.channel == Channel.counter else patient.account_id,
        created_at=item.created_at,
        updated_at=scheduled_at,
        scheduled_at=scheduled_at,
        checked_in_at=start - timedelta(minutes=22) if arrived else None,
        started_at=start + timedelta(minutes=1) if done else None,
        completed_at=start + timedelta(minutes=13) if done else None,
        cancelled_at=cancelled_at,
    )


def _events(item: Planned, appointment: Appointment) -> list[AppointmentEvent]:
    booker = (
        ("acc-letan", Role.receptionist)
        if appointment.channel == Channel.counter
        else (appointment.account_id, Role.patient)
    )
    front_desk = ("acc-letan", Role.receptionist)
    # Chỉ hai bác sĩ có tài khoản mẫu; lịch của bác sĩ khác để trống người thao tác.
    accounts = {"le-minh": "acc-bs-minh", "nguyen-lan": "acc-bs-lan"}
    doctor = (accounts.get(appointment.doctor_id), Role.doctor)
    confirmed, checked_in = AppointmentStatus.confirmed, AppointmentStatus.checked_in
    in_progress = AppointmentStatus.in_progress

    steps = [(EventType.created, None, confirmed, booker, item.created_at, {})]
    if item.moved_from:
        moved = {
            "old_starts_at": clock.vn_iso(item.moved_from),
            "new_starts_at": clock.vn_iso(item.starts_at),
        }
        steps.append(
            (EventType.rescheduled, confirmed, confirmed, booker, appointment.scheduled_at, moved)
        )
    if appointment.checked_in_at:
        steps.append(
            (EventType.checked_in, confirmed, checked_in, front_desk, appointment.checked_in_at, {})
        )
    if appointment.completed_at:
        completed = AppointmentStatus.completed
        steps += [
            (EventType.started, checked_in, in_progress, doctor, appointment.started_at, {}),
            (EventType.completed, in_progress, completed, doctor, appointment.completed_at, {}),
        ]
    if appointment.cancelled_at:
        cancelled = AppointmentStatus.cancelled
        steps.append(
            (EventType.cancelled, confirmed, cancelled, booker, appointment.cancelled_at, {})
        )
    if appointment.status == AppointmentStatus.no_show:
        at = item.starts_at + NO_SHOW_AFTER + timedelta(minutes=1)
        steps.append(
            (EventType.no_show, confirmed, AppointmentStatus.no_show, (None, None), at, {})
        )
    return [
        AppointmentEvent(
            appointment_id=appointment.id,
            type=kind,
            from_status=before,
            to_status=after,
            actor_id=actor[0],
            actor_role=actor[1],
            data=data,
            at=at,
        )
        for kind, before, after, actor, at, data in steps
    ]
