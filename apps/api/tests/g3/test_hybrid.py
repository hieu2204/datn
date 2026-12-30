"""Tìm kết hợp từ khóa và vector, dùng bộ mã hóa giả nên không cần mô hình thật."""

from datetime import UTC, datetime

import pytest

from app.ai import embed, kb
from app.models import KbDocument


def _vector(text: str) -> list[float]:
    """Câu nói về ví và đoạn nói về giấy tờ "gần nghĩa"; còn lại vuông góc."""
    axis = 0 if ("giấy tờ" in text or "cái ví" in text) else 1 if "gửi xe" not in text else 2
    return [1.0 if index == axis else 0.0 for index in range(embed.SIZE)]


@pytest.fixture
def fake_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(embed, "available", lambda: True)
    monkeypatch.setattr(embed, "encode", lambda texts, kind: [_vector(text) for text in texts])


@pytest.fixture
def document(db):
    item = KbDocument(
        id="thu",
        title="Khám bệnh",
        kind="regulation",
        status="approved",
        ai_use="cite",
        source_label="",
        sources=[],
        summary="",
        body_md="## Cần mang\nXuất trình giấy tờ tùy thân.\n\n## Phòng khám\nTầng hai, nhà A.",
        updated_at=datetime(2026, 12, 1, tzinfo=UTC),
    )
    db.add(item)
    db.flush()
    return item


QUESTION = "lỡ bỏ cái ví ở nhà rồi"


def test_meaning_finds_what_words_miss(db, fake_model, document):
    kb.rebuild_chunks(db, document)
    assert not kb.search(db, QUESTION, hybrid=False).answered
    result = kb.search(db, QUESTION)
    assert result.answered and result.hits[0].chunk.heading == "Cần mang"
    assert result.hits[0].semantic


def test_far_in_meaning_is_still_refused(db, fake_model, document):
    kb.rebuild_chunks(db, document)
    assert not kb.search(db, "chỗ gửi xe ô tô ở đâu").answered


def test_hidden_text_never_gets_a_vector(db, fake_model, document):
    document.body_md += "\n\n## Ghi chú không đưa vào câu trả lời của AI\nGiấy tờ mật."
    kb.rebuild_chunks(db, document)
    hits = kb.search(db, QUESTION, limit=10).hits
    assert all("mật" not in hit.chunk.content for hit in hits)


def test_without_model_search_still_works(db, document):
    kb.rebuild_chunks(db, document)
    assert kb.search(db, QUESTION).answered is False
