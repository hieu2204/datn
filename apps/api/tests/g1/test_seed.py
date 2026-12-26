import subprocess
import sys
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.core import clock
from app.core.config import ROOT_DIR
from app.enums import AppointmentStatus
from app.main import reject_demo_accounts
from app.models import (
    Account,
    AiUsage,
    Appointment,
    AppointmentEvent,
    Base,
    BookingCounter,
    Doctor,
    DoctorLeave,
    DoctorShift,
    Review,
    Setting,
    SlotClaim,
    new_id,
)
from app.seed import __main__ as cli
from app.seed import demo, loader
from tests.g1.helpers import vn


def counts(db):
    return {
        table.name: db.scalar(select(func.count()).select_from(table))
        for table in Base.metadata.sorted_tables
    }


def test_validate_seed_reports_no_errors():
    script = ROOT_DIR / "an-tam-data" / "tools" / "validate_seed.py"
    result = subprocess.run(
        [sys.executable, str(script)], capture_output=True, text=True, encoding="utf-8"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.rstrip().endswith("0 lỗi")


def test_load_twice_changes_nothing(db):
    loader.load(db)
    db.commit()
    first = counts(db)
    assert (first["departments"], first["doctors"], first["accounts"]) == (15, 37, 8)
    loader.load(db)
    db.commit()
    assert counts(db) == first


def test_catalog_has_no_people_and_runs_in_production(db, monkeypatch, capsys):
    monkeypatch.setattr(cli.settings, "app_env", "production")
    monkeypatch.setattr(sys, "argv", ["app.seed", "catalog"])
    assert cli.main() == 0
    assert "37 bác sĩ" in capsys.readouterr().out
    first = counts(db)
    assert (first["departments"], first["doctors"]) == (15, 37)
    assert min(first[name] for name in ("services", "holidays", "kb_documents", "kb_chunks")) > 0
    assert [first[name] for name in ("accounts", "patients", "reviews", "consents")] == [0] * 4
    # Không có đánh giá nào thì bác sĩ không được mang điểm của đánh giá mẫu.
    assert db.scalar(select(func.sum(Doctor.review_count + Doctor.rating))) == 0
    reject_demo_accounts()
    db.rollback()
    assert cli.main() == 0
    assert counts(db) == first


def test_load_again_keeps_transactions_and_admin_changes(db):
    demo.reset(db, vn("2026-12-23 08:00"))
    doctor = db.get_one(Doctor, "le-minh")
    doctor.fee = 999_000
    db.delete(db.get_one(DoctorShift, "le-minh-5-morning"))
    db.commit()
    before = counts(db)
    loader.load(db)
    db.commit()
    db.refresh(doctor)
    assert counts(db) == before
    assert doctor.fee == 999_000


@pytest.mark.parametrize(
    ("run_on", "demo_day"),
    [
        ("2026-12-23 23:30", "2026-12-23"),  # thứ Tư, dù đã khuya
        ("2026-12-27 10:00", "2026-12-28"),  # Chủ nhật → thứ Hai
        ("2027-01-01 09:00", "2027-01-04"),  # Tết Dương lịch vào thứ Sáu → thứ Hai
        ("2026-12-24 09:00", "2026-12-25"),  # thứ Năm Lê Minh không có ca
    ],
)
def test_demo_reset_state(db, run_on, demo_day):
    demo.reset(db, vn(run_on))
    db.commit()
    day = date.fromisoformat(demo_day)
    now = clock.now(db)
    assert timedelta(0) <= now - vn(f"{demo_day} 07:40") < timedelta(seconds=60)

    def of(account_id, *statuses):
        return db.scalars(
            select(Appointment)
            .where(Appointment.account_id == account_id, Appointment.status.in_(statuses))
            .order_by(Appointment.starts_at)
        ).all()

    (khang,) = of("acc-an", "confirmed")
    local = clock.to_vn(khang.starts_at)
    assert (khang.patient_id, khang.doctor_id) == ("p-khang", "nguyen-lan")
    assert (f"{local:%H:%M}", khang.reschedule_count) == ("08:30", 1)
    assert timedelta(days=7) <= local.date() - day <= timedelta(days=12)
    (hoa,) = of("acc-an", "completed")
    assert (hoa.patient_id, hoa.doctor_id) == ("p-hoa", "pham-quang")
    assert now - hoa.completed_at < timedelta(days=30)
    assert db.scalar(select(Review).where(Review.appointment_id == hoa.id)) is None
    assert len(of("acc-an", "cancelled")) == 1
    assert len(of("acc-du", "confirmed")) == 3
    assert of("acc-binh", *AppointmentStatus) == []

    no_shows = of("acc-khoa", "no_show")
    locked_until = db.get_one(Account, "acc-khoa").booking_locked_until
    assert len(no_shows) == 3
    assert all(now - item.starts_at < timedelta(days=90) for item in no_shows)
    assert now < locked_until <= now + timedelta(days=30)

    minh = [
        item
        for item in db.scalars(select(Appointment).where(Appointment.doctor_id == "le-minh"))
        if clock.to_vn(item.starts_at).date() == day
    ]
    by_time = {f"{clock.to_vn(item.starts_at):%H:%M}": item.status for item in minh}
    assert 7 <= len(minh) <= 8
    assert "09:00" not in by_time
    assert (by_time["07:00"], by_time["07:15"], by_time["08:00"]) == (
        "completed",
        "completed",
        "checked_in",
    )
    assert sorted(by_time.values()).count("confirmed") == len(minh) - 3
    assert db.get_one(BookingCounter, day).last_no == 41
    leave = db.scalar(select(DoctorLeave).where(DoctorLeave.doctor_id == "le-minh"))
    assert leave.date >= day + timedelta(days=7)

    others = [
        item
        for item in db.scalars(select(Appointment).where(Appointment.doctor_id != "le-minh"))
        if clock.to_vn(item.starts_at).date() == day
    ]
    assert {"cancelled", "no_show"} <= {item.status for item in others}
    assert "counter" in {item.channel for item in others}
    assert not db.scalar(
        select(func.count()).where(Appointment.status == AppointmentStatus.in_progress)
    )


def test_demo_reset_rows_are_consistent(db):
    demo.reset(db, vn("2026-12-23 08:00"))
    db.commit()
    appointments = db.scalars(select(Appointment)).all()
    claims = {claim.appointment_id for claim in db.scalars(select(SlotClaim))}
    assert claims == {item.id for item in appointments if item.status != "cancelled"}
    last_event = {}
    for event in db.scalars(select(AppointmentEvent).order_by(AppointmentEvent.at)):
        previous = last_event.get(event.appointment_id)
        assert event.from_status == (previous.to_status if previous else None)
        last_event[event.appointment_id] = event
    now = clock.now(db)
    for item in appointments:
        assert last_event[item.id].to_status == item.status
        assert max(item.created_at, item.scheduled_at, last_event[item.id].at) <= now


def test_demo_reset_clears_everything_but_ai_spending(db):
    demo.reset(db, vn("2026-12-23 08:00"))
    now = clock.real_now()
    db.add(Setting(key="booking.hold_minutes", value=5, updated_at=now))
    db.add(AiUsage(id=new_id(), model="m", cost_usd=1, status="settled", created_at=now))
    db.get_one(Account, "acc-an").full_name = "Tên khác"
    db.commit()
    db.expunge_all()
    demo.reset(db, vn("2026-12-23 08:00"))
    db.commit()
    assert db.get(Setting, "booking.hold_minutes") is None
    assert db.scalar(select(func.count()).select_from(AiUsage)) == 1
    assert db.get_one(Account, "acc-an").full_name == "Nguyễn Văn An"


def test_demo_reset_refuses_other_databases(db, capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["app.seed", "demo-reset"])
    assert cli.main() == 1
    assert "demo-reset chỉ chạy khi" in capsys.readouterr().err
    monkeypatch.setattr(cli.settings, "app_env", "dev")
    assert cli.main() == 1


def test_load_refuses_production(monkeypatch):
    monkeypatch.setattr(cli.settings, "app_env", "production")
    with pytest.raises(cli.Refused):
        cli.load()
