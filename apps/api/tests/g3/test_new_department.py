"""Chế độ cơ bản gợi ý được khoa quản trị viên mới thêm."""

from typing import Any

import pytest

pytestmark = pytest.mark.usefixtures("seeded")


@pytest.mark.parametrize(
    "text", ["tôi bị khát nước nhiều và sụt cân", "cho tôi khám khoa nội tiết"]
)
def test_new_department_is_suggested(login: Any, chat: Any, text: str) -> None:
    created = login("admin").post(
        "/api/v1/admin/departments",
        json={
            "name": "Nội tiết",
            "short_name": "Nội tiết",
            "group": "Nội",
            "location": "Tầng 2",
            "description": "Đái tháo đường",
            "symptoms": ["khát nước nhiều", "sụt cân"],
        },
    )
    assert created.status_code == 201
    reply = chat.say(text)
    if "triage" in reply.cards:
        reply = chat.say("Không", action={"type": "triage_answer", "value": "no"})
    assert "khoa Nội tiết" in reply.text.replace("Khoa", "khoa")
