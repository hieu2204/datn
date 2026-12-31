"""Lễ tân và bác sĩ (gói 2)."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.db import Db, DbRoute
from app.core.permissions import DoctorActor, ReceptionistActor, StaffActor
from app.enums import AppointmentStatus
from app.schemas.base import DateStr, Paging
from app.schemas.payment import PaymentIn, PaymentView, ServicesIn, VoidIn
from app.schemas.staff import (
    BillingList,
    CancelVisitIn,
    CheckInIn,
    CounterBookingIn,
    DoctorsSchedule,
    MyWeek,
    NoShowFixIn,
    NoteIn,
    PatientPhone,
    QueueOut,
    RescheduleVisitIn,
    StaffAppointment,
    StaffAppointmentList,
    StaffAppointmentPage,
    StaffPatientDetail,
    StaffPatientList,
    StaffPatientUpdate,
    StaffSearchIn,
)
from app.schemas.visit import AccountHolder, LinkAccountIn, PastVisitList, ResultIn, StaffResult
from app.services import payments, staff, visits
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


@router.post("/appointments/{code}/arrived")
def restore_arrival(
    actor: ReceptionistActor, db: Db, code: str, body: NoShowFixIn
) -> StaffAppointment:
    return run_transaction(db, lambda: staff.restore_arrival(db, actor, code, body.reason))


@router.post("/appointments/{code}/excuse-no-show")
def excuse_no_show(
    actor: ReceptionistActor, db: Db, code: str, body: NoShowFixIn
) -> StaffAppointment:
    return run_transaction(db, lambda: staff.excuse_no_show(db, actor, code, body.reason))


@router.post("/appointments/{code}/start")
def start_visit(actor: StaffActor, db: Db, code: str) -> StaffAppointment:
    return run_transaction(db, lambda: staff.start_visit(db, actor, code))


@router.put("/appointments/{code}/note")
def save_note(actor: DoctorActor, db: Db, code: str, body: NoteIn) -> StaffAppointment:
    return run_transaction(db, lambda: staff.save_note(db, actor, code, body.doctor_note))


@router.post("/appointments/{code}/complete")
def complete_visit(actor: DoctorActor, db: Db, code: str, body: NoteIn) -> StaffAppointment:
    return run_transaction(db, lambda: staff.complete_visit(db, actor, code, body.doctor_note))


@router.put("/appointments/{code}/services")
def save_services(actor: DoctorActor, db: Db, code: str, body: ServicesIn) -> StaffAppointment:
    return run_transaction(db, lambda: staff.save_services(db, actor, code, body.items))


@router.get("/payments")
def list_billing(
    actor: ReceptionistActor, db: Db, date: DateStr | None = None, unpaid: bool = False
) -> BillingList:
    with db.begin():
        return staff.list_billing(db, actor, date, unpaid)


@router.get("/appointments/{code}/payment")
def get_receipt(actor: ReceptionistActor, db: Db, code: str) -> PaymentView:
    find = staff.locked_visit(actor, code)
    payments.refresh_appointment(db, find)
    with db.begin():
        return payments.view(db, find(db))


@router.post("/appointments/{code}/payment", status_code=201)
def create_receipt(actor: ReceptionistActor, db: Db, code: str, body: PaymentIn) -> PaymentView:
    return payments.create_receipt(db, actor, staff.locked_visit(actor, code), body)


@router.post("/appointments/{code}/payment/cancel")
def cancel_receipt(actor: ReceptionistActor, db: Db, code: str) -> PaymentView:
    return payments.cancel_qr(db, actor, staff.locked_visit(actor, code))


@router.post("/appointments/{code}/payment/void")
def void_receipt(actor: ReceptionistActor, db: Db, code: str, body: VoidIn) -> PaymentView:
    find = staff.locked_visit(actor, code)
    return run_transaction(db, lambda: payments.void_cash(db, actor, find(db), body.reason))


@router.get("/appointments/{code}/result")
def get_visit_result(actor: DoctorActor, db: Db, code: str) -> StaffResult:
    with db.begin():
        return visits.staff_result(db, actor, code)


@router.put("/appointments/{code}/result")
def save_visit_result(actor: DoctorActor, db: Db, code: str, body: ResultIn) -> StaffResult:
    return run_transaction(db, lambda: visits.save_result(db, actor, code, body))


@router.get("/appointments/{code}/history")
def get_visit_history(actor: DoctorActor, db: Db, code: str) -> PastVisitList:
    with db.begin():
        return visits.history(db, actor, code)


@router.post("/patients/{patient_id}/link")
def link_patient(
    actor: ReceptionistActor, db: Db, patient_id: str, body: LinkAccountIn
) -> StaffPatientDetail:
    # Chỉ gửi yêu cầu; quản trị viên duyệt ở /admin/link-requests mới gắn vào tài khoản.
    return run_transaction(db, lambda: staff.request_link(db, actor, patient_id, body.email))


@router.delete("/patients/{patient_id}/link")
def unlink_patient(actor: ReceptionistActor, db: Db, patient_id: str) -> StaffPatientDetail:
    return run_transaction(db, lambda: staff.unlink_account(db, actor, patient_id))


@router.post("/accounts/lookup")
def lookup_account(actor: ReceptionistActor, db: Db, body: LinkAccountIn) -> AccountHolder:
    with db.begin():
        return staff.find_account_holder(db, actor, body.email)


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


@router.patch("/patients/{patient_id}")
def update_staff_patient(
    actor: ReceptionistActor, db: Db, patient_id: str, body: StaffPatientUpdate
) -> StaffPatientDetail:
    return run_transaction(db, lambda: staff.update_patient(db, actor, patient_id, body))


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
