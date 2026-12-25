"""Kho tri thức: nạp, tìm, mức dùng, admin sửa có hiệu lực ngay."""

import json
from typing import Any

import pytest
from sqlalchemy import select

pytestmark = [pytest.mark.keep_db, pytest.mark.usefixtures("seeded")]


def _hidden_lines(admin: Any) -> list[str]:
    """Tiêu đề và từng dòng của mục 4, bỏ ký hiệu markdown như khi hiện cho người dùng."""
    chunks = admin.get("/api/v1/admin/kb/bhyt-2025").json()["chunks"]
    hidden = [chunk for chunk in chunks if chunk["ai_use"] == "none"]
    lines = [line for chunk in hidden for line in (chunk["heading"], *chunk["content"].split("\n"))]
    return [line.replace("**", "").removeprefix("- ").strip() for line in lines if line.strip()]


def test_documents_follow_the_contract(login: Any) -> None:
    items = login("admin").get("/api/v1/admin/kb").json()["items"]
    use = {item["id"]: (item["status"], item["ai_use"]) for item in items}
    assert len(items) == 11
    assert use["chinh-sach-an-tam"] == ("approved", "cite")
    assert use["bhyt-2025"] == ("needs_check", "cite_with_notice")
    assert use["quy-trinh-kham"] == ("needs_check", "cite_with_notice")
    assert use["huong-dan-chon-chuyen-khoa"] == use["lich-nghi-le"] == ("approved", "cite")
    assert sum(value == ("unreviewed", "link_only") for value in use.values()) == 6


@pytest.mark.parametrize(
    "question",
    [
        "tỷ lệ hưởng ngoại trú vượt tuyến không có giấy chuyển tuyến",
        "danh mục 62 bệnh hiếm nghèo gồm bệnh nào",
        "đồng chi trả BHYT hộ nghèo trẻ em dưới 6 tuổi người cao tuổi",
        "điều chưa xác minh không đưa vào câu trả lời của AI",
    ],
)
def test_unverified_section_never_appears(login: Any, chat: Any, db: Any, question: str) -> None:
    from app.models import ToolLog

    admin = login("admin")
    secrets = [*_hidden_lines(admin), "chưa xác minh", "hộ nghèo"]
    assert len(secrets) == 6
    hits = admin.post("/api/v1/admin/kb/search", json={"q": question}).json()["items"]
    reply = chat.say(question)
    # Tiêu đề hội thoại là lời của chính người dùng; mọi thứ khác đều do máy chủ trả lời.
    assert reply.names[0] == "meta"
    assert reply.names.count("meta") == 1
    answer = [reply.meta | {"title": ""}, *(data for _, data in reply.events[1:])]
    logs = db.scalars(select(ToolLog.output).where(ToolLog.conversation_id == chat.id)).all()
    assert logs
    for place in (hits, answer, logs):
        shown = json.dumps(place, ensure_ascii=False).replace("**", "")
        assert [line for line in secrets if line in shown] == []


@pytest.mark.parametrize(
    ("question", "answered"),
    [("Khám BHYT cần mang gì?", True), ("Bệnh viện có chỗ gửi xe không?", False)],
)
def test_search_is_logged_for_the_overview(
    chat: Any, db: Any, question: str, answered: bool
) -> None:
    """Trang tổng quan của admin đếm câu không trả lời được từ đúng hai trường này."""
    from app.models import ToolLog

    chat.say(question)
    logs = db.scalars(select(ToolLog).where(ToolLog.conversation_id == chat.id)).all()
    assert [(log.name, log.output["answered"], log.ok) for log in logs] == [
        ("search_knowledge", answered, True)
    ]


def test_section_stays_hidden_after_an_edit(login: Any) -> None:
    admin = login("admin")
    path = "/api/v1/admin/kb/bhyt-2025"
    body = admin.get(path).json()["body_md"]
    saved = admin.put(path, json={"body_md": body + "\n"}).json()
    hidden = [chunk for chunk in saved["chunks"] if chunk["ai_use"] == "none"]
    assert len(hidden) == 1
    assert hidden[0]["heading"].startswith("4.")


def test_articles_only_give_a_link(chat: Any) -> None:
    reply = chat.say("Xét nghiệm máu có cần nhịn ăn không?")
    source = reply.all("sources")[0]["items"][0]
    assert source["href"] == "/cam-nang/nhin-an-xet-nghiem-mau"
    assert source["notice"] == "Chưa được bác sĩ rà soát"
    assert "8–12" not in reply.raw


def test_edit_changes_the_answer_immediately(login: Any, chat: Any) -> None:
    admin = login("admin")
    path = "/api/v1/admin/kb/chinh-sach-an-tam"
    before = admin.get(path).json()["body_md"]
    old = "Số 1 Đường Minh Họa"
    assert old in chat.say("Bệnh viện nằm ở đâu?").text
    changed = admin.put(path, json={"body_md": before.replace(old, "Số 99 Đường Mới")})
    assert changed.status_code == 200
    try:
        assert "Số 99 Đường Mới" in chat.say("Bệnh viện nằm ở đâu?").text
    finally:
        admin.put(path, json={"body_md": before})


def test_changed_setting_is_added_to_the_policy(chat: Any, db: Any) -> None:
    from app.core import settings_store

    settings_store.set_value(db, "booking.max_reschedules", 5)
    db.commit()
    try:
        assert "đổi tối đa 5 lần" in chat.say("Đổi lịch được mấy lần?").text
    finally:
        settings_store.set_value(db, "booking.max_reschedules", 2)
        db.commit()


def test_create_search_delete(login: Any, chat: Any) -> None:
    admin = login("admin")
    body = {
        "title": "Bãi giữ xe",
        "kind": "policy",
        "status": "approved",
        "ai_use": "cite",
        "source_label": "Bệnh viện An Tâm",
        "body_md": "## Gửi xe\nBãi gửi xe máy ở cổng số 2, miễn phí cho người khám.",
    }
    created = admin.post("/api/v1/admin/kb", json=body)
    assert created.status_code == 201
    document_id = created.json()["id"]
    question = "Bệnh viện có chỗ gửi xe không?"
    hits = admin.post("/api/v1/admin/kb/search", json={"q": question}).json()["items"]
    assert hits[0]["document_id"] == document_id
    assert hits[0]["answered"] is True
    assert "cổng số 2" in chat.say(question).text
    assert admin.delete(f"/api/v1/admin/kb/{document_id}").status_code == 204
    assert admin.get(f"/api/v1/admin/kb/{document_id}").status_code == 404
    assert "chưa có thông tin" in chat.say(question).text


def test_reload_keeps_admin_edits(login: Any, db: Any) -> None:
    from app.ai import kb
    from app.models import KbDocument

    admin = login("admin")
    path = "/api/v1/admin/kb/lich-nghi-le"
    admin.put(path, json={"title": "Lịch nghỉ đã sửa"})
    with db.begin():
        assert kb.load_all(db) == 11
        assert db.get(KbDocument, "lich-nghi-le").title == "Lịch nghỉ đã sửa"
        kb.load_all(db, overwrite=True)
        assert db.get(KbDocument, "lich-nghi-le").title == "Lịch nghỉ lễ của An Tâm"
