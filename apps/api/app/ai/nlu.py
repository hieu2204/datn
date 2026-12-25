# ruff: noqa: E501 (mẫu câu và lời thoại tiếng Việt, ngắt dòng làm khó đọc)
"""Hiểu ngày, giờ, bác sĩ, người khám trong câu tiếng Việt của người dùng (chế độ cơ bản)."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, time, timedelta

from app.ai.vn import Text, canon
from app.enums import Relation, Session

NUMBERS = {
    "một": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "sáu": 6, "bảy": 7, "bẩy": 7,
    "tám": 8, "chín": 9, "mười": 10, "mười một": 11, "mười hai": 12,
}  # fmt: skip
_NUMBER = "(#|" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + ")"
WEEKDAYS = {
    1: "(hai|2)", 2: "(ba|3)", 3: "(tư|bốn|4)", 4: "(năm|5)", 5: "(sáu|6)", 6: "(bảy|bẩy|7)",
}  # fmt: skip
WEEKDAY_NAMES = ("thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật")


@dataclass
class When:
    """Khoảng ngày và giờ người dùng nêu. Ngày cụ thể thì date_from == date_to."""

    date_from: date | None = None
    date_to: date | None = None
    session: Session | None = None
    at: time | None = None
    after: time | None = None
    before: time | None = None
    earliest: bool = False
    # Người dùng nói rõ một ngày đã qua ("hôm qua", "20/12" khi hôm nay là 23/12).
    in_past: bool = False
    evening: bool = False

    @property
    def day(self) -> date | None:
        return self.date_from if self.date_from == self.date_to else None

    def __bool__(self) -> bool:
        return bool(
            self.date_from or self.session or self.at or self.after or self.before or self.earliest
        )


def _to_int(word: str) -> int | None:
    word = word.strip()
    if re.fullmatch(r"\d+(\.0)?", word):
        return int(float(word))
    for name, value in NUMBERS.items():
        exact = canon(name).strip()
        if word in (exact, re.sub(r"[\d^(+|]", "", exact)):
            return value
    return None


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _explicit_date(text: Text, today: date) -> tuple[date | None, re.Match[str] | None]:
    # "25/12", "25/12/2026", "ngày 25 tháng 12", "25-12".
    raw = re.search(
        r"(?<![\d/])(\d{1,2})\s*[/\-]\s*(\d{1,2})(?:\s*[/\-]\s*(\d{4}|\d{2}))?(?![\d/])", text.raw
    )
    if raw is None:
        raw = re.search(
            r"(?i)(?:ngày|ngay)?\s*(\d{1,2})\s*(?:tháng|thang)\s*(\d{1,2})(?:\s*(?:năm|nam)?\s*(\d{4}))?",
            text.raw,
        )
    if raw:
        day, month = int(raw.group(1)), int(raw.group(2))
        if raw.group(3):
            year = int(raw.group(3))
            return _safe_date(year + 2000 if year < 100 else year, month, day), raw
        value = _safe_date(today.year, month, day)
        # Tháng 12 nói "3/1" là năm sau; "20/12" khi đang 23/12 là ngày vừa qua.
        if value and (today - value).days > 60:
            value = _safe_date(today.year + 1, month, day)
        return value, raw
    match = text.find("(ngày|hôm|mùng|mồng) # ")
    if match:
        day = _to_int(match.group().split()[-1]) or 0
        value = _safe_date(today.year, today.month, day)
        if value is None or value < today:
            following = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
            value = _safe_date(following.year, following.month, day)
        return value, match
    return None, None


def _weekday(text: Text) -> int | None:
    """0 là thứ Hai … 6 là Chủ nhật."""
    if text.has("chủ nhật", "chúa nhật"):
        return 6
    for number, names in WEEKDAYS.items():
        if text.has(f"thứ {names}", f"t <{number + 1}>"):
            return number - 1
    return None


def parse_when(raw: str, today: date) -> When:
    # Bỏ "bác sĩ Mai", "chị Mai" để tên người không thành ngày mai.
    text = Text(raw)
    for pattern in (
        "(bác sĩ|cô|chị|anh|em|đặng|tên) mai (không|,|.|$|còn|có|khám|giá|phí)",
        "đặng mai",
    ):
        if (match := text.find(pattern)) and not text.has("(ngày|sáng|chiều) mai"):
            text = text.cut(match)
    # "Ho 2 tuần nay", "mấy hôm nay" là bệnh kéo dài bao lâu, không phải ngày muốn khám.
    while match := text.find(f"({_NUMBER}|mấy|vài|cả|suốt) (hôm|ngày|bữa|tuần|tháng) nay"):
        text = text.cut(match)
    when = When()
    monday = today - timedelta(days=today.weekday())
    weekday = _weekday(text)
    explicit, _ = _explicit_date(text, today)

    if explicit:
        when.date_from = when.date_to = explicit
        when.in_past = explicit < today
    elif weekday is not None:
        if text.has("tuần (sau|tới)"):
            value = monday + timedelta(days=7 + weekday)
        elif text.has("tuần này"):
            value = monday + timedelta(days=weekday)
        elif text.has("tuần sau nữa"):
            value = monday + timedelta(days=14 + weekday)
        else:
            value = today + timedelta(days=(weekday - today.weekday()) % 7)
        when.date_from = when.date_to = value
        when.in_past = value < today
    elif text.has(
        "(hôm nay|bữa nay|(sáng|trưa|chiều|tối) nay|trong ngày|ngay bây giờ|bây giờ luôn)"
    ):
        when.date_from = when.date_to = today
    elif text.has("(ngày|bữa|sáng|chiều|trưa)? (kia|mốt|!mốt)", "ngày mốt") and not text.has(
        "trước kia"
    ):
        when.date_from = when.date_to = today + timedelta(days=2)
    elif text.has(
        "(ngày|sáng|chiều|trưa|tối|hôm|bữa|từ) mai",
        "!mai",
        "mai (có|được|còn|đi|khám|mình|em|tôi|bs|bác)",
    ):
        when.date_from = when.date_to = today + timedelta(days=1)
    elif text.has("hôm qua", "hôm trước"):
        when.in_past = True
    elif match := text.find(f"{_NUMBER} (ngày|hôm|bữa) (nữa|tới|sau)"):
        days = _to_int(match.group().rsplit(" ", 3)[0]) or 0
        when.date_from = when.date_to = today + timedelta(days=days)
    elif text.has("cuối tuần"):
        saturday = monday + timedelta(
            days=5 + (7 if today.weekday() > 5 or text.has("tuần sau") else 0)
        )
        when.date_from = when.date_to = saturday
    elif text.has("tuần (sau|tới)", "đầu tuần sau"):
        when.date_from, when.date_to = monday + timedelta(days=7), monday + timedelta(days=13)
    elif text.has("tuần này", "(mấy|vài) (ngày|hôm) (tới|nữa)", "trong tuần"):
        when.date_from, when.date_to = today, monday + timedelta(days=6)
    elif text.has("tháng (sau|tới)"):
        first = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
        when.date_from, when.date_to = first, first + timedelta(days=13)

    if text.has("(sáng|buổi sáng)"):
        when.session = Session.morning
    elif text.has("(chiều|buổi chiều|đầu giờ chiều|trưa)"):
        when.session = Session.afternoon
    when.evening = text.has(
        "(buổi tối|tối (nay|mai|thứ|chủ|có|không)|ngoài giờ|ban đêm|sau <1[7-9]|2[0-3]> giờ)"
    )
    when.earliest = text.has(
        "(sớm|gần|nhanh) nhất", "càng sớm càng tốt", "sớm (sớm|chút|được không)", "gấp",
        "(lúc|giờ|ngày) nào cũng được", "giờ (nào)? gần nhất",
    )  # fmt: skip
    _parse_time(raw, text, when)
    return when


_CLOCK = re.compile(
    r"(?<![\d/])(\d{1,2})\s*(?:giờ|gio|h|g|:)\s*(\d{2}|rưỡi|ruoi)?(?!\d)(?!\s*(?:/|nữa|nua|đồng hồ|nay))",
    re.IGNORECASE,
)


def _parse_time(raw: str, text: Text, when: When) -> None:
    lowered = raw.lower()
    match = _CLOCK.search(lowered)
    if match:
        hour, tail = int(match.group(1)), match.group(2) or ""
        minute = 30 if tail in ("rưỡi", "ruoi") else int(tail or 0)
        before = lowered[: match.start()]
    else:
        spoken = text.find(f"(lúc|khoảng|tầm|hồi)? {_NUMBER} (giờ rưỡi|giờ|rưỡi)")
        if spoken is None or text.has("giờ làm việc"):
            return
        found = re.sub(r"^(lu1c|luc|khoa3ng|khoang|ta\^2m|tam|ho\^2i|hoi) ", "", spoken.group())
        value = _to_int(re.split(r" (?:gio|gio\+2|ru)", " " + found)[0])
        if value is None:
            return
        hour, minute = value, 30 if text.part(found).has("rưỡi") else 0
        before = text.canon[: spoken.start()]
    if hour > 23 or minute > 59:
        return
    # Phòng khám làm 7:00–17:00: "2 giờ" là 14:00, "8 giờ" là 8:00 trừ khi nói tối.
    if hour < 7 and not text.has("(sáng sớm|khuya|đêm)"):
        hour += 12
    if when.evening and hour < 12:
        hour += 12
    value = time(hour, minute)
    lead = " ".join(before.split()[-2:])
    if re.search(r"(?<!tuần )(?<!tuan )(sau|từ|tu2?)( khoảng| lúc)?$", lead) and not re.search(
        r"tu(ần|an|\^2n) sau( lúc| khoảng| lu1c)?$", before.strip()
    ):
        when.after = value
    elif re.search(r"(trước|truoc|tru\+o\+c1)( khoảng| lúc)?$", lead):
        when.before = value
    else:
        when.at = value
        when.session = Session.morning if hour < 12 else Session.afternoon


def describe_day(value: date, today: date) -> str:
    names = {0: "hôm nay", 1: "ngày mai"}
    name = names.get((value - today).days)
    label = f"{WEEKDAY_NAMES[value.weekday()]} {value:%d/%m}"
    return f"{name} ({label})" if name else label


@dataclass(frozen=True)
class DoctorName:
    id: str
    name: str
    display_name: str
    department_id: str


def find_doctors(raw: str, doctors: Iterable[DoctorName]) -> list[DoctorName]:
    """Bác sĩ được nhắc tên. Khớp họ tên trước, rồi "bác sĩ Minh" theo tên gọi."""
    text = Text(raw)
    everyone = list(doctors)
    full = [doctor for doctor in everyone if text.find(doctor.name)]
    if full:
        # "Đỗ Tuấn" không được kéo theo người khác trùng tên gọi.
        longest = max(len(doctor.name) for doctor in full)
        return [doctor for doctor in full if len(doctor.name) == longest]
    if (name := unknown_doctor_name(raw)) and " " in name:
        # "bác sĩ Hương Giang" không phải là bác sĩ Nguyễn Hương.
        return []
    return [
        doctor
        for doctor in everyone
        if (match := text.find(f"(bác sĩ|bác sỹ|thầy|cô) {doctor.name.split()[-1]}"))
        and not _is_common_word(doctor.name.split()[-1], text.canon[match.end() :])
    ]


def _is_common_word(name: str, after: str) -> bool:
    """ "bác sĩ khoa nhi", "bac si thu 2" không phải bác sĩ tên Khoa, tên Thư."""
    following = after.split(" ", 1)[0]
    if name == "Khoa":
        return following not in {"", ",", ".", "co1", "co", "co2n", "con", "kha1m", "kham", "nga2y"}
    return name == "Thư" and (following[:1].isdigit() or following in {"hai", "ba", "tu", "bay"})


def unknown_doctor_name(raw: str) -> str | None:
    """Tên viết hoa sau "bác sĩ" mà không có trong danh sách, để trả lời cho đúng."""
    match = re.search(
        r"(?:[Bb]ác s[ĩỹ]|[Bb][Ss]\.?|BÁC SĨ)\s+((?:[A-ZĐÀ-Ỹ][a-zà-ỹ]+\s?){1,4})", raw
    )
    if not match:
        return None
    name = match.group(1).strip()
    return name if not Text(name).has("(tim|nhi|mắt|răng|da|nữ|nam|nội|ngoại|sản|tai)") else None


_RELATIONS = (
    (
        Relation.child,
        "(con (tôi|em|mình|anh|chị|trai|gái|nhỏ)|cho (con|bé|cháu)|bé (nhà)?|em bé|cháu (nhà|bé))",
    ),
    (Relation.mother, "(mẹ|má|bà cụ|bà già)"),
    (Relation.father, "(bố|ba (tôi|em|mình|tui)|cha|ông cụ|tía)"),
    (Relation.spouse, "(vợ|chồng|bà xã|ông xã)"),
)


def find_relation(raw: str) -> Relation | None:
    text = Text(raw)
    return next((relation for relation, pattern in _RELATIONS if text.has(pattern)), None)


YES = "^(có|vâng|dạ có|ừ|ừm|đúng|phải|uh|ok|yes|dạ vâng|dạ đúng|dạ phải|chuẩn|đồng ý|được)"
NO = (
    "^(dạ|ạ|à|vâng)? (,)? (không|chưa|ko|hông|no|hết rồi) "
    "(có|bị|ạ|à|đâu|hề|thấy|phải|,|.|$|chỉ|cái|dấu hiệu|em|anh|bạn|nha|nhé|gì|còn|sao)"
)


def yes_or_no(raw: str) -> bool | None:
    text = Text(raw)
    if text.has("^(dạ|ạ)? (không|chưa) (biết|chắc|rõ|hiểu)"):
        return None
    if text.has(NO):
        return False
    return True if text.has(YES) else None
