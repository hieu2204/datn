"""Dữ liệu mẫu nạp một lần cho cả gói; mỗi test tự tạo tài khoản và hội thoại riêng."""

import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any
from uuid import uuid4

import pytest


@pytest.fixture(scope="module")
def seeded(wipe_db: Callable[[], None]) -> Iterator[Any]:
    """CSDL đã demo-reset, đồng hồ đứng ở ngày demo 23/12/2026. Dùng với marker keep_db."""
    from app.core import clock
    from app.core.db import SessionLocal
    from app.seed import demo

    wipe_db()
    with SessionLocal.begin() as db:
        plan = demo.reset(db, datetime(2026, 12, 23, 8, tzinfo=clock.VN_TZ))
    yield plan
    wipe_db()


@dataclass
class Reply:
    events: list[tuple[str, dict[str, Any]]]
    raw: str
    status: int = 200
    body: dict[str, Any] = field(default_factory=dict)

    def all(self, name: str) -> list[dict[str, Any]]:
        return [data for event, data in self.events if event == name]

    @property
    def names(self) -> list[str]:
        return [event for event, _ in self.events]

    @property
    def text(self) -> str:
        return "".join(item["text"] for item in self.all("delta"))

    @property
    def cards(self) -> dict[str, dict[str, Any]]:
        return {item["type"]: item for item in self.all("card")}

    @property
    def meta(self) -> dict[str, Any]:
        return self.all("meta")[-1]

    @property
    def done(self) -> dict[str, Any]:
        return self.all("done")[0]


def parse(raw: str) -> list[tuple[str, dict[str, Any]]]:
    events = []
    for block in raw.split("\n\n"):
        if block.startswith("event: "):
            name, data = block.split("\n", 1)
            events.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return events


class Chat:
    """Một cửa sổ chat: nhớ conversation_id giữa các lượt."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.id: str | None = None

    def say(
        self, text: str, action: dict[str, Any] | None = None, message_id: str | None = None
    ) -> Reply:
        response = self.client.post(
            "/api/v1/chat/messages",
            json={
                "conversation_id": self.id,
                "client_message_id": message_id or str(uuid4()),
                "text": text,
                "action": action,
            },
        )
        if response.status_code != 200:
            return Reply([], response.text, response.status_code, response.json())
        reply = Reply(parse(response.text), response.text)
        self.id = reply.meta["conversation_id"]
        return reply


@pytest.fixture
def chat(seeded: None, client: Any) -> Chat:
    """Khách chưa đăng nhập."""
    return Chat(client)


@pytest.fixture
def patient_chat(
    seeded: None, make_account: Any, make_patient: Any, login: Any
) -> Callable[..., Chat]:
    """Bệnh nhân có hồ sơ của mình. `consent=True` là đã đồng ý dùng Claude."""

    def create(*, consent: bool = False) -> Chat:
        account = make_account("patient", ai_consent_at=datetime.now(UTC) if consent else None)
        profile = make_patient(account, dob=date(1992, 3, 12))
        window = Chat(login(account))
        window.account, window.profile = account, profile
        return window

    return create
