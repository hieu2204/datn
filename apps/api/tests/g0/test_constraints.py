"""CSDL tự chặn trùng lịch, giữ chỗ lệch lưới và giữ nhiều chỗ."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.enums import AppointmentStatus, Channel
from app.models import Appointment, SlotClaim

NINE = datetime(2026, 12, 24, 2, 0, tzinfo=UTC)  # 09:00 giờ Việt Nam


@pytest.fixture
def world(db, make_account, make_doctor, make_patient):
    account = make_account()
    return {
        "account": account,
        "doctor": make_doctor(),
        "other_doctor": make_doctor("nguyen-lan", name="Nguyễn Lan"),
        "patient": make_patient(account),
        "other_patient": make_patient(account, full_name="Trần Thị Hoa"),
    }


def appointment(world, *, doctor="doctor", patient="patient", starts_at=NINE, status="confirmed"):
    return Appointment(
        code=uuid4().hex,
        patient_id=world[patient].id,
        account_id=world["account"].id,
        doctor_id=world[doctor].id,
        department_id="tim-mach",
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=15),
        status=AppointmentStatus(status),
        channel=Channel.web,
        use_bhyt=False,
        fee=300_000,
        remind_email=True,
        qr_token=uuid4().hex,
        created_at=NINE,
        updated_at=NINE,
        scheduled_at=NINE,
    )


def claim(world, *, doctor="doctor", account=True, starts_at=NINE, held=True):
    return SlotClaim(
        doctor_id=world[doctor].id,
        starts_at=starts_at,
        hold_id=uuid4().hex,
        account_id=world["account"].id if account else None,
        expires_at=NINE if held else None,
        created_at=NINE,
    )


def assert_rejected(db, row, constraint: str):
    db.add(row)
    with pytest.raises(IntegrityError) as error:
        db.commit()
    assert error.value.orig.diag.constraint_name == constraint
    db.rollback()


def test_same_doctor_same_time_rejected(db, world):
    db.add(appointment(world))
    db.commit()
    assert_rejected(db, appointment(world, patient="other_patient"), "uq_appointments_doctor_slot")


@pytest.mark.parametrize("status", ["checked_in", "in_progress", "completed", "no_show"])
def test_every_live_status_blocks_the_slot(db, world, status):
    db.add(appointment(world, status=status))
    db.commit()
    assert_rejected(db, appointment(world, patient="other_patient"), "uq_appointments_doctor_slot")


def test_same_patient_same_time_rejected(db, world):
    db.add(appointment(world))
    db.commit()
    assert_rejected(db, appointment(world, doctor="other_doctor"), "uq_appointments_patient_slot")


def test_cancelled_appointment_frees_the_slot(db, world):
    db.add(appointment(world, status="cancelled"))
    db.commit()
    db.add(appointment(world))
    db.commit()


def test_doctor_has_one_visit_in_progress(db, world):
    db.add(appointment(world, status="in_progress"))
    db.commit()
    later = appointment(
        world,
        patient="other_patient",
        starts_at=NINE + timedelta(minutes=15),
        status="in_progress",
    )
    assert_rejected(db, later, "uq_appointments_doctor_in_progress")


@pytest.mark.parametrize("offset", [timedelta(minutes=5), timedelta(minutes=14, seconds=59)])
def test_claim_off_grid_rejected(db, world, offset):
    row = claim(world, starts_at=NINE + offset)
    assert_rejected(db, row, "ck_slot_claims_slot_grid_15_minutes")


def test_claim_same_slot_rejected(db, world):
    db.add(claim(world))
    db.commit()
    db.expunge_all()
    assert_rejected(db, claim(world, account=False), "pk_slot_claims")


def test_account_holds_one_slot_but_books_many(db, world):
    db.add(claim(world))
    db.commit()
    second = {"doctor": "other_doctor", "starts_at": NINE + timedelta(minutes=30)}
    assert_rejected(db, claim(world, **second), "uq_slot_claims_one_hold_per_account")
    db.add(claim(world, held=False, **second))
    db.commit()


def test_email_must_be_lowercase(db, make_account):
    with pytest.raises(IntegrityError):
        make_account(email="An@antam.example")
