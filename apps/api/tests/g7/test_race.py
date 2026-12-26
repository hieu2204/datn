"""C1 và các cặp tranh chấp, qua HTTP tới một tiến trình uvicorn riêng."""

import asyncio
from collections import Counter
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.core import settings_store
from app.core.db import SessionLocal
from app.models import Appointment, AppointmentEvent, SlotClaim
from tests.g2.helpers import NOW, at, book

ROUNDS = 20


def outcomes(responses) -> Counter:
    return Counter(
        response.json().get("code") if response.status_code >= 400 else response.status_code
        for response in responses
    )


@pytest.fixture
def doctor(make_doctor, set_clock):
    set_clock(NOW)
    return make_doctor()


@pytest.fixture
def people(make_account, make_patient, token):
    """people(n) → danh sách (cookie, hồ sơ người khám) của n tài khoản khác nhau."""

    def create(count):
        rows = []
        for _ in range(count):
            account = make_account()
            rows.append((token(account), make_patient(account)))
        return rows

    return create


def slot(index):
    return at("07:00", 1) + timedelta(minutes=15 * (index % 18), days=index // 18)


def late(index, job):
    """Lùi một bên 0 đến 90 ms, mỗi vòng một mức, để hai bên lần lượt tới trước."""

    async def run(call):
        await asyncio.sleep(0.03 * (index % 4))
        return await (job(call) if callable(job) else call(*job))

    return run


def hold_body(doctor, starts_at, **fields):
    return {"doctor_id": doctor.id, "starts_at": starts_at.isoformat()} | fields


def booking(doctor, person, starts_at):
    """Giữ rồi xác nhận ngay; trả phản hồi của bước dừng lại."""
    cookie, patient = person

    async def run(call):
        response = await call(cookie, "POST", "/holds", hold_body(doctor, starts_at, replace=True))
        if response.status_code >= 400:
            return response
        body = {
            "hold_id": response.json()["hold_id"],
            "patient_id": patient.id,
            "use_bhyt": False,
            "remind_email": True,
            "policy_accepted": True,
        }
        return await call(cookie, "POST", "/appointments", body)

    return run


def assert_consistent():
    """Không ô nào có hai lịch còn hiệu lực; mỗi lịch còn hiệu lực có đúng một ô của nó."""
    with SessionLocal() as db:
        live = db.scalars(select(Appointment).where(Appointment.status != "cancelled")).all()
        slots = Counter((item.doctor_id, item.starts_at) for item in live)
        assert max(slots.values(), default=0) <= 1
        claims = {
            claim.appointment_id: (claim.doctor_id, claim.starts_at)
            for claim in db.scalars(select(SlotClaim).where(SlotClaim.expires_at.is_(None)))
        }
        assert claims == {item.id: (item.doctor_id, item.starts_at) for item in live}


def test_c1_hundred_accounts_one_slot(people, doctor, fire, db, reset_limits):
    settings_store.set_value(db, "booking.max_upcoming", 20)
    db.commit()
    crowd = people(100)
    for index in range(ROUNDS):
        reset_limits()
        result = outcomes(fire([booking(doctor, person, slot(index)) for person in crowd]))
        assert result == {201: 1, "SLOT_TAKEN": 99}, f"vòng {index}: {result}"
        assert_consistent()
    with SessionLocal() as fresh:
        assert fresh.scalar(select(func.count()).select_from(Appointment)) == ROUNDS


def test_web_against_counter(people, doctor, fire, db, make_account, token, reset_limits):
    # Người thắng nhiều vòng không được vướng trần 3 lịch, nếu không kết quả tùy may rủi.
    settings_store.set_value(db, "booking.max_upcoming", ROUNDS)
    db.commit()
    crowd, desks = people(20), [token(make_account("receptionist")) for _ in range(3)]
    walk_ins = people(3)
    winners = Counter()
    for index in range(ROUNDS):
        reset_limits()
        jobs = [booking(doctor, person, slot(index)) for person in crowd]
        for desk, (_, patient) in zip(desks, walk_ins, strict=True):
            body = hold_body(doctor, slot(index), patient_id=patient.id, use_bhyt=False)
            jobs.append(late(index, (desk, "POST", "/staff/appointments", body)))
        responses = fire(jobs)
        result = outcomes(responses)
        assert (result[201], result["SLOT_TAKEN"]) == (1, 22), f"vòng {index}: {result}"
        winner = next(item for item in responses if item.status_code == 201)
        winners[winner.json()["channel"]] += 1
        assert_consistent()
    assert set(winners) == {"web", "counter"}, "cả hai bên phải từng thắng, nếu không là chưa tranh"


def test_reschedule_against_new_booking(people, doctor, fire, db, reset_limits):
    mover, *others = people(6)
    cookie, patient = mover
    winners = Counter()
    for index in range(ROUNDS):
        reset_limits()
        # Mỗi vòng một bệnh nhân đổi lịch của ngày khác vào đúng giờ người khác đang đặt.
        old = book(db, patient, doctor, at("13:00", 8) + timedelta(minutes=15 * (index % 16)))
        target = slot(index)

        async def move(call, code=old.code, target=target):
            body = hold_body(doctor, target, replace=True, for_appointment_code=code)
            response = await call(cookie, "POST", "/holds", body)
            if response.status_code >= 400:
                return response
            body = {"hold_id": response.json()["hold_id"]}
            return await call(cookie, "POST", f"/appointments/{code}/reschedule", body)

        jobs = [late(index, booking(doctor, person, target)) for person in others]
        jobs.append(move)
        responses = fire(jobs)
        result = outcomes(responses)
        assert (result[200] + result[201], result["SLOT_TAKEN"]) == (1, 5), result
        moved = result[200] == 1
        winners["move" if moved else "new"] += 1
        db.expire_all()
        fresh = db.get(Appointment, old.id)
        assert (fresh.status, fresh.reschedule_count) == ("confirmed", int(moved))
        assert (fresh.starts_at == target) == moved
        db.commit()
        assert_consistent()
        response = fire([(cookie, "POST", f"/appointments/{old.code}/cancel", {})])[0]
        assert response.status_code == 200, response.text
    assert set(winners) == {"move", "new"}, winners


def test_cancel_against_check_in(people, doctor, fire, db, make_account, token, reset_limits):
    (cookie, patient), (rival, _) = people(2)
    desk = token(make_account("receptionist"))
    winners = Counter()
    for index in range(ROUNDS):
        reset_limits()
        if index == 16:
            db.query(SlotClaim).delete()
            db.query(AppointmentEvent).delete()
            db.query(Appointment).delete()
        starts_at = at("13:00") + timedelta(minutes=15 * (index % 16))
        code = book(db, patient, doctor, starts_at).code
        jobs = [
            late(index, (cookie, "POST", f"/appointments/{code}/cancel", {"reason": "bận"})),
            (desk, "POST", "/staff/check-in", {"code": code}),
        ]
        # Người thứ ba chực chờ ô vừa được nhả.
        jobs = (jobs if index % 2 else jobs[::-1]) + [
            (rival, "POST", "/holds", hold_body(doctor, starts_at, replace=True))
        ]
        *pair, third = fire(jobs)
        assert outcomes(pair) == {200: 1, "INVALID_STATE": 1}, [item.text for item in pair]
        with SessionLocal() as fresh:
            status = fresh.scalar(select(Appointment.status).where(Appointment.code == code))
            events = fresh.scalars(
                select(AppointmentEvent.type)
                .join(Appointment, Appointment.id == AppointmentEvent.appointment_id)
                .where(Appointment.code == code)
            ).all()
        assert events == [status], "đúng một sự kiện, khớp trạng thái cuối"
        winners[str(status)] += 1
        if status == "checked_in":
            assert outcomes([third]) == {"SLOT_TAKEN": 1}
        else:
            assert third.status_code in (201, 409)
        assert_consistent()
        db.query(SlotClaim).filter(SlotClaim.expires_at.is_not(None)).delete()
        db.commit()
    assert set(winners) == {"cancelled", "checked_in"}, winners


def test_desk_reschedule_against_web_booking(
    people, doctor, fire, db, make_account, token, reset_limits
):
    settings_store.set_value(db, "booking.max_upcoming", ROUNDS)
    db.commit()
    (_, patient), *others = people(6)
    desk = token(make_account("receptionist"))
    winners = Counter()
    for index in range(ROUNDS):
        reset_limits()
        old = book(db, patient, doctor, at("13:00", 8) + timedelta(minutes=15 * (index % 16)))
        old_start, target = old.starts_at, slot(index)
        body = {"starts_at": target.isoformat(), "reason": "Người bệnh gọi"}
        jobs = [booking(doctor, person, target) for person in others]
        path = f"/staff/appointments/{old.code}/reschedule"
        jobs.append(late(index, (desk, "POST", path, body)))
        result = outcomes(fire(jobs))
        assert (result[200] + result[201], result["SLOT_TAKEN"]) == (1, 5), result
        moved = result[200] == 1
        winners["desk" if moved else "web"] += 1
        db.expire_all()
        fresh = db.get(Appointment, old.id)
        assert fresh.starts_at == (target if moved else old_start)
        assert fresh.reschedule_count == 0
        db.commit()
        assert_consistent()
        cancel = (desk, "POST", f"/staff/appointments/{old.code}/cancel", {"reason": "Dọn"})
        assert fire([cancel])[0].status_code == 200
    assert set(winners) == {"desk", "web"}, winners


def test_desk_reschedule_against_patient_cancel(
    people, doctor, fire, db, make_account, token, reset_limits
):
    """Đổi trước thì hủy sau vẫn được; hủy trước thì đổi phải bị từ chối. Không sót ô giờ nào."""
    ((cookie, patient),) = people(1)
    desk = token(make_account("receptionist"))
    seen = Counter()
    for index in range(ROUNDS):
        reset_limits()
        old = book(db, patient, doctor, at("13:00", 8) + timedelta(minutes=15 * (index % 16)))
        body = {"starts_at": slot(index).isoformat(), "reason": "Bác sĩ bận"}
        jobs = [
            late(index, (cookie, "POST", f"/appointments/{old.code}/cancel", {})),
            (desk, "POST", f"/staff/appointments/{old.code}/reschedule", body),
        ]
        cancelled, moved = fire(jobs if index % 2 else jobs[::-1])[:: 1 if index % 2 else -1]
        assert cancelled.status_code == 200, cancelled.text
        if moved.status_code != 200:
            assert outcomes([moved]) == {"INVALID_STATE": 1}
        with SessionLocal() as fresh:
            kinds = fresh.scalars(
                select(AppointmentEvent.type).where(AppointmentEvent.appointment_id == old.id)
            ).all()
        expected = ["cancelled", "rescheduled"] if moved.status_code == 200 else ["cancelled"]
        assert sorted(kinds) == expected
        seen[moved.status_code] += 1
        assert_consistent()
    assert set(seen) == {200, 409}, seen
