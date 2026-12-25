"""Luồng chat chế độ cơ bản qua API thật với dữ liệu mẫu."""

from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import select

pytestmark = [pytest.mark.keep_db, pytest.mark.usefixtures("seeded")]
BOOKING = {"departments", "doctors", "slots", "booking", "hold_exists"}


def test_scenario_step_1_bhyt(chat: Any) -> None:
    reply = chat.say("Khám BHYT cần mang gì?")
    assert reply.names[0] == "meta"
    assert reply.names[-1] == "done"
    assert "VNeID" in reply.text
    source = reply.all("sources")[0]["items"][0]
    assert source["document_id"] == "bhyt-2025"
    assert source["notice"] == "Cần đối chiếu"
    assert reply.meta["engine"] == "basic"
    assert reply.meta["notice"] == "no_key"


def test_scenario_step_2_emergency(chat: Any) -> None:
    reply = chat.say("Đau ngực dữ dội, vã mồ hôi")
    assert reply.all("emergency")[0]["call"] == "115"
    assert not reply.cards
    assert reply.done["stop_reason"] == "emergency"
    assert reply.done["locked"] is True
    later = chat.say("Đặt bác sĩ Lê Minh 9h sáng thứ Hai giúp tôi")
    assert not BOOKING & set(later.cards)
    assert "115" in later.text
    assert "115" in chat.say("Giờ làm việc của bệnh viện?").text
    detail = chat.client.get(f"/api/v1/chat/conversations/{chat.id}").json()
    assert detail["locked"] is True
    assert detail["messages"][1]["emergency"]["call"] == "115"


def test_scenario_step_3_booking(login: Any, db: Any) -> None:
    from app.models import Account, Appointment
    from tests.g3.conftest import Chat

    chat = Chat(login(db.get(Account, "acc-an")))
    asked = chat.say("Đau ngực khi leo cầu thang")
    assert set(asked.cards) == {"triage"}
    assert asked.done["triage_level"] == "yellow"

    cleared = chat.say("Không", {"type": "triage_answer", "value": "no"})
    departments = cleared.cards["departments"]["items"]
    assert departments[0]["id"] == "tim-mach"

    doctors = chat.say(
        "Tìm bác sĩ khoa Tim mạch", {"type": "select_department", "department_id": "tim-mach"}
    ).cards["doctors"]["items"]
    minh = next(item for item in doctors if item["id"] == "le-minh")
    days = chat.say("Xem giờ trống", {"type": "select_doctor", "doctor_id": minh["id"]}).cards[
        "slots"
    ]["days"]
    slot = next(item for day in days for item in day["slots"] if item["time"] == "09:00")

    held = chat.say(
        "Đặt 09:00 với ThS.BS Lê Minh",
        {"type": "select_slot", "doctor_id": "le-minh", "starts_at": slot["starts_at"]},
    )
    card = held.cards["booking"]
    assert card["hold"]["starts_at"] == slot["starts_at"]
    assert card["reason"] == "Đau ngực khi leo cầu thang"
    assert "chưa được đặt" in held.text

    patients = chat.client.get("/api/v1/patients").json()["items"]
    mine = next(item for item in patients if item["relation"] == "self")
    assert card["patient_id"] == mine["id"]
    confirmed = chat.client.post(
        "/api/v1/appointments",
        json={
            "hold_id": card["hold"]["hold_id"],
            "patient_id": mine["id"],
            "reason": card["reason"],
            "use_bhyt": False,
            "remind_email": False,
            "policy_accepted": True,
            "conversation_id": chat.id,
        },
    )
    assert confirmed.status_code == 201, confirmed.text
    code = confirmed.json()["code"]
    assert code.endswith("-0042")
    saved = db.scalar(select(Appointment).where(Appointment.code == code))
    assert (saved.channel, saved.conversation_id) == ("ai_chat", chat.id)

    logs = login("admin").get(f"/api/v1/admin/ai-logs/{chat.id}").json()
    assert logs["booked_code"] == code
    assert {"hold_slot", "find_doctors"} <= {
        item["name"] for item in logs["items"] if item["type"] == "tool"
    }


def test_free_text_booking(patient_chat: Any) -> None:
    chat = patient_chat()
    chat.say("Tôi hay ợ chua sau khi ăn, nên khám khoa nào?")
    listed = chat.say("có bác sĩ nào sáng thứ Hai tuần sau không")
    doctor = listed.cards["doctors"]["items"][0]
    slot = doctor["next_slots"][-1]
    held = chat.say(f"{slot['time']} với bác sĩ {doctor['name']}")
    assert held.cards["booking"]["hold"]["starts_at"] == slot["starts_at"]
    assert held.cards["booking"]["reason"].startswith("Tôi hay ợ chua")


def _free_slot(client: Any, doctor_id: str = "le-minh", index: int = 0) -> str:
    from datetime import date

    start = date(2026, 12, 28)
    days = client.get(
        f"/api/v1/doctors/{doctor_id}/slots",
        params={"from": str(start), "to": str(start + timedelta(days=4))},
    ).json()["days"]
    free = [s for day in days for s in day["slots"] if s["status"] == "available"]
    return free[index]["starts_at"]


def test_red_refuses_hold_and_confirm(patient_chat: Any) -> None:
    chat = patient_chat()
    slot = _free_slot(chat.client)
    action = {"type": "select_slot", "doctor_id": "le-minh", "starts_at": slot}
    hold = chat.say("Đặt giờ này", action).cards["booking"]["hold"]
    chat.say("Bây giờ tôi không thở được")
    refused = chat.say("Đặt giờ này", action)
    assert not refused.cards
    response = chat.client.post(
        "/api/v1/appointments",
        json={
            "hold_id": hold["hold_id"],
            "patient_id": chat.profile.id,
            "use_bhyt": False,
            "remind_email": False,
            "policy_accepted": True,
            "conversation_id": chat.id,
        },
    )
    assert response.status_code == 409
    assert response.json()["code"] == "CONVERSATION_LOCKED"
    history = chat.client.get(f"/api/v1/chat/conversations/{chat.id}").json()["messages"]
    assert not any(card["type"] in BOOKING for item in history for card in item["cards"])


def _confirm(chat: Any, hold: Any, **extra: Any) -> Any:
    body = {
        "hold_id": hold["hold_id"],
        "patient_id": chat.profile.id,
        "use_bhyt": False,
        "remind_email": False,
        "policy_accepted": True,
    }
    return chat.client.post("/api/v1/appointments", json=body | extra)


def _hold_in_chat(chat: Any) -> Any:
    slot = _free_slot(chat.client)
    action = {"type": "select_slot", "doctor_id": "le-minh", "starts_at": slot}
    return chat.say("Đặt giờ này", action).cards["booking"]["hold"]


def test_red_cannot_be_bypassed_without_conversation_id(patient_chat: Any) -> None:
    chat = patient_chat()
    hold = _hold_in_chat(chat)
    chat.say("Bây giờ tôi không thở được")
    response = _confirm(chat, hold)
    assert response.json()["code"] == "HOLD_EXPIRED"
    assert chat.client.get("/api/v1/holds/current").json()["hold"] is None


def test_unanswered_question_blocks_confirm(patient_chat: Any) -> None:
    chat = patient_chat()
    hold = _hold_in_chat(chat)
    chat.say("Đau ngực khi leo cầu thang")
    assert _confirm(chat, hold, conversation_id=chat.id).status_code == 400
    chat.say("Không", {"type": "triage_answer", "value": "no"})
    assert _confirm(chat, hold, conversation_id=chat.id).status_code == 201


def test_pending_question_blocks_hold(patient_chat: Any) -> None:
    chat = patient_chat()
    chat.say("Đau ngực khi leo cầu thang")
    action = {"type": "select_slot", "doctor_id": "le-minh", "starts_at": _free_slot(chat.client)}
    assert set(chat.say("Đặt giờ này", action).cards) == {"triage"}
    assert "booking" not in chat.say("9h sáng thứ Hai bác sĩ Lê Minh").cards
    yes = chat.say("Có", {"type": "triage_answer", "value": "yes"})
    assert yes.done["locked"] is True


def test_typed_no_clears_the_question(chat: Any) -> None:
    chat.say("Đau ngực khi leo cầu thang")
    assert "departments" in chat.say("dạ không ạ").cards


def test_emergency_beats_rate_limit(chat: Any, rate_limit_on: None) -> None:
    for _ in range(10):
        assert chat.say("Giờ làm việc của bệnh viện?").status == 200
    limited = chat.say("Giờ làm việc của bệnh viện?")
    assert (limited.status, limited.body["code"]) == (429, "RATE_LIMITED")
    red = chat.say("Tôi không thở được")
    assert red.status == 200
    assert red.all("emergency")


def test_guest_disabled_still_gets_115(chat: Any, db: Any) -> None:
    from app.core import settings_store

    settings_store.set_value(db, "ai.allow_guest", False)
    db.commit()
    try:
        assert chat.say("xin chào").body["code"] == "CHAT_GUEST_DISABLED"
        assert chat.say("co giat").all("emergency")
    finally:
        settings_store.set_value(db, "ai.allow_guest", True)
        db.commit()


def test_same_message_id_is_answered_once(chat: Any) -> None:
    message_id = str(uuid4())
    first = chat.say("Khám BHYT cần mang gì?", message_id=message_id)
    second = chat.say("Khám BHYT cần mang gì?", message_id=message_id)
    chat.id = None
    third = chat.say("Khám BHYT cần mang gì?", message_id=message_id)
    assert first.text == second.text == third.text
    assert first.done["message_id"] == second.done["message_id"] == third.done["message_id"]
    detail = chat.client.get(f"/api/v1/chat/conversations/{chat.id}").json()
    assert len(detail["messages"]) == 2


def test_personal_data_is_masked_before_saving(chat: Any, db: Any) -> None:
    from app.models import Message, ToolLog

    chat.say("Tôi là An, 0912345678, cccd 001092012345, khám BHYT cần mang gì?")
    saved = db.scalars(select(Message.content).where(Message.conversation_id == chat.id)).all()
    logged = db.scalars(select(ToolLog.input).where(ToolLog.conversation_id == chat.id)).all()
    assert "0912345678" not in f"{saved}{logged}"
    assert "001092012345" not in f"{saved}{logged}"


def test_guest_conversation_follows_login(chat: Any, make_account: Any, db: Any) -> None:
    from app.core.security import SESSION_COOKIE, create_session

    slot = _free_slot(chat.client, index=3)
    action = {"type": "select_slot", "doctor_id": "le-minh", "starts_at": slot}
    assert "login" in chat.say("Đặt giờ này", action).cards
    account = make_account("patient")
    chat.client.cookies.set(SESSION_COOKIE, create_session(db, account, remember=False))
    db.commit()
    assert "booking" in chat.say("Đặt giờ này", action).cards


def test_others_cannot_read_a_conversation(chat: Any, patient_chat: Any, new_client: Any) -> None:
    chat.say("xin chào")
    path = f"/api/v1/chat/conversations/{chat.id}"
    assert new_client().get(path).status_code == 404
    stranger = patient_chat()
    assert stranger.client.get(path).status_code == 404
    stranger.id = chat.id
    assert stranger.say("xin chào").status == 404
    assert chat.client.delete(path).status_code == 204
    assert chat.client.get(path).status_code == 404


def test_second_hold_asks_first(patient_chat: Any) -> None:
    chat = patient_chat()
    first, second = (_free_slot(chat.client, index=index) for index in (6, 8))
    action = {"type": "select_slot", "doctor_id": "le-minh"}
    chat.say("Đặt", {**action, "starts_at": first})
    asked = chat.say("Đặt", {**action, "starts_at": second})
    assert asked.cards["hold_exists"]["wanted"]["starts_at"] == second
    moved = chat.say("Đổi", {**action, "starts_at": second, "replace": True})
    assert moved.cards["booking"]["hold"]["starts_at"] == second


def test_staff_and_status(login: Any, client: Any) -> None:
    from tests.g3.conftest import Chat

    assert Chat(login("doctor")).say("xin chào").status == 403
    status = client.get("/api/v1/chat/status").json()
    assert (status["engine"], status["reason"]) == ("basic", "no_key")
    assert status["needs_consent"] is False
    check = client.post("/api/v1/triage/check", json={"text": "Đau ngực dữ dội, vã mồ hôi"})
    assert check.json()["level"] == "red"
    assert "115" in check.json()["message"]


def test_log_filters(chat: Any, login: Any) -> None:
    chat.say("Tôi không thở được")
    admin = login("admin")
    page = admin.get("/api/v1/admin/ai-logs", params={"result": "red", "q": "khong tho"}).json()
    assert chat.id in [item["id"] for item in page["items"]]
    assert all(item["triage_level"] == "red" for item in page["items"])
    assert admin.get("/api/v1/admin/ai-logs", params={"result": "tool_error"}).status_code == 200
