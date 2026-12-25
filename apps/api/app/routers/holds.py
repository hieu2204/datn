"""Giữ chỗ (gói 2)."""

from fastapi import APIRouter, Response

from app.core import clock
from app.core.db import Db, DbRoute
from app.core.permissions import PatientActor
from app.schemas.booking import CurrentHold, HoldIn, HoldOut
from app.services import booking

router = APIRouter(prefix="/holds", tags=["holds"], route_class=DbRoute)


@router.post("", status_code=201, responses={200: {"model": HoldOut, "description": "Giữ chỗ cũ"}})
def create_hold(actor: PatientActor, db: Db, body: HoldIn, response: Response) -> HoldOut:
    hold, created = booking.run_transaction(
        db,
        lambda: booking.create_hold(
            db,
            actor,
            body.doctor_id,
            body.starts_at,
            replace=body.replace,
            for_appointment_code=body.for_appointment_code,
        ),
    )
    if not created:
        response.status_code = 200
    return hold


@router.get("/current")
def get_current_hold(actor: PatientActor, db: Db) -> CurrentHold:
    return CurrentHold(hold=booking.get_current_hold(db, actor), server_now=clock.now(db))


@router.delete("/{hold_id}", status_code=204)
def delete_hold(actor: PatientActor, db: Db, hold_id: str) -> None:
    with db.begin():
        booking.release_hold(db, actor, hold_id)
