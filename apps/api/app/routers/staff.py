"""Lễ tân và bác sĩ (gói 2)."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.db import Db, DbRoute
from app.core.permissions import DoctorActor, ReceptionistActor, StaffActor
from app.enums import AppointmentStatus
from app.schemas.base import DateStr, Paging
from app.schemas.staff import (
    CancelVisitIn,
    CheckInIn,
    CounterBookingIn,
    DoctorsSchedule,
    MyWeek,
    NoteIn,
    PatientPhone,
    QueueOut,
    RescheduleVisitIn,
    StaffAppointment,
    StaffAppointmentList,
    StaffAppointmentPage,
    StaffPatientDetail,
    StaffPatientList,
    StaffSearchIn,
)
from app.services import staff
from app.services.booking import run_transaction

router = APIRouter(prefix="/staff", tags=["staff"], route_class=DbRoute)


@router.get("/appointments")
def list_day_appointments(
    actor: StaffActor,
    db: Db,
    paging: Paging,
    date: DateStr | None = None,
    doctor_id: str | None = None,
    status: AppointmentStatus | None = None,
) -> StaffAppointmentPage:
    # Mở giao dịch vì có ghi nhật ký xem.
    with db.begin():
        return staff.list_day(db, actor, date, doctor_id, status, paging.page, paging.page_size)


@router.get("/attention")
def list_attention(actor: ReceptionistActor, db: Db) -> StaffAppointmentList:
    with db.begin():
        return StaffAppointmentList(items=staff.list_attention(db, actor))


@router.post("/appointments/search")
def search_appointments(
    actor: ReceptionistActor, db: Db, body: StaffSearchIn
) -> StaffAppointmentList:
    with db.begin():
        return StaffAppointmentList(items=staff.search_appointments(db, actor, body.q))


@router.get("/appointments/{code}")
def get_staff_appointment(actor: StaffActor, db: Db, code: str) -> StaffAppointment:
    with db.begin():
        return staff.get_appointment(db, actor, code)


@router.post("/appointments", status_code=201)
def book_at_counter(actor: ReceptionistActor, db: Db, body: CounterBookingIn) -> StaffAppointment:
    return run_transaction(db, lambda: staff.book_at_counter(db, actor, body))


@router.post("/check-in")
def check_in(actor: ReceptionistActor, db: Db, body: CheckInIn) -> StaffAppointment:
    return run_transaction(db, lambda: staff.check_in(db, actor, body.qr_token or body.code))


@router.post("/appointments/{code}/cancel")
def cancel_visit(
    actor: ReceptionistActor, db: Db, code: str, body: CancelVisitIn
) -> StaffAppointment:
    return run_transaction(db, lambda: staff.cancel_visit(db, actor, code, body.reason))


@router.post("/appointments/{code}/reschedule")
def reschedule_visit(
    actor: ReceptionistActor, db: Db, code: str, body: RescheduleVisitIn
) -> StaffAppointment:
    return run_transaction(db, lambda: staff.reschedule_visit(db, actor, code, body))


@router.post("/appointments/{code}/start")
def start_visit(actor: StaffActor, db: Db, code: str) -> StaffAppointment:
    return run_transaction(db, lambda: staff.start_visit(db, actor, code))


@router.put("/appointments/{code}/note")
def save_note(actor: DoctorActor, db: Db, code: str, body: NoteIn) -> StaffAppointment:
    return run_transaction(db, lambda: staff.save_note(db, actor, code, body.doctor_note))


@router.post("/appointments/{code}/complete")
def complete_visit(actor: DoctorActor, db: Db, code: str, body: NoteIn) -> StaffAppointment:
    return run_transaction(db, lambda: staff.complete_visit(db, actor, code, body.doctor_note))


@router.get("/queue")
def get_queue(actor: ReceptionistActor, db: Db, doctor_id: str | None = None) -> QueueOut:
    with db.begin():
        return staff.get_queue(db, actor, doctor_id)


@router.post("/patients/search")
def search_patients(actor: ReceptionistActor, db: Db, body: StaffSearchIn) -> StaffPatientList:
    with db.begin():
        return StaffPatientList(items=staff.search_patients(db, actor, body.q))


@router.get("/patients/{patient_id}")
def get_staff_patient(actor: ReceptionistActor, db: Db, patient_id: str) -> StaffPatientDetail:
    with db.begin():
        return staff.get_patient(db, actor, patient_id)


@router.post("/patients/{patient_id}/phone")
def reveal_phone(actor: ReceptionistActor, db: Db, patient_id: str) -> PatientPhone:
    with db.begin():
        return staff.reveal_phone(db, actor, patient_id)


@router.get("/doctors-schedule")
def get_doctors_schedule(
    actor: ReceptionistActor,
    db: Db,
    date: DateStr | None = None,
    department_id: str | None = None,
) -> DoctorsSchedule:
    return staff.doctors_schedule(db, date, department_id)


@router.get("/my-week")
def get_my_week(
    actor: DoctorActor,
    db: Db,
    date_from: Annotated[DateStr | None, Query(alias="from")] = None,
) -> MyWeek:
    return staff.my_week(db, actor, date_from)
