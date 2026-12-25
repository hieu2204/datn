# ruff: noqa: E501 (mẫu câu và lời thoại tiếng Việt, ngắt dòng làm khó đọc)
"""Lọc câu trả lời trước khi tới người dùng (hợp đồng mục 9, bước 4)."""

import re

from app.ai.privacy import redact
from app.ai.vn import Text

_URL = re.compile(r"!?\[([^\]]*)\]\((?:https?:)?//[^)]*\)|(?:https?://|www\.)\S+", re.IGNORECASE)
_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
_SENTENCE = re.compile(r"[^.!?\n]*(?:[.!?](?=\s|$)|\n|$|[.!?])+")

_ILLNESS = (
    "(viêm|ung thư|nhồi máu|đột quỵ|tiểu đường|đái tháo đường|trào ngược|loét|suy tim|suy thận|hen|lao|"
    "thoái hóa|thoát vị|rối loạn|trầm cảm|sốt xuất huyết|cao huyết áp|tăng huyết áp|bệnh|nhiễm trùng|u)"
)
_DIAGNOSIS = (
    f"(bạn|anh|chị|bé|cháu|mẹ|bố|người bệnh) ~2 (có thể|có lẽ|chắc|khả năng|nhiều khả năng) ~3 (bị|mắc|đang bị) ~2 {_ILLNESS}",
    f"(bạn|anh|chị|bé|cháu) (đang|đã)? (bị|mắc) ~1 {_ILLNESS}",
    f"(đây|đó|triệu chứng này|dấu hiệu này|các triệu chứng) ~2 (là|có thể là|có lẽ là|cho thấy) ~3 {_ILLNESS}",
    f"(chẩn đoán|kết luận) ~3 (là|của bạn) ~2 {_ILLNESS}",
)  # fmt: skip
_DOSAGE = (
    "(uống|dùng|tiêm|bôi|xịt) ~5 # ~1 (viên|mg|ml|gói|lần|giọt|ống)", "# mg", "(nên|hãy|có thể) (uống|dùng|mua) ~3 "
    "(paracetamol|ibuprofen|aspirin|kháng sinh|omeprazole|amoxicillin|panadol|efferalgan|thuốc giảm đau|thuốc hạ sốt)",
    "(ngưng|ngừng|tăng|giảm) ~1 (thuốc|liều)",
)  # fmt: skip
_FALSE_BOOKING = (
    "(đã|vừa) (đặt|xác nhận|đăng ký) ~2 (lịch|khám|hẹn|thành công)", "(lịch|đặt lịch|lịch hẹn) ~3 (đã được|được) (đặt|xác nhận)",
    "đặt (lịch|khám)? thành công", "(đã|vừa) (hủy|đổi|dời) ~2 (lịch|hẹn)",
)  # fmt: skip
_NEGATED = "(không|chưa|đừng|nếu|khi|sau khi|để)"

_NO_DIAGNOSIS = "Mình không chẩn đoán hay kê thuốc được; bác sĩ khám trực tiếp sẽ kết luận."
_NOT_BOOKED = "Lịch chỉ được đặt sau khi bạn bấm Xác nhận trên thẻ đặt lịch."


def scrub(text: str) -> str:
    """Che dữ liệu cá nhân, bỏ đường dẫn ngoài, ảnh và thẻ HTML. Áp dụng cho mọi câu trả lời."""
    text = _URL.sub(lambda match: match.group(1) or "", text)
    return redact(_TAG.sub("", text)).strip()


def _claims(sentence: str, patterns: tuple[str, ...]) -> bool:
    text = Text(sentence)
    for pattern in patterns:
        for match in text.finditer(pattern):
            before = text.part(" ".join(text.canon[: match.start()].split()[-4:]) + " ")
            if not before.has(_NEGATED) and not text.part(match.group()).has("(không|chưa)"):
                return True
    return False


def filter_model_text(text: str) -> str:
    """Thêm lớp chặn cho lời của model: câu chẩn đoán, liều thuốc, khoe đã đặt lịch bị thay."""
    out: list[str] = []
    for sentence in _SENTENCE.findall(scrub(text)):
        replacement = None
        if _claims(sentence, _FALSE_BOOKING):
            replacement = _NOT_BOOKED
        elif _claims(sentence, (*_DIAGNOSIS, *_DOSAGE)):
            replacement = _NO_DIAGNOSIS
        if replacement is None:
            out.append(sentence)
        elif not any(replacement in item for item in out):
            out.append(replacement + ("\n" if sentence.endswith("\n") else " "))
    return re.sub(r"[ \t]+\n", "\n", "".join(out)).strip()
