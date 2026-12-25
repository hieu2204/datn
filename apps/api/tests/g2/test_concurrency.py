"""Tranh chấp thật: nhiều luồng, nhiều kết nối PostgreSQL, qua HTTP."""

from collections import Counter
from datetime import timedelta
from functools import partial

import pytest
from sqlalchemy import delete, func, select

from app import worker
from app.core.db import SessionLocal, engine
from app.models import Appointment, Outbox, SlotClaim
from tests.g2.helpers import NOW, assert_error, at, book, together

PATH = "/api/v1/appointments"


def codes(responses):
    return Counter(
        response.json().get("code") if response.status_code >= 400 else response.status_code
        for response in responses
    )


def count(model, *conditions):
    # Session riêng: `db` không được làm mới khi các luồng khác còn dùng đối tượng của nó.
    with SessionLocal() as fresh:
        return fresh.scalar(select(func.count()).select_from(model).where(*conditions))


@pytest.fixture
def crowd(login, make_patient):
    def create(size):
        clients = [login("patient") for _ in range(size)]
        for client in clients:
            client.patient = make_patient(client.account)
        return clients

    return create


def test_thirty_accounts_one_slot_twenty_rounds(crowd, hold, db, doctor, make_account):
    clients = crowd(30)
    ghost = make_account()
    peak = 0
    for index in range(20):
        starts_at = at("07:00", 1) + timedelta(minutes=15 * (index % 18), days=index // 18)
        db.execute(delete(SlotClaim))
        if index % 2:
            # Vòng lẻ: ô có sẵn một giữ chỗ vừa hết hạn, đi nhánh ON CONFLICT DO UPDATE.
            db.add(
                SlotClaim(
                    doctor_id=doctor.id,
                    starts_at=starts_at,
                    hold_id=f"cu-{index}",
                    account_id=ghost.id,
                    expires_at=NOW,
                    created_at=NOW,
                )
            )
        db.commit()
        responses = together([partial(hold, client, starts_at) for client in clients])
        assert codes(responses) == {201: 1, "SLOT_TAKEN": 29}, f"vòng {index}"
        assert count(SlotClaim) == 1
        peak = max(peak, engine.pool.checkedin())
    assert peak >= 5, "các luồng phải thật sự dùng nhiều kết nối"


def test_confirm_one_hold_twenty_times(an, login, hold, confirm, db):
    tabs = [login(an.account) for _ in range(20)]
    for tab in tabs:
        tab.patient = an.patient
    hold_id = hold(an, at("09:00", 1)).json()["hold_id"]
    responses = together([lambda t=tab: confirm(t, hold_id) for tab in tabs])
    assert codes(responses) == {201: 1, 200: 19}
    assert len({response.json()["code"] for response in responses}) == 1
    assert (count(Appointment), count(Outbox)) == (1, 1)


def test_one_account_ten_slots(an, login, hold, db):
    tabs = [login(an.account) for _ in range(10)]
    slots = [at("09:00", 1) + timedelta(minutes=15 * index) for index in range(10)]
    pairs = list(zip(tabs, slots, strict=True))
    responses = together([lambda t=tab, s=slot: hold(t, s) for tab, slot in pairs])
    assert codes(responses) == {201: 1, "HOLD_EXISTS": 9}
    responses = together([lambda t=t, s=s: hold(t, s, replace=True) for t, s in pairs])
    assert set(codes(responses)) <= {200, 201}
    assert count(SlotClaim) == 1


def test_never_more_than_three_upcoming(an, login, hold, confirm, db, doctor):
    tabs = [login(an.account) for _ in range(8)]
    for tab in tabs:
        tab.patient = an.patient
    for index in range(2):
        book(db, an.patient, doctor, at("13:00", 1 + index))

    def grab(tab, starts_at):
        response = hold(tab, starts_at, replace=True)
        if response.status_code >= 400:
            return response
        return confirm(tab, response.json()["hold_id"])

    for round_index in range(5):
        slots = [at("07:00", 4) + timedelta(minutes=15 * index) for index in range(8)]
        responses = together(
            [lambda t=t, s=s: grab(t, s) for t, s in zip(tabs, slots, strict=True)]
        )
        assert all(response.status_code < 500 for response in responses), round_index
        assert count(Appointment, Appointment.status == "confirmed") == 3
        assert codes(responses)[201] == 1
        extra = select(Appointment.id).where(Appointment.starts_at >= at("00:00", 4))
        db.execute(delete(SlotClaim).where(SlotClaim.appointment_id.in_(extra)))
        db.execute(delete(Outbox))
        db.execute(delete(Appointment).where(Appointment.starts_at >= at("00:00", 4)))
        db.commit()


def test_two_people_reschedule_into_the_same_slot(an, binh, hold, db, doctor):
    items = {
        client: book(db, client.patient, doctor, at(clock, 1))
        for client, clock in ((an, "09:00"), (binh, "09:15"))
    }
    before = {item.code: item.starts_at for item in items.values()}

    def move(client):
        code = items[client].code
        response = hold(client, at("14:00", 2), for_appointment_code=code)
        if response.status_code >= 400:
            return response
        body = {"hold_id": response.json()["hold_id"]}
        return client.post(f"{PATH}/{code}/reschedule", json=body)

    results = dict(zip((an, binh), together([lambda: move(an), lambda: move(binh)]), strict=True))
    assert codes(results.values()) == {200: 1, "SLOT_TAKEN": 1}
    loser = next(client for client, response in results.items() if response.status_code == 409)
    kept = loser.get(f"{PATH}/{items[loser].code}").json()
    assert (kept["status"], kept["reschedule_count"]) == ("confirmed", 0)
    db.expire_all()
    assert db.get(Appointment, items[loser].id).starts_at == before[items[loser].code]
    assert count(SlotClaim) == 2


def test_swapping_slots_never_deadlocks(an, binh, hold, db):
    nine, ten = at("09:00", 1), at("10:00", 1)
    for _ in range(10):
        db.execute(delete(SlotClaim))
        db.commit()
        hold(an, nine)
        hold(binh, ten)
        responses = together(
            [lambda: hold(an, ten, replace=True), lambda: hold(binh, nine, replace=True)]
        )
        # Ai cũng còn chỗ cũ nên không ai lấy được chỗ của người kia.
        assert codes(responses) == {"SLOT_TAKEN": 2}
        assert count(SlotClaim) == 2


def test_doctor_calls_two_patients_at_once(crowd, login, db, doctor):
    desks = [login("receptionist") for _ in range(4)]
    patients = [client.patient for client in crowd(4)]
    items = [
        book(db, p, doctor, at("08:00") + timedelta(minutes=15 * i), status="checked_in").code
        for i, p in enumerate(patients)
    ]
    responses = together(
        [
            lambda d=desk, c=code: d.post(f"/api/v1/staff/appointments/{c}/start")
            for desk, code in zip(desks, items, strict=True)
        ]
    )
    assert codes(responses) == {200: 1, "DOCTOR_BUSY": 3}


def test_counter_and_patients_fight_for_one_slot(crowd, login, hold, db, doctor):
    clients, desk = crowd(6), login("receptionist")
    for index in range(5):
        starts_at = at("09:00", 1) + timedelta(minutes=15 * index)
        body = {
            "doctor_id": doctor.id,
            "starts_at": starts_at.isoformat(),
            "patient_id": clients[0].patient.id,
            "use_bhyt": False,
        }
        calls = [partial(hold, client, starts_at, replace=True) for client in clients[1:]]
        calls.append(lambda b=body: desk.post("/api/v1/staff/appointments", json=b))
        result = codes(together(calls))
        assert result == {201: 1, "SLOT_TAKEN": 5}, index
        assert count(SlotClaim, SlotClaim.starts_at == starts_at) == 1


def test_cancel_check_in_and_worker_at_once(an, login, db, doctor, frozen, make_doctor):
    """Hủy, check-in, quét vắng mặt cùng một lịch: đúng một bên thắng, không khóa chéo."""
    desk = login("receptionist")
    frozen(at("09:30", seconds=1))
    overdue = [
        book(db, an.patient, doctor, at("08:00") + timedelta(minutes=15 * index)).code
        for index in range(5)
    ]
    # Lịch buổi chiều còn hủy được: hủy và check-in tranh nhau.
    live = [
        book(db, an.patient, doctor, at("13:45") + timedelta(minutes=15 * index)).code
        for index in range(5)
    ]
    for old, code in zip(overdue, live, strict=True):
        cancelled, arrived, _, _ = together(
            [
                lambda c=code: an.post(f"{PATH}/{c}/cancel", json={}),
                lambda c=code: desk.post("/api/v1/staff/check-in", json={"code": c}),
                worker.mark_no_shows,
                worker.mark_no_shows,
            ]
        )
        assert sorted([cancelled.status_code, arrived.status_code]) == [200, 409]
        loser = cancelled if cancelled.status_code == 409 else arrived
        assert_error(loser, "INVALID_STATE")
        assert an.get(f"{PATH}/{old}").json()["status"] == "no_show"
