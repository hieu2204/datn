"""Hồ sơ người khám của tài khoản bệnh nhân."""

from collections.abc import Iterable, Sequence
from datetime import date

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core import clock, settings_store
from app.core.errors import AppError, ErrorCode
from app.core.masking import mask_bhyt, mask_phone
from app.core.security import Actor
from app.enums import AppointmentStatus, Relation
from app.models import Account, Appointment, Patient, new_id
from app.schemas.account import PatientCreate, PatientList, PatientOut, PatientUpdate
from app.services.catalog import invalid

ONLY_ONE_SELF = "Tài khoản đã có hồ sơ của bản thân"


def age_on(dob: date, today: date) -> int:
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _upcoming_counts(db: Session, patient_ids: Sequence[str]) -> dict[str, int]:
    rows = db.execute(
        select(Appointment.patient_id, func.count())
        .where(
            Appointment.patient_id.in_(patient_ids),
            Appointment.status == AppointmentStatus.confirmed,
            Appointment.starts_at > clock.now(db),
        )
        .group_by(Appointment.patient_id)
    )
    return {patient_id: count for patient_id, count in rows}


def to_out(db: Session, patients: Sequence[Patient]) -> list[PatientOut]:
    today = clock.today(db)
    counts = _upcoming_counts(db, [patient.id for patient in patients])
    return [
        PatientOut(
            id=patient.id,
            full_name=patient.full_name,
            relation=patient.relation,
            dob=patient.dob,
            age=age_on(patient.dob, today),
            gender=patient.gender,
            phone_masked=mask_phone(patient.phone),
            bhyt_masked=patient.bhyt_masked,
            upcoming_count=counts.get(patient.id, 0),
        )
        for patient in patients
    ]


def contact_phones(db: Session, patients: Iterable[Patient]) -> dict[str, str | None]:
    """Số để bệnh viện gọi: số trên hồ sơ, hồ sơ không có thì số của tài khoản."""
    phones = {patient.id: patient.phone for patient in patients}
    missing = [patient_id for patient_id, phone in phones.items() if not phone]
    if missing:
        rows = db.execute(
            select(Patient.id, Account.phone)
            .join(Account, Account.id == Patient.account_id)
            .where(Patient.id.in_(missing))
        )
        phones |= {patient_id: phone for patient_id, phone in rows}
    return phones


def _active(db: Session, account_id: str) -> list[Patient]:
    patients = db.scalars(
        select(Patient)
        .where(Patient.account_id == account_id, Patient.deleted_at.is_(None))
        .order_by(Patient.created_at, Patient.id)
    )
    return sorted(patients, key=lambda patient: patient.relation != Relation.self)


def list_patients(db: Session, actor: Actor) -> PatientList:
    return PatientList(
        items=to_out(db, _active(db, actor.id)),
        limit=settings_store.get(db, "booking.max_patient_profiles"),
    )


def _lock_account(db: Session, actor: Actor) -> None:
    # Cùng thứ tự khóa với đặt lịch, nên không xóa được hồ sơ giữa lúc đang xác nhận lịch cho nó.
    db.execute(select(Account.id).where(Account.id == actor.id).with_for_update())


def _find(db: Session, actor: Actor, patient_id: str) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None or patient.account_id != actor.id or patient.deleted_at:
        raise AppError(ErrorCode.NOT_FOUND)
    return patient


def _check_dob(db: Session, dob: date) -> None:
    if dob > clock.today(db):
        raise invalid("dob", "Ngày sinh không được ở tương lai")


def create_patient(db: Session, actor: Actor, body: PatientCreate) -> PatientOut:
    _lock_account(db, actor)
    _check_dob(db, body.dob)
    existing = _active(db, actor.id)
    limit = settings_store.get(db, "booking.max_patient_profiles")
    if len(existing) >= limit:
        raise AppError(ErrorCode.LIMIT_PROFILES, details={"limit": limit})
    if body.relation == Relation.self and any(p.relation == Relation.self for p in existing):
        raise invalid("relation", ONLY_ONE_SELF)
    patient = Patient(
        id=new_id(),
        account_id=actor.id,
        bhyt_masked=mask_bhyt(body.bhyt_number),
        created_by=actor.id,
        created_at=clock.now(db),
        **body.model_dump(exclude={"bhyt_number"}),
    )
    if patient.relation == Relation.self and not patient.phone:
        patient.phone = db.scalar(select(Account.phone).where(Account.id == actor.id))
    db.add(patient)
    db.flush()
    return to_out(db, [patient])[0]


def update_patient(db: Session, actor: Actor, patient_id: str, body: PatientUpdate) -> PatientOut:
    _lock_account(db, actor)
    patient = _find(db, actor, patient_id)
    changes = body.model_dump(exclude_unset=True)
    if "dob" in changes:
        _check_dob(db, changes["dob"])
    relation = changes.get("relation", patient.relation)
    if relation != patient.relation:
        if patient.relation == Relation.self:
            raise invalid("relation", "Không đổi được quan hệ của hồ sơ bản thân")
        if relation == Relation.self and any(
            item.relation == Relation.self for item in _active(db, actor.id)
        ):
            raise invalid("relation", ONLY_ONE_SELF)
    if "bhyt_number" in changes:
        patient.bhyt_masked = mask_bhyt(changes.pop("bhyt_number"))
    for name, value in changes.items():
        setattr(patient, name, value)
    db.flush()
    return to_out(db, [patient])[0]


def delete_patient(db: Session, actor: Actor, patient_id: str) -> None:
    _lock_account(db, actor)
    patient = _find(db, actor, patient_id)
    if patient.relation == Relation.self:
        raise AppError(ErrorCode.INVALID_STATE, "Không thể xóa hồ sơ của chính bạn.")
    now = clock.now(db)
    in_use = db.scalar(
        select(Appointment.id)
        .where(
            Appointment.patient_id == patient.id,
            or_(
                and_(
                    Appointment.status == AppointmentStatus.confirmed, Appointment.starts_at > now
                ),
                Appointment.status.in_(
                    (AppointmentStatus.checked_in, AppointmentStatus.in_progress)
                ),
            ),
        )
        .limit(1)
    )
    if in_use:
        raise AppError(ErrorCode.PATIENT_IN_USE)
    patient.deleted_at = now
