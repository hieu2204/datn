"""Lịch hẹn của bệnh nhân (gói 2)."""

from fastapi import APIRouter, Response

from app.core.db import Db, DbRoute
from app.core.permissions import PatientActor
from app.models import Appointment
from app.schemas.base import Paging
from app.schemas.booking import (
    AppointmentCreate,
    AppointmentDetail,
    AppointmentOut,
    AppointmentPage,
    AppointmentTab,
    CancelIn,
    RescheduleIn,
    VisitQueue,
)
from app.schemas.payment import PaymentView
from app.schemas.visit import NotifyEarlierIn, PatientResult
from app.services import booking, payments, visits

router = APIRouter(prefix="/appointments", tags=["appointments"], route_class=DbRoute)


@router.post(
    "",
    status_code=201,
    responses={200: {"model": AppointmentOut, "description": "Đã xác nhận trước đó"}},
)
def confirm_appointment(
    actor: PatientActor, db: Db, body: AppointmentCreate, response: Response
) -> AppointmentOut:
    appointment, created = booking.run_transaction(
        db,
        lambda: booking.confirm_hold(
            db,
            actor,
            body.hold_id,
            body.patient_id,
            reason=body.reason,
            use_bhyt=body.use_bhyt,
            remind_email=body.remind_email,
            conversation_id=body.conversation_id,
        ),
    )
    if not created:
        response.status_code = 200
    return appointment


@router.get("")
def list_appointments(
    actor: PatientActor, db: Db, paging: Paging, tab: AppointmentTab = AppointmentTab.upcoming
) -> AppointmentPage:
    return booking.list_my_appointments(db, actor, tab, paging.page, paging.page_size)


@router.get("/{code}")
def get_appointment(actor: PatientActor, db: Db, code: str) -> AppointmentDetail:
    appointment, now = booking.get_my_appointment(db, actor, code)
    return AppointmentDetail(**dict(appointment), server_now=now)


@router.get("/{code}/queue")
def get_visit_queue(actor: PatientActor, db: Db, code: str) -> VisitQueue:
    return booking.get_my_queue(db, actor, code)


@router.get("/{code}/payment")
def get_my_receipt(actor: PatientActor, db: Db, code: str) -> PaymentView:
    def find(session):
        return booking.lock_appointment(
            session, Appointment.code == code.strip().upper(), Appointment.account_id == actor.id
        )

    payments.refresh_appointment(db, find)
    with db.begin():
        return payments.view(db, find(db), for_patient=True)


@router.post("/{code}/cancel")
def cancel_appointment(actor: PatientActor, db: Db, code: str, body: CancelIn) -> AppointmentOut:
    return booking.run_transaction(
        db, lambda: booking.cancel_appointment(db, actor, code, body.reason)
    )


@router.post("/{code}/reschedule")
def reschedule_appointment(
    actor: PatientActor, db: Db, code: str, body: RescheduleIn
) -> AppointmentOut:
    return booking.run_transaction(
        db, lambda: booking.reschedule_appointment(db, actor, code, body.hold_id)
    )


@router.get("/{code}/result")
def get_appointment_result(actor: PatientActor, db: Db, code: str) -> PatientResult:
    return visits.patient_result(db, actor, code)


@router.put("/{code}/notify-earlier")
def set_notify_earlier(
    actor: PatientActor, db: Db, code: str, body: NotifyEarlierIn
) -> AppointmentOut:
    return booking.run_transaction(
        db, lambda: booking.set_notify_earlier(db, actor, code, body.enabled)
    )
