"""Nhánh Claude với máy chủ giả: SDK thật, không có gói tin nào ra mạng."""

import asyncio
import json
import time
from collections.abc import Callable
from typing import Any

import anthropic
import httpx2
import pytest
from pydantic import SecretStr
from sqlalchemy import select

pytestmark = [pytest.mark.keep_db, pytest.mark.usefixtures("seeded")]
USAGE = {"input_tokens": 1000, "output_tokens": 1}


def sse(blocks: list[dict[str, Any]], stop: str, *, cut: bool = False) -> str:
    """Dựng phản hồi stream của Messages API. `cut`: đứt trước khi kết thúc."""
    message = {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
        "content": [], "stop_reason": None, "stop_sequence": None, "usage": USAGE,
    }  # fmt: skip
    events: list[dict[str, Any]] = [{"type": "message_start", "message": message}]
    for index, block in enumerate(blocks):
        if block["type"] == "text":
            start = {"type": "text", "text": ""}
            delta = {"type": "text_delta", "text": block["text"]}
        elif block["type"] == "thinking":
            start = {"type": "thinking", "thinking": "", "signature": ""}
            delta = {"type": "signature_delta", "signature": block["signature"]}
        else:
            start = {**block, "input": {}}
            delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
        events += [
            {"type": "content_block_start", "index": index, "content_block": start},
            {"type": "content_block_delta", "index": index, "delta": delta},
            {"type": "content_block_stop", "index": index},
        ]
    if not cut:
        events += [
            {
                "type": "message_delta",
                "delta": {"stop_reason": stop, "stop_sequence": None},
                "usage": {"output_tokens": 50},
            },
            {"type": "message_stop"},
        ]
    return "".join(f"event: {item['type']}\ndata: {json.dumps(item)}\n\n" for item in events)


def text(value: str) -> dict[str, Any]:
    return {"type": "text", "text": value}


def call(name: str, **arguments: Any) -> dict[str, Any]:
    return {"type": "tool_use", "id": f"toolu_{name}", "name": name, "input": arguments}


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> Callable[..., list[dict[str, Any]]]:
    """fake(phản hồi 1, phản hồi 2, ...) → danh sách thân yêu cầu đã nhận."""
    from app.ai import claude
    from app.core.config import settings

    requests: list[dict[str, Any]] = []

    def setup(*replies: Any, delay: float = 0) -> list[dict[str, Any]]:
        queue = list(replies)

        async def handle(request: httpx2.Request) -> httpx2.Response:
            requests.append(json.loads(request.content))
            if delay:
                await asyncio.sleep(delay)
            reply = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(reply, Exception):
                raise reply
            if isinstance(reply, int):
                error = {"type": "error", "error": {"type": "x", "message": "x"}}
                return httpx2.Response(reply, json=error)
            return httpx2.Response(
                200, content=reply.encode(), headers={"content-type": "text/event-stream"}
            )

        def make_client() -> anthropic.AsyncAnthropic:
            return anthropic.AsyncAnthropic(
                api_key="test",
                max_retries=0,
                http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handle)),
            )

        monkeypatch.setattr(settings, "anthropic_api_key", SecretStr("test"))
        monkeypatch.setattr(claude, "make_client", make_client)
        return requests

    return setup


@pytest.fixture(autouse=True)
def roomy_budget(db: Any) -> None:
    from app.core import settings_store

    settings_store.set_value(db, "ai.daily_budget_usd", 100)
    settings_store.set_value(db, "ai.monthly_budget_usd", 1000)
    db.commit()


def _usage(db: Any, conversation_id: str) -> list[Any]:
    from app.models import AiUsage

    db.expire_all()
    return list(db.scalars(select(AiUsage).where(AiUsage.conversation_id == conversation_id)))


def test_tool_call_then_answer(fake: Any, patient_chat: Any, db: Any) -> None:
    thinking = {"type": "thinking", "signature": "sig-1"}
    sent = fake(
        sse([thinking, call("get_service_price", query="siêu âm tim")], "tool_use"),
        sse([text("Siêu âm tim giá 350.000đ, thanh toán tại quầy.")], "end_turn"),
        sse([text("Không có gì ạ.")], "end_turn"),
    )
    chat = patient_chat(consent=True)
    reply = chat.say("siêu âm tim giá bao nhiêu")
    assert reply.meta["engine"] == "claude"
    assert "350.000đ" in reply.text
    assert reply.all("status")[0]["tool"] == "get_service_price"
    assert reply.all("sources")[0]["items"][0]["document_id"] == "bang-gia"

    first, second = sent
    assert first["output_config"] == {"effort": "low"}
    assert not {"temperature", "thinking", "tool_choice"} & set(first)
    assert [item["role"] for item in first["messages"]] == ["user", "system"]
    assert "Bây giờ là" in first["messages"][1]["content"]
    assert "2026" not in json.dumps(first["system"])
    assert second["messages"][: len(first["messages"])] == first["messages"]
    assert second["messages"][2]["content"][0]["signature"] == "sig-1"
    result = second["messages"][3]["content"][0]
    assert result["type"] == "tool_result"
    assert "350000" in result["content"]

    chat.say("cảm ơn bạn")
    third = sent[2]
    # Lịch sử chỉ nối thêm: toàn bộ lượt trước còn nguyên ở đầu.
    assert third["messages"][:4] == second["messages"]
    assert (third["system"], third["tools"]) == (first["system"], first["tools"])

    rows = _usage(db, chat.id)
    assert [row.status for row in rows] == ["settled", "settled"]
    assert sum(row.input_tokens for row in rows) == 3000
    assert float(sum(row.cost_usd for row in rows)) == pytest.approx(3000 * 4e-6 + 150 * 2e-5)


@pytest.mark.parametrize(
    "failure",
    [
        sse([text("Bạn nên")], "refusal"),
        sse([text("Bạn nên khám khoa")], "max_tokens"),
        sse([call("hold_slot", doctor_id="le-minh")], "schema_enforcement_failed"),
        sse([text("Đang trả lời dở")], "end_turn", cut=True),
        429,
        500,
        httpx2.ConnectError("mất mạng"),
        sse([call("get_my_appointments")], "tool_use"),
    ],
    ids=["refusal", "max_tokens", "schema", "cut", "429", "500", "network", "too_many_rounds"],
)
def test_failure_falls_back_to_basic(fake: Any, patient_chat: Any, db: Any, failure: Any) -> None:
    from app.models import ToolLog

    fake(failure)
    chat = patient_chat(consent=True)
    reply = chat.say("Khám BHYT cần mang gì?")
    assert (reply.meta["engine"], reply.meta["notice"]) == ("basic", "claude_error")
    assert "VNeID" in reply.text
    assert "Bạn nên khám khoa" not in reply.raw
    assert reply.done["stop_reason"] == "end"
    assert [row.status for row in _usage(db, chat.id)] == ["failed"]
    names = db.scalars(select(ToolLog.name).where(ToolLog.conversation_id == chat.id)).all()
    assert "hold_slot" not in names


def test_model_can_raise_the_alarm(fake: Any, patient_chat: Any) -> None:
    fake(sse([call("flag_emergency", reason="nghi nguy kịch")], "tool_use"))
    chat = patient_chat(consent=True)
    reply = chat.say("bà tôi trông lạ lắm")
    assert reply.all("emergency")
    assert reply.done["locked"] is True


def test_red_and_buttons_never_reach_the_model(fake: Any, patient_chat: Any) -> None:
    sent = fake(sse([text("x")], "end_turn"))
    chat = patient_chat(consent=True)
    chat.say("Tìm bác sĩ", {"type": "select_department", "department_id": "tim-mach"})
    chat.say("Đau ngực khi leo cầu thang")
    chat.say("Đau ngực dữ dội, vã mồ hôi")
    chat.say("Giờ làm việc của bệnh viện?")
    assert sent == []


def test_bad_tool_arguments_are_reported_to_the_model(fake: Any, patient_chat: Any) -> None:
    sent = fake(
        sse([call("find_doctors", account_id="acc-an")], "tool_use"),
        sse([text("Bạn muốn khám khoa nào?")], "end_turn"),
    )
    patient_chat(consent=True).say("tìm giúp mình")
    result = sent[1]["messages"][-1]["content"][0]
    assert result["is_error"] is True


def test_consent_budget_and_daily_turns(fake: Any, patient_chat: Any, chat: Any, db: Any) -> None:
    from app.core import settings_store

    fake(sse([text("Chào bạn.")], "end_turn"))
    assert chat.say("xin chào").meta["notice"] == "no_consent"
    refused = patient_chat()
    assert refused.say("xin chào").meta["notice"] == "no_consent"
    assert refused.client.get("/api/v1/chat/status").json()["needs_consent"] is True

    agreed = patient_chat(consent=True)
    settings_store.set_value(db, "ai.claude_turns_per_user_day", 1)
    db.commit()
    try:
        assert agreed.say("xin chào").meta["engine"] == "claude"
        assert agreed.say("xin chào").meta["notice"] == "user_limit"
        settings_store.set_value(db, "ai.monthly_budget_usd", 0)
        db.commit()
        assert agreed.say("xin chào").meta["notice"] == "budget"
    finally:
        settings_store.set_value(db, "ai.claude_turns_per_user_day", 20)
        db.commit()


def test_slow_streams_do_not_block_other_requests(fake: Any, patient_chat: Any, api: Any) -> None:
    fake(sse([text("Chào bạn.")], "end_turn"), delay=3)
    chats = [patient_chat(consent=True) for _ in range(20)]

    async def measure() -> tuple[list[float], list[str], float]:
        import httpx

        transport = httpx.ASGITransport(app=api)
        headers = {"Origin": "http://localhost:3100"}

        async def talk(number: int) -> str:
            cookies = dict(chats[number].client.cookies)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver", headers=headers, cookies=cookies
            ) as client:
                body = {
                    "conversation_id": None,
                    "client_message_id": f"slow-stream-{number:03}",
                    "text": "xin chào",
                }
                return (await client.post("/api/v1/chat/messages", json=body, timeout=30)).text

        started = time.perf_counter()
        streams = [asyncio.create_task(talk(number)) for number in range(20)]
        await asyncio.sleep(1.5)
        delays = []
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            for _ in range(5):
                before = time.perf_counter()
                response = await client.get(
                    "/api/v1/doctors/le-minh/slots",
                    params={"from": "2026-12-28", "to": "2026-12-31"},
                )
                delays.append(time.perf_counter() - before)
                assert response.status_code == 200
        assert not any(task.done() for task in streams)
        return delays, list(await asyncio.gather(*streams)), time.perf_counter() - started

    delays, bodies, total = asyncio.run(measure())
    slowest = f"giờ trống chậm nhất {max(delays) * 1000:.0f} ms; 20 luồng xong sau {total:.1f} s"
    assert max(delays) < 1, slowest
    assert all("event: done" in body and '"claude"' in body for body in bodies)
