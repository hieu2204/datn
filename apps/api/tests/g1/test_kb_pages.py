"""Cẩm nang và hướng dẫn đọc từ kb_documents; tài liệu tạo tay để không phụ thuộc nội dung thật."""

import pytest

from app.models import KbChunk, KbDocument
from app.services.catalog import without_sections
from tests.g1.helpers import vn

AT = vn("2026-12-12 00:00")
BODY = """# Khám BHYT

Mở đầu

## 1. Giấy tờ
CCCD

## 4. Ghi chú nội bộ
Ẩn
### Con
Ẩn nữa

## 5. Cuối
Hết"""


@pytest.fixture
def documents(db, make_doctor):
    make_doctor()
    common = {"summary": "Tóm tắt", "source_label": "Nguồn", "updated_at": AT}
    db.add(
        KbDocument(
            id="bhyt-2025",
            title="Khám BHYT",
            kind="regulation",
            status="needs_check",
            ai_use="cite_with_notice",
            sources=[{"title": "Luật 51/2024/QH15", "ref": "https://example.com/luat"}],
            body_md=BODY,
            **common,
        )
    )
    db.add_all(
        KbDocument(
            id=f"bai-{index}",
            slug=f"bai-{index}",
            title=f"Bài {index}",
            kind="article",
            status="unreviewed",
            ai_use="link_only",
            sources=["Tổng hợp"],
            body_md="Nội dung",
            department_id="tim-mach" if index == 1 else None,
            read_minutes=4,
            **common,
        )
        for index in (1, 2, 3)
    )
    db.flush()
    db.add_all(
        KbChunk(
            document_id="bhyt-2025",
            position=position,
            heading=heading,
            content="x",
            search_text="x",
            ai_use=ai_use,
        )
        for position, (heading, ai_use) in enumerate(
            [("1. Giấy tờ", "cite_with_notice"), ("4. Ghi chú nội bộ", "none")]
        )
    )
    db.commit()


def test_guide_hides_internal_sections(client, documents):
    body = client.get("/api/v1/guides/bhyt-2025").json()
    assert "Ẩn" not in body["body_md"] and "CCCD" in body["body_md"]
    assert body["body_md"].endswith("## 5. Cuối\nHết")
    assert body["sources"] == [{"title": "Luật 51/2024/QH15", "ref": "https://example.com/luat"}]
    assert body["status"] == "needs_check"
    assert client.get("/api/v1/guides/quy-trinh-kham").status_code == 404


def test_articles(client, documents):
    page = client.get("/api/v1/articles", params={"page_size": 2}).json()
    assert (page["total"], len(page["items"])) == (3, 2)
    mine = client.get("/api/v1/articles", params={"department_id": "tim-mach"}).json()
    assert [item["slug"] for item in mine["items"]] == ["bai-1"]
    assert mine["items"][0]["department"]["name"] == "Tim mạch"
    detail = client.get("/api/v1/articles/bai-1").json()
    assert (detail["sources"], detail["review_status"]) == (
        [{"title": "Tổng hợp", "ref": None}],
        "unreviewed",
    )
    # Quy định không phải bài viết nên không mở được bằng đường dẫn cẩm nang.
    assert client.get("/api/v1/articles/bhyt-2025").status_code == 404


def test_without_sections_leaves_text_untouched():
    assert without_sections(BODY, set()) == BODY
