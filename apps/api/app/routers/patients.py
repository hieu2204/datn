"""Hồ sơ người khám của bệnh nhân (gói 1)."""

from fastapi import APIRouter

from app.core.db import Db, DbRoute
from app.core.permissions import PatientActor
from app.schemas.account import PatientCreate, PatientList, PatientOut, PatientUpdate
from app.services import patients

router = APIRouter(prefix="/patients", tags=["patients"], route_class=DbRoute)


@router.get("")
def list_patients(actor: PatientActor, db: Db) -> PatientList:
    return patients.list_patients(db, actor)


@router.post("", status_code=201)
def create_patient(actor: PatientActor, db: Db, body: PatientCreate) -> PatientOut:
    with db.begin():
        return patients.create_patient(db, actor, body)


@router.patch("/{patient_id}")
def update_patient(actor: PatientActor, db: Db, patient_id: str, body: PatientUpdate) -> PatientOut:
    with db.begin():
        return patients.update_patient(db, actor, patient_id, body)


@router.delete("/{patient_id}", status_code=204)
def delete_patient(actor: PatientActor, db: Db, patient_id: str) -> None:
    with db.begin():
        patients.delete_patient(db, actor, patient_id)
