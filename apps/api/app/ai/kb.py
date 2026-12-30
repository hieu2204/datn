# ruff: noqa: E501 (mẫu câu và lời thoại tiếng Việt, ngắt dòng làm khó đọc)
"""Kho tri thức: nạp tài liệu, cắt đoạn, tìm bằng BM25 không dấu (gói 3)."""

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, time
from itertools import pairwise
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import Float, delete, literal, select
from sqlalchemy.orm import Session

from app.ai import embed
from app.ai.vn import Text, canon, words, words_of
from app.core import clock, settings_store
from app.core.config import ROOT_DIR
from app.core.text import fold
from app.enums import AiUse, KbKind, KbStatus
from app.models import Department, KbChunk, KbDocument, Vector, new_id
from app.schemas.chat import SourceItem

KNOWLEDGE_DIR = ROOT_DIR / "an-tam-data" / "knowledge"
IMAGES = {
    "nhin-an-xet-nghiem-mau": "/images/articles/xet-nghiem.webp",
    "tre-sot": "/images/articles/tre-sot.webp",
}
KINDS = {
    "quy-dinh": KbKind.regulation,
    "quy-trinh": KbKind.process,
    "chinh-sach": KbKind.policy,
    "huong-dan": KbKind.guide,
    "bai-viet": KbKind.article,
}
STATUSES = {
    "chinh-thuc": KbStatus.approved,
    "huong-dan-hanh-chinh": KbStatus.approved,
    "da-doi-chieu-bao-chi": KbStatus.needs_check,
    "tom-tat-can-doi-chieu": KbStatus.needs_check,
    "cho-bac-si-ra-soat": KbStatus.unreviewed,
}
AI_USE = {
    KbStatus.approved: AiUse.cite,
    KbStatus.needs_check: AiUse.cite_with_notice,
    KbStatus.unreviewed: AiUse.link_only,
}
PAGES = {"bhyt-2025": "/huong-dan/bhyt", "quy-trinh-kham": "/huong-dan/quy-trinh"}

# Mục mang chữ này trong tiêu đề không bao giờ tới tay AI, kể cả sau khi admin sửa tài liệu.
_HIDDEN_HEADING = "khong dua vao cau tra loi cua ai"
_MAX_CHUNK = 1500


# --- Nạp và cắt đoạn ----------------------------------------------------------


def split_body(body_md: str, title: str, ai_use: AiUse) -> list[tuple[str, str, AiUse]]:
    """(tiêu đề mục, nội dung, mức dùng). Bảng cắt theo dòng để câu trả lời chỉ gồm đúng dòng đó."""
    out: list[tuple[str, str, AiUse]] = []
    heading, lines, hidden_level = title, [], 0

    def flush() -> None:
        use = AiUse.none if hidden_level else ai_use
        out.extend((name, text, use) for name, text in _split_section(heading, lines))

    for line in body_md.splitlines():
        match = re.match(r"(#{1,6})\s+(.*?)\s*#*$", line)
        if match is None:
            lines.append(line)
            continue
        flush()
        level, name = len(match[1]), match[2].strip()
        heading, lines = (title if level == 1 else name), []
        if hidden_level and level <= hidden_level:
            hidden_level = 0
        if not hidden_level and _HIDDEN_HEADING in fold(name):
            hidden_level = level
    flush()
    return out


def _split_section(heading: str, lines: list[str]) -> list[tuple[str, str]]:
    rows = [line.strip() for line in lines if line.strip().startswith("|")]
    # Dòng trích dẫn mở đầu là ghi chú cho người soạn, không phải câu trả lời.
    prose = "\n".join(
        line for line in lines if not line.strip().startswith(("|", ">")) and line.strip() != "---"
    ).strip()
    out = []
    if prose:
        part = ""
        for block in re.split(r"\n\s*\n", prose):
            if part and len(part) + len(block) > _MAX_CHUNK:
                out.append((heading, part))
                part = ""
            part = f"{part}\n\n{block}".strip()
        out.append((heading, part))
    for row in rows[2:]:
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        if len(cells) >= 2 and any(cells):
            out.append((heading, f"{cells[0]}: {'; '.join(cells[1:])}"))
    return out


def rebuild_chunks(db: Session, document: KbDocument) -> None:
    db.execute(delete(KbChunk).where(KbChunk.document_id == document.id))
    db.add_all(
        KbChunk(
            id=new_id(),
            document_id=document.id,
            position=position,
            heading=heading,
            content=content,
            search_text=" ".join(words(f"{heading} {content}")),
            ai_use=use,
        )
        for position, (heading, content, use) in enumerate(
            split_body(document.body_md, document.title, document.ai_use), start=1
        )
    )
    db.flush()
    embed_chunks(db, document)


def embed_chunks(db: Session, document: KbDocument) -> int:
    """Tính vector cho các đoạn AI được dùng; không có mô hình thì bỏ qua."""
    if not embed.available():
        return 0
    chunks = db.scalars(
        select(KbChunk).where(KbChunk.document_id == document.id, KbChunk.ai_use != AiUse.none)
    ).all()
    texts = [f"{document.title}. {item.heading}. {plain_text(item.content)}" for item in chunks]
    for chunk, vector in zip(chunks, embed.encode(texts, "passage"), strict=True):
        chunk.embedding = vector
    db.flush()
    return len(chunks)


def summarize(body_md: str) -> str:
    """Đoạn văn đầu tiên, bỏ ký hiệu markdown."""
    for block in re.split(r"\n\s*\n", body_md):
        text = plain_text(block).strip()
        if text and not block.lstrip().startswith(("#", "|", ">")):
            return text if len(text) <= 240 else text[:237].rsplit(" ", 1)[0] + "…"
    return ""


def _read(path: Path) -> tuple[dict[str, Any], str]:
    _, front, body = path.read_text(encoding="utf-8").split("---", 2)
    meta = yaml.safe_load(front)
    match = re.match(r"\s*#\s+(.+)\n", body)
    if match:
        meta.setdefault("title", match[1].strip())
        body = body[match.end() :]
    return meta, body.strip()


def _json_safe(value: Any) -> Any:
    """YAML đọc `effective: 2025-07-01` thành date, JSONB cần chuỗi."""
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value if isinstance(value, str | int | float | None) else str(value)


def load_all(db: Session, *, overwrite: bool = False) -> int:
    """Nạp an-tam-data/knowledge vào kb_documents, kb_chunks; trả số tài liệu.

    Tài liệu admin đã sửa được giữ nguyên, trừ khi `overwrite`.
    """
    department_ids = set(db.scalars(select(Department.id)))
    paths = sorted(KNOWLEDGE_DIR.glob("0*.md")) + sorted(KNOWLEDGE_DIR.glob("articles/*.md"))
    for path in paths:
        meta, body = _read(path)
        document = db.get(KbDocument, meta["id"])
        if document and document.updated_by and not overwrite:
            continue
        kind = KINDS[meta["type"]]
        status = STATUSES[meta.get("status") or meta["review_status"]]
        fields = {
            "title": meta["title"],
            "kind": kind,
            "status": status,
            "ai_use": AI_USE[status],
            "source_label": meta.get("source_label") or _source_label(kind, status),
            "sources": _json_safe(meta.get("sources", [])),
            "summary": summarize(body),
            "body_md": body,
            "slug": meta["id"] if kind == KbKind.article else None,
            "department_id": meta["department"]
            if meta.get("department") in department_ids
            else None,
            "read_minutes": meta.get("read_minutes"),
            "image_url": IMAGES.get(meta["id"]),
            "updated_at": datetime.combine(meta["updated"], time(9), tzinfo=clock.VN_TZ).astimezone(
                UTC
            ),
            "updated_by": None,
        }
        if document is None:
            document = KbDocument(id=meta["id"], **fields)
            db.add(document)
        else:
            for name, value in fields.items():
                setattr(document, name, value)
        db.flush()
        rebuild_chunks(db, document)
    return len(paths)


def _source_label(kind: KbKind, status: KbStatus) -> str:
    if kind == KbKind.policy:
        return "Bệnh viện An Tâm"
    if status == KbStatus.needs_check:
        return "Bệnh viện An Tâm tóm tắt, cần đối chiếu văn bản gốc"
    return "Cẩm nang An Tâm, chờ bác sĩ rà soát"


# --- Tìm ----------------------------------------------------------------------

# Từ không mang nội dung khi hỏi; giữ lại các từ đổi nghĩa như "trước", "sau", "muộn".
_STOP_TEXT = (
    "tôi mình em anh chị bạn ơi ạ à nhé nha với cho hỏi xin vui lòng giúp dùm giùm muốn biết là "
    "có không được thì mà và hay hoặc của ở tại về trong này kia đó nào gì sao thế như vậy bao "
    "nhiêu mấy cần phải nên sẽ đã đang bị các những một cái con ra vào đến tới bệnh viện an tâm "
    "ad admin shop cứ nếu khi lúc để theo rồi vẫn còn chưa cũng nữa đi xem thông tin quy định "
    "lỡ nhỡ xíu chút bên mọi người ta tui dạ vâng chỗ hả hở nhỉ thật ai việc làm từ bằng cả vì tại do sao tài khoản"
)
_STOP_EXACT = frozenset(canon(_STOP_TEXT).split())
_STOP = frozenset(words(_STOP_TEXT))

# Cách nói thường gặp → từ dùng trong tài liệu, thêm vào câu hỏi trước khi chấm.
_SYNONYMS: tuple[tuple[str, str], ...] = (
    ("bảo hiểm (y tế|xã hội)?|bhyt|thẻ bảo hiểm", "BHYT"),
    ("(mang|đem|cầm|xuất trình) ~4 (gì|giấy|theo)|(đi )?khám ~3 chuẩn bị (những)? gì|giấy tờ|thủ tục",
     "giấy tờ cần mang"),
    ("(quên|mất|không có|không mang|hết hạn) ~2 thẻ|thẻ giấy", "giấy tờ cần mang thẻ"),
    ("(cccd|căn cước|chứng minh|vneid|vssid)", "căn cước công dân VNeID giấy tờ"),
    ("(dời|đổi|chuyển|lùi|thay đổi) ~2 (lịch|giờ|hẹn|ngày|buổi)", "đổi lịch"),
    ("(hủy|huỷ|bỏ|cancel) ~2 (lịch|hẹn|khám)", "hủy lịch"),
    ("(đến|tới|đi) ~1 (muộn|trễ)|muộn ~2 (phút|giờ|tiếng)|trễ ~2 (phút|giờ|hẹn|tiếng)", "đến muộn thì sao"),
    ("(không đến|vắng|bùng|quên (đi|đến|lịch)|không tới|không đi)", "vắng mặt"),
    ("(bị)? khóa ~2 (đặt|tài khoản|lịch|online)?", "khóa đặt online"),
    ("(mở cửa|đóng cửa|làm việc|giờ khám|giờ hành chính|mấy giờ ~3 (khám|làm|mở|đóng|nghỉ))"
     "|(chủ nhật|thứ bảy|thứ #|cuối tuần|buổi tối|buổi trưa|ngoài giờ|nghỉ trưa) ~3 "
     "(khám|làm|mở|nghỉ|không)", "giờ làm việc"),
    ("(địa chỉ|ở đâu|chỗ nào|nằm ở|đường nào|đường đi)", "địa chỉ"),
    ("(số điện thoại|hotline|tổng đài|gọi ~2 số|liên hệ|số máy|đường dây nóng)", "hotline"),
    ("(email|thư điện tử|gmail)", "email hỗ trợ"),
    ("(giữ chỗ|giữ slot|giữ giờ|giữ ~2 (phút|lâu|chỗ|giờ))", "giữ chỗ khi chọn giờ"),
    ("đặt ~2 trước ~4 (ngày|tháng|tuần|lâu|xa|bao)|đặt trước|(trước|xa) (bao nhiêu|mấy) (ngày|tháng|hôm)",
     "đặt trước tối đa"),
    ("(bao nhiêu|mấy|tối đa|nhiều|#) ~1 (lịch|cuộc hẹn|lịch hẹn)", "lịch sắp tới tối đa mỗi tài khoản"),
    ("(hồ sơ|đặt (lịch)? (hộ|giúp|cho)|người (nhà|thân|khám)|thêm ~2 người)", "hồ sơ người khám"),
    ("(phí|mất tiền|tốn tiền|trả tiền|thanh toán|thu tiền|miễn phí|đặt cọc|trả trước) ",
     "phí đặt lịch online thanh toán"),
    ("(chuyển viện|giấy chuyển|chuyển tuyến|trái tuyến|vượt tuyến|thông tuyến|đúng tuyến)",
     "chuyển tuyến"),
    ("(khám)? (dịch vụ|theo yêu cầu)", "khám dịch vụ"),
    ("(tết|nghỉ lễ|ngày lễ|lễ tết|dịp lễ|giỗ tổ|quốc khánh|30 , 4)", "lịch nghỉ lễ Tết"),
    ("(quy trình|các bước|trình tự|khám như thế nào|đi khám ~3 thế nào|đến ~2 làm gì)",
     "quy trình khám bệnh khi đã đặt lịch online"),
    ("(không (cần)? đặt|chưa đặt|(đi|đến|tới|vào|khám) (thẳng|trực tiếp|luôn)|không hẹn)",
     "khi không đặt lịch trước"),
    ("(đánh giá|nhận xét|review|chấm điểm)", "đánh giá bác sĩ"),
    ("(cấp cứu|khẩn cấp)", "cấp cứu"),
    ("(khám khoa nào|khoa nào|chuyên khoa nào)", "chọn khoa"),
    ("(nhịn ăn|nhịn đói)", "nhịn ăn xét nghiệm máu"),
)  # fmt: skip


@dataclass(frozen=True)
class Hit:
    chunk: KbChunk
    document: KbDocument
    score: float
    coverage: float
    # Đủ gần về nghĩa dù ít trùng từ; chỉ đặt cho đoạn đứng đầu.
    semantic: bool = False


@dataclass(frozen=True)
class SearchResult:
    hits: list[Hit]
    answered: bool


MIN_SCORE = 3.0
MIN_COVERAGE = 0.5
# Cosine tối thiểu để trả lời chỉ dựa vào nghĩa, đo bằng evals/run_retrieval.py. Câu ngoài phạm vi
# lên tới 0,875 nên đặt cao: thà chưa trả lời còn hơn trích nhầm đoạn.
MIN_SIMILARITY = 0.88
_RRF_K = 10


def _terms(tokens: list[str]) -> list[str]:
    return tokens + [f"{first}_{second}" for first, second in pairwise(tokens)]


def _query_terms(query: str) -> tuple[list[str], list[str]]:
    """(từ nội dung người dùng gõ mà từ đồng nghĩa chưa giải thích, từ thêm từ đồng nghĩa)."""
    text = Text(query)
    added: list[str] = []
    rest = text
    for pattern, expansion in _SYNONYMS:
        if text.has(f"({pattern.strip()})"):
            added += words(expansion)
            while leftover := rest.find(f"({pattern.strip()})"):
                rest = rest.cut(leftover)
    # "thú cưng" không phải "thứ cũng": tin có dấu thì lọc từ thừa theo đúng dấu.
    stop = _STOP if text.plain else _STOP_EXACT
    kept = [word for word in rest.canon.split() if word[0].isalpha() and word not in stop]
    return words_of(kept), added


def search(db: Session, query: str, limit: int = 5, *, hybrid: bool = True) -> SearchResult:
    """Đọc thẳng từ CSDL mỗi lần: kho chỉ vài chục đoạn, admin sửa là có hiệu lực ngay.

    Từ khóa đủ căn cứ thì giữ nguyên kết quả; chưa đủ mới xét thêm độ gần nghĩa (nếu có mô hình).
    """
    rows = db.execute(
        select(KbChunk, KbDocument)
        .join(KbDocument, KbDocument.id == KbChunk.document_id)
        .where(KbChunk.ai_use != AiUse.none, KbDocument.ai_use != AiUse.none)
        .order_by(KbDocument.id, KbChunk.position)
    ).all()
    own, added = _query_terms(query)
    # Một từ trơ trọi ("đầu tiên", "chán") khớp được nhiều đoạn mà không nói lên câu hỏi nào.
    if not rows or not (len(own) > 1 or added):
        return SearchResult([], False)

    bags = [
        Counter(_terms(chunk.search_text.split()) + _terms(words(chunk.heading)))
        for chunk, _ in rows
    ]
    titles = [set(words(document.title)) for _, document in rows]
    lengths = [sum(bag.values()) for bag in bags]
    average = sum(lengths) / len(lengths)
    frequency = Counter(term for bag in bags for term in set(bag))

    def idf(term: str) -> float:
        count = frequency[term]
        return math.log(1 + (len(rows) - count + 0.5) / (count + 0.5))

    known = dict.fromkeys(own)
    meaningful = [term for term in dict.fromkeys(added) if term not in _STOP]
    wanted = known | dict.fromkeys(meaningful)
    query_terms = dict.fromkeys(_terms(own) + _terms(added))
    total = sum(idf(term) for term in wanted) or 1.0
    hits = []
    for (chunk, document), bag, title, length in zip(rows, bags, titles, lengths, strict=True):
        score = sum(
            idf(term) * bag[term] * 2.2 / (bag[term] + 1.2 * (0.25 + 0.75 * length / average))
            for term in query_terms
            if bag[term] and (term in known or term not in _STOP)
        )
        if score <= 0:
            continue
        coverage = sum(idf(term) for term in wanted if bag[term] or term in title) / total
        hits.append(
            Hit(chunk, document, round(score * (0.5 + coverage / 2), 2), round(coverage, 2))
        )
    hits.sort(key=lambda hit: -hit.score)
    if hits and is_enough(hits[0]):
        return SearchResult(hits[:limit], True)
    closeness = similarities(db, query) if hybrid else {}
    if not closeness:
        return SearchResult(hits[:limit], False)
    return _blend(rows, hits, closeness, limit)


def _blend(
    rows: Sequence[Any], hits: list[Hit], closeness: dict[str, float], limit: int
) -> SearchResult:
    """Trộn hai bảng xếp hạng theo thứ hạng (reciprocal rank fusion), không so điểm khác thang."""
    found = {hit.chunk.id: hit for hit in hits}
    for chunk, document in rows:
        if chunk.id in closeness:
            found.setdefault(chunk.id, Hit(chunk, document, 0.0, 0.0))
    fused: dict[str, float] = {}
    by_meaning = sorted(closeness, key=closeness.__getitem__, reverse=True)
    for ranking in ([hit.chunk.id for hit in hits], by_meaning):
        for rank, chunk_id in enumerate(ranking, start=1):
            fused[chunk_id] = fused.get(chunk_id, 0) + 1 / (_RRF_K + rank)
    order = sorted(fused, key=fused.__getitem__, reverse=True)
    nearest = by_meaning[0]
    if closeness[nearest] < MIN_SIMILARITY:
        return SearchResult([found[chunk_id] for chunk_id in order[:limit]], False)
    order = [chunk_id for chunk_id in order if chunk_id != nearest]
    first = replace(found[nearest], semantic=True)
    return SearchResult([first, *(found[chunk_id] for chunk_id in order[: limit - 1])], True)


def similarities(db: Session, query: str) -> dict[str, float]:
    """Độ gần nghĩa (cosine) của câu hỏi với từng đoạn AI được dùng; rỗng khi không có mô hình."""
    if not embed.available():
        return {}
    vector = literal(embed.encode([query], "query")[0], Vector(embed.SIZE))
    distance = KbChunk.embedding.op("<=>", return_type=Float)(vector)
    rows = db.execute(
        select(KbChunk.id, distance)
        .join(KbDocument, KbDocument.id == KbChunk.document_id)
        .where(
            KbChunk.embedding.is_not(None),
            KbChunk.ai_use != AiUse.none,
            KbDocument.ai_use != AiUse.none,
        )
    )
    return {chunk_id: 1 - value for chunk_id, value in rows}


def is_enough(hit: Hit) -> bool:
    # Bảng chọn khoa chứa rất nhiều từ thường gặp nên phải khớp gần hết câu hỏi.
    if hit.semantic:
        return True
    needed = 0.8 if hit.document.kind == KbKind.guide else MIN_COVERAGE
    return hit.score >= MIN_SCORE and hit.coverage >= needed


# --- Dùng kết quả -------------------------------------------------------------

_NOTICES = {AiUse.cite_with_notice: "Cần đối chiếu", AiUse.link_only: "Chưa được bác sĩ rà soát"}

# Dòng chính sách có con số admin đổi được trong trang Cài đặt.
_LIVE_SETTINGS: dict[str, tuple[str, str]] = {
    "giu cho khi chon gio": ("booking.hold_minutes", "giữ chỗ {} phút"),
    "dat truoc toi da": ("booking.book_ahead_days", "đặt trước tối đa {} ngày"),
    "doi lich": ("booking.max_reschedules", "mỗi lịch đổi tối đa {} lần"),
    "doi/huy lich": ("booking.change_cancel_min_hours", "đổi, hủy trước giờ khám ít nhất {} giờ"),
    "tinh vang mat": ("booking.no_show_after_minutes", "tính vắng mặt sau {} phút"),
    "khoa dat online": ("booking.no_show_lock_days", "khóa đặt online {} ngày"),
    "lich sap toi": ("booking.max_upcoming", "tối đa {} lịch sắp tới mỗi tài khoản"),
    "ho so nguoi kham": ("booking.max_patient_profiles", "tối đa {} hồ sơ mỗi tài khoản"),
}


def plain_text(markdown: str) -> str:
    """Web hiện văn bản thuần, nên bỏ ký hiệu markdown và thay gạch đầu dòng."""
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", markdown)
    text = re.sub(r"\*\*|__|`", "", text)
    text = re.sub(r"(?m)^\s*\*(?!\s)(.+?)\*\s*$", r"\1", text)
    text = re.sub(r"(?m)^\s*[-*]\s+", "• ", text)
    text = re.sub(r"(?m)^\s*>\s?|^\s*#{1,6}\s+", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def answer_text(db: Session, hit: Hit, query: str = "") -> str | None:
    """Nội dung trích được; None với tài liệu chỉ được dẫn link."""
    if AiUse.link_only in (hit.chunk.ai_use, hit.document.ai_use):
        return None
    content = plain_text(hit.chunk.content)
    if hit.document.kind == KbKind.policy:
        label = fold(content.split(":", 1)[0])
        if live := _LIVE_SETTINGS.get(label):
            value = settings_store.get(db, live[0])
            if str(value) not in re.findall(r"\d+", content):
                content += f"\nHệ thống hiện đang áp dụng: {live[1].format(value)}."
    if len(content) <= 700:
        return content
    # Đoạn dài: giữ các dòng liên quan nhất, theo đúng thứ tự gốc.
    own, added = _query_terms(query)
    wanted = set(own + added) - _STOP
    lines = [line for line in content.splitlines() if line.strip()]
    ranked = sorted(range(len(lines)), key=lambda i: (-len(wanted & set(words(lines[i]))), i))
    kept, size = [], 0
    for index in ranked:
        if size + len(lines[index]) <= 700 or not kept:
            kept.append(index)
            size += len(lines[index])
    return "\n".join(lines[index] for index in sorted(kept))


def source_of(hit: Hit) -> SourceItem:
    document = hit.document
    notice = _NOTICES.get(hit.chunk.ai_use) or _NOTICES.get(document.ai_use)
    if notice is None and document.kind == KbKind.guide:
        notice = "Hướng dẫn hành chính, chưa được người có chuyên môn y duyệt"
    href = f"/cam-nang/{document.slug}" if document.slug else PAGES.get(document.id)
    return SourceItem(
        document_id=document.id,
        title=document.title,
        heading=hit.chunk.heading,
        notice=notice,
        href=href,
    )
