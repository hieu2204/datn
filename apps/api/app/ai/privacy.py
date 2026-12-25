"""Che dữ liệu cá nhân trong tin nhắn, trước khi lưu và trước khi gửi model."""

import re
from typing import Any

from app.core.masking import mask_bhyt, mask_phone

_BOOKING_CODE = re.compile(r"\bBK-\d{8}-\d{4,}\b", re.IGNORECASE)
_EMAIL = re.compile(r"[\w.+-]+ ?(?:@|\(at\)|\[at\]) ?[\w-]+(?:\.[\w-]+)+", re.IGNORECASE)
_SEP = r"[\s.\-]?"
# Số điện thoại hay được viết tách nhóm: "0912 - 345 - 678", "0912/345/678", "0912,345,678".
_PHONE_SEP = r"(?:\s{0,3}[.\-–—()/]?\s{0,3}|,)"
_INVISIBLE = re.compile("[\u200b-\u200d\u2060\ufeff]")
# Ngày và số tiền không phải dữ liệu cá nhân, đừng để luật dãy số dài nuốt mất.
_DATE = re.compile(
    r"(?<!\d)(?:\d{1,2}([/.\-])\d{1,2}\1(?:19|20)\d\d|(?:19|20)\d\d-\d\d-\d\d)(?!\d)"
)
_MONEY = re.compile(
    r"(?<!\d)(?<!\d[.\-\s])(?:[1-9]\d?\.\d{3}\.\d{3}|[1-9]\d{0,2}\.\d{3})(?![.\s\-]?\d{1,2}(?!\d))(?!\.?\d)"
)
_BHYT = re.compile(rf"\b[A-Za-z]{{2}}{_SEP}(?:\d{_SEP}){{12}}\d\b")
_CCCD = re.compile(rf"(?<!\d)0(?:{_SEP}\d){{11}}(?!\d)")
_PHONE = re.compile(
    rf"(?<!\d)(?:(?:\+|00)?84\)?{_PHONE_SEP}(?:0\)?)?|0){_PHONE_SEP}[235789](?:{_PHONE_SEP}\d){{8,9}}(?!\d)"
)
# Dãy số dài khác (thẻ ngân hàng, CMND 9 số): không có lý do gì để giữ.
_LONG_NUMBER = re.compile(rf"(?<![\d-])\d(?:{_SEP}\d){{8,18}}(?!\d)")


def _hide_phone(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group())
    digits = "0" + re.sub(r"^(?:0084|84|)0?", "", digits)
    return (mask_phone(digits) or "") if len(digits) == 10 else "[số đã ẩn]"


def redact(text: str) -> str:
    """Che email, thẻ BHYT, CCCD, số điện thoại; giữ nguyên mã lịch hẹn BK-..."""
    kept: list[str] = []

    def keep(match: re.Match[str]) -> str:
        kept.append(match.group().upper())
        return f"\x00{chr(0xE000 + len(kept) - 1)}\x00"

    text = _INVISIBLE.sub("", text)
    text = _BOOKING_CODE.sub(keep, text)
    text = _DATE.sub(keep, text)
    text = _EMAIL.sub("[email đã ẩn]", text)
    text = _BHYT.sub(lambda m: mask_bhyt(re.sub(r"[\s.\-]", "", m.group())) or "", text)
    text = _CCCD.sub("[CCCD đã ẩn]", text)
    text = _PHONE.sub(_hide_phone, text)
    text = _MONEY.sub(keep, text)
    text = _LONG_NUMBER.sub("[số đã ẩn]", text)
    return re.sub("\x00(.)\x00", lambda m: kept[ord(m.group(1)) - 0xE000], text)


def redact_json(value: Any) -> Any:
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {key: redact_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_json(item) for item in value]
    return value
