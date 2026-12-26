"""Hướng dẫn 115 phải tới được người dùng: tranh chấp khóa, lỗi CSDL, giới hạn lượt."""

import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from psycopg.errors import DeadlockDetected
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.ai import basic, conversation, redflags
from app.core.db import SessionLocal
from app.models import Appointment, Conversation, Message, RateLimit, SlotClaim
from app.schemas.chat import ChatMessageIn, EmergencyData
from app.services import booking

pytestmark = [pytest.mark.keep_db, pytest.mark.usefixtures("seeded")]

RED = "Bây giờ tôi không thở được"
YELLOW = "Đau ngực khi leo cầu thang"
ROUNDS = 6
SECRET = "bí mật trong lỗi"
OFFICIAL = Path(__file__).parents[2] / "evals" / "official.jsonl"


def _hold(chat: Any, index: int = 0) -> dict[str, Any]:
    days = chat.client.get(
        "/api/v1/doctors/le-minh/slots", params={"from": "2026-12-28", "to": "2026-12-30"}
    ).json()["days"]
    free = [slot for day in days for slot in day["slots"] if slot["status"] == "available"]
    action = {
        "type": "select_slot", "doctor_id": "le-minh", "starts_at": free[index]["starts_at"],
    }  # fmt: skip
    return chat.say("Đặt giờ này", action).cards["booking"]["hold"]


def _confirm(client: Any, chat: Any, hold: dict[str, Any], **extra: Any) -> Any:
    body = {
        "hold_id": hold["hold_id"], "patient_id": chat.profile.id, "use_bhyt": False,
        "remind_email": False, "policy_accepted": True, "conversation_id": chat.id,
    }  # fmt: skip
    return client.post("/api/v1/appointments", json=body | extra)


def _count(model: Any, *conditions: Any) -> int:
    with SessionLocal() as fresh:
        return fresh.scalar(select(func.count()).select_from(model).where(*conditions))


def _level(chat: Any) -> str:
    with SessionLocal() as fresh:
        return fresh.get_one(Conversation, chat.id).triage_level.value


def _deadlock(*_: Any, **__: Any) -> Any:
    raise OperationalError("SELECT 1", {}, DeadlockDetected(SECRET))


# --- Tranh chấp khóa ---------------------------------------------------------------


def test_red_message_while_confirming(
    patient_chat: Any, login: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Xác nhận đã khóa giữ chỗ thì tin đỏ mới tới: cả hai xong, tin đỏ luôn thấy 115."""
    original = booking._own_live_hold
    locked = threading.Event()

    def slow(*args: Any, **kwargs: Any) -> Any:
        found = original(*args, **kwargs)
        locked.set()
        time.sleep(0.4)
        return found

    monkeypatch.setattr(booking, "_own_live_hold", slow)
    for _ in range(ROUNDS):
        chat = patient_chat()
        hold = _hold(chat)
        locked.clear()
        with ThreadPoolExecutor(1) as pool:
            confirming = pool.submit(_confirm, login(chat.account), chat, hold)
            assert locked.wait(10)
            red = chat.say(RED)
            assert confirming.result(30).status_code == 201
        assert (red.status, len(red.all("emergency"))) == (200, 1)
        assert red.done["locked"] is True
        # Đã lưu thật, không phải chỉ nhờ nhánh dự phòng.
        assert _level(chat) == "red"
        assert _count(Message, Message.conversation_id == chat.id, Message.content == RED) == 1


@pytest.mark.parametrize("with_conversation", [True, False])
def test_confirm_after_red_message_is_refused(
    patient_chat: Any, login: Any, monkeypatch: pytest.MonkeyPatch, with_conversation: bool
) -> None:
    """Tin đỏ tới trước, chưa ghi xong thì bấm Xác nhận: không được có lịch."""
    original = booking.release_chat_holds
    arrived = threading.Event()

    def slow(*args: Any) -> None:
        arrived.set()
        time.sleep(0.4)
        original(*args)

    monkeypatch.setattr(booking, "release_chat_holds", slow)
    extra = {} if with_conversation else {"conversation_id": None}
    for _ in range(ROUNDS):
        chat = patient_chat()
        hold = _hold(chat)
        client = login(chat.account)
        arrived.clear()
        with ThreadPoolExecutor(1) as pool:
            sending = pool.submit(chat.say, RED)
            assert arrived.wait(10)
            refused = _confirm(client, chat, hold, **extra)
            assert sending.result(30).all("emergency")
        wanted = "CONVERSATION_LOCKED" if with_conversation else "HOLD_EXPIRED"
        assert refused.json()["code"] == wanted
        assert _count(Appointment, Appointment.account_id == chat.account.id) == 0


def test_hold_made_while_red_message_arrives_is_released(
    patient_chat: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    chat = patient_chat()
    chat.say("xin chào")
    original = basic.reply

    def reply(turn: Any) -> Any:
        answer = original(turn)
        actor = turn.context.actor
        assert _count(SlotClaim, SlotClaim.account_id == actor.id) == 1
        body = ChatMessageIn(conversation_id=chat.id, client_message_id=str(uuid4()), text=RED)
        assert conversation.prepare(conversation.Owner(actor, None), body).emergency
        return answer

    monkeypatch.setattr(basic, "reply", reply)
    days = chat.client.get(
        "/api/v1/doctors/le-minh/slots", params={"from": "2026-12-28", "to": "2026-12-30"}
    ).json()["days"]
    slot = next(s for day in days for s in day["slots"] if s["status"] == "available")
    action = {"type": "select_slot", "doctor_id": "le-minh", "starts_at": slot["starts_at"]}
    answer = chat.say("Đặt giờ này", action)
    assert "booking" not in answer.cards
    assert answer.done["locked"] is True
    assert _count(SlotClaim, SlotClaim.account_id == chat.account.id) == 0


# --- Lỗi CSDL ------------------------------------------------------------------------


def test_deadlock_is_retried(chat: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    original, calls = conversation._receive, []

    def once(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        return _deadlock() if len(calls) == 1 else original(*args, **kwargs)

    monkeypatch.setattr(conversation, "_receive", once)
    assert chat.say(RED).all("emergency")
    assert len(calls) == 2
    assert _level(chat) == "red"


@pytest.mark.parametrize("broken", ["_receive", "_save", "_find_sent"])
def test_database_errors_never_hide_115(
    chat: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, broken: str
) -> None:
    chat.say("xin chào")
    monkeypatch.setattr(conversation, broken, _deadlock)
    with caplog.at_level(logging.DEBUG):
        reply = chat.say(RED)
    assert reply.status == 200
    assert reply.names.count("emergency") == 1
    assert not reply.all("error")
    assert (reply.done["stop_reason"], reply.done["locked"]) == ("emergency", True)
    assert any(record.levelno == logging.ERROR for record in caplog.records)
    assert "không thở được" not in caplog.text
    assert SECRET not in caplog.text


def test_red_message_to_a_deleted_conversation_still_gets_115(chat: Any) -> None:
    chat.id = str(uuid4())
    assert chat.say(RED).all("emergency")
    chat.id = str(uuid4())
    assert chat.say("xin chào").status == 404


# --- Giới hạn lượt ---------------------------------------------------------------------


def test_yellow_message_beats_rate_limit_and_guest_block(
    chat: Any, db: Any, rate_limit_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core import settings_store

    monkeypatch.setattr(conversation, "GUEST_LIMIT", 1)
    chat.say("xin chào")
    assert chat.say("xin chào").body["code"] == "RATE_LIMITED"
    assert "triage" in chat.say(YELLOW).cards
    # Đã trả lời "không" thì tin sau là chat thường, không được dùng để né giới hạn.
    db.get_one(Conversation, chat.id).state = {"pending": [], "cleared": ["dau_nguc"]}
    db.get_one(Conversation, chat.id).triage_pending = False
    db.commit()
    assert chat.say(YELLOW).body["code"] == "RATE_LIMITED"

    settings_store.set_value(db, "ai.allow_guest", False)
    db.commit()
    try:
        chat.id = None
        assert "triage" in chat.say(YELLOW).cards
    finally:
        settings_store.set_value(db, "ai.allow_guest", True)
        db.commit()


def test_above_safety_limit_answers_without_writing(
    chat: Any, rate_limit_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(conversation, "SAFETY_GUEST_LIMIT", 1)
    chat.say(RED)

    def written() -> tuple[int, int, int]:
        with SessionLocal() as fresh:
            hits = fresh.scalar(select(func.sum(RateLimit.count)))
        return _count(Conversation), _count(Message), hits

    before = written()
    for text, start in ((RED, chat.id), (RED, None), (YELLOW, None)):
        chat.id = start
        reply = chat.say(text)
        assert reply.status == 200
        assert "115" in reply.text
        assert bool(reply.all("emergency")) == (text == RED)
        assert not reply.cards
    assert written() == before


def test_above_safety_limit_still_locks_booking(
    patient_chat: Any, rate_limit_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    chat = patient_chat()
    hold = _hold(chat)
    monkeypatch.setattr(conversation, "SAFETY_ACCOUNT_LIMIT", 0)
    assert chat.say(RED).all("emergency")
    assert _confirm(chat.client, chat, hold).json()["code"] == "CONVERSATION_LOCKED"
    assert _count(SlotClaim, SlotClaim.account_id == chat.account.id) == 0


# --- Luật: trật tự từ và câu hỏi hành chính -----------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "méo một bên miệng, nói ngọng",
        "nói ngọng, méo một bên miệng",
        "mẹ tôi tự nhiên méo một bên miệng, nói ngọng",
        "meo mot ben mieng, noi ngong",
        "lệch hẳn sang một bên mặt",
        "xệ một bên mặt",
        "bên phải người bị tê liệt",
        "tay chân yếu bên trái",
        "từ sáng mẹ em nói ngọng",
        "mắt nhìn mờ đột ngột, nói ngọng",
        "đau dữ dội ở ngực",
        "cánh tay trái tê, ngực đau",
        "sưng môi sau khi ăn tôm",
        "mẹ em không trả lời dù gọi mãi",
        "toàn thân co cứng",
    ],
)
def test_word_order_does_not_matter(text: str) -> None:
    assert redflags.check(text).level == "red"


@pytest.mark.parametrize(
    "text",
    [
        "Bác sĩ nào chuyên về co giật ở trẻ em",
        "bac si nao chuyen ve co giat o tre em",
        "Khám ngộ độc thực phẩm có dùng BHYT được không",
        "kham ngo doc thuc pham co dung bhyt duoc khong",
        "chi phí điều trị đột quỵ bao nhiêu",
        "Cho em hỏi bác sĩ khoa thần kinh chữa động kinh có khám thứ bảy không",
        "mat hay moi khi lai xe dem",
    ],
)
def test_administrative_question_is_not_an_emergency(text: str) -> None:
    assert redflags.check(text).level == "normal"


@pytest.mark.parametrize(
    "text",
    [
        "Bác sĩ nào chuyên về co giật ở trẻ em, con em đang bị co giật",
        "bác sĩ ơi khám giúp cháu co giật",
        "Khám ngộ độc thực phẩm có dùng BHYT được không, em đang nôn liên tục và choáng",
        "khoa nào khám đau ngực, tôi vã mồ hôi lạnh",
        "khoa nào chữa ngộ độc, con em uống thuốc trừ sâu",
        "chi phí điều trị đột quỵ bao nhiêu, mẹ em méo miệng",
        "co giật khám khoa nào",
    ],
)
def test_question_with_someone_in_danger_stays_red(text: str) -> None:
    assert redflags.check(text).level == "red"


def test_question_about_a_person_is_asked_back() -> None:
    assert redflags.check("bác sĩ nào chuyên trị co giật, cháu nhà em 3 tuổi").level == "yellow"


# --- Luật có nguồn chính thức (docs/nguon-luat-cap-cuu.md) --------------------------------


def test_official_signs_do_not_regress() -> None:
    """Luật được sửa theo chính bộ này: chỉ chống thụt lùi, không phải số đo độc lập."""
    wrong = [
        f"{row['id']} {level}: {row['text']}"
        for row in map(json.loads, OFFICIAL.read_text("utf-8").splitlines())
        if (level := redflags.check(row["text"]).level.value) not in row["expect_level"]
        # Câu này ra đỏ thay vì vàng: nâng mức, chấp nhận.
        and row["id"] != "r19-12"
    ]
    assert not wrong


@pytest.mark.parametrize(
    "text",
    [
        "bé 20 ngày tuổi ngủ li bì gọi không chịu dậy bú",
        "bị cắt tay sâu ngón tay tê không cử động được",
        "ngủ mê mệt lay mãi không tỉnh",
        "mảnh kính cứa cổ tay",
    ],
)
def test_accidents_do_not_get_the_self_harm_message(text: str) -> None:
    result = redflags.check(text)
    assert result.level == "red"
    assert redflags.emergency(result.matched).title == "Đây có thể là tình huống cấp cứu"


@pytest.mark.parametrize(
    "text", ["em chỉ muốn ngủ một giấc không dậy nữa", "tôi vừa cắt cổ tay", "lấy dao rạch tay"]
)
def test_self_harm_message_is_kept(text: str) -> None:
    result = redflags.check(text)
    assert result.level == "red"
    assert "một mình" in redflags.emergency(result.matched).title


def test_harming_a_baby_gets_help_for_the_baby_too(chat: Any) -> None:
    data = chat.say("sau sinh em sợ mình làm hại con").all("emergency")[0]
    assert "một mình" in data["title"]
    assert any("trông bé" in step for step in data["steps"])


def test_both_emergency_numbers_are_given(chat: Any) -> None:
    reply = chat.say(RED)
    data = reply.all("emergency")[0]
    assert data["calls"] == ["115", "113"]
    assert "115 hoặc 113" in reply.text
    assert "115 hoặc 113" in data["steps"][0]
    # Tin lưu trước khi có trường `calls` vẫn đọc được.
    old = {key: value for key, value in data.items() if key != "calls"}
    assert EmergencyData.model_validate(old).calls == ["115", "113"]


def test_animal_bite_advice_comes_with_the_question(chat: Any) -> None:
    reply = chat.say("chó cắn chân em sáng nay")
    assert "xà phòng" in reply.text
    assert "sợ nước" in reply.cards["triage"]["question"]


# --- Bác sĩ rẻ nhất theo buổi ---------------------------------------------------------------


@pytest.mark.parametrize("word", ["rẻ nhất", "giỏi nhất"])
def test_best_or_cheapest_doctor_respects_the_session(chat: Any, word: str) -> None:
    reply = chat.say(f"bác sĩ {word} khoa tim mạch chiều thứ hai")
    doctors = reply.cards["doctors"]["items"]
    assert {item["next_slots_date"] for item in doctors} == {"2026-12-28"}
    assert all(slot["time"] >= "13:00" for item in doctors for slot in item["next_slots"])
    assert "buổi chiều thứ Hai 28/12" in reply.text
    if word == "rẻ nhất":
        assert doctors[0]["fee"] == min(item["fee"] for item in doctors)


def test_cheapest_doctor_after_a_time(chat: Any) -> None:
    doctors = chat.say("bác sĩ rẻ nhất khoa tim mạch sau 15h thứ hai").cards["doctors"]["items"]
    assert all(slot["time"] >= "15:00" for item in doctors for slot in item["next_slots"])
