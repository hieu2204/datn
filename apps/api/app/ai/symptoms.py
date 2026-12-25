# ruff: noqa: E501 (mẫu câu và lời thoại tiếng Việt, ngắt dòng làm khó đọc)
"""Gợi ý chuyên khoa từ mô tả triệu chứng, chỉ mang tính hành chính, không phải chẩn đoán.

Bảng này đi cùng an-tam-data/knowledge/04-huong-dan-chon-chuyen-khoa.md; đổi bên này phải đổi
bên kia. Chưa được người có chuyên môn y duyệt.
"""

import re
from dataclasses import dataclass

from app.ai.vn import Text

# (trọng số, các mẫu). 3: gần như chỉ rõ khoa; 2: thường gặp ở khoa; 1: gợi ý yếu.
LEXICON: dict[str, list[tuple[int, tuple[str, ...]]]] = {
    "tim-mach": [
        (3, ("(cao|tăng|hạ|tụt|đo) huyết áp", "huyết áp (cao|tăng|thấp|không ổn)?", "hồi hộp",
             "tim ~2 (đập|nhảy)", "nhịp tim", "trống ngực", "bệnh tim", "(suy|hở van) tim", "van tim",
             "mạch vành", "(đau|tức|nặng|thắt|nhói) ~2 ngực", "ngực ~2 (đau|tức|nặng)", "loạn nhịp",
             "đau tim", "stent", "suy giãn tĩnh mạch", "giãn tĩnh mạch")),
        (2, ("(khó thở|mệt|hụt hơi) ~3 (gắng sức|leo|cầu thang|đi bộ|vận động)", "phù ~2 chân",
             "chân ~2 phù", "sưng ~1 chân")),
        (1, ("choáng", "ngất")),
    ],
    "tieu-hoa": [
        (3, ("(dạ dày|bao tử|đại tràng|!trĩ|bị trĩ|bệnh trĩ|(bệnh|xơ|viêm|đau|khám|men|chức năng) gan|gan (nhiễm mỡ|to|yếu|nóng)|(túi|đường|ống|viêm|đau|gan) !mật|!tụy|ruột)", "trào ngược", "ợ (chua|hơi|nóng)",
             "(tiêu chảy|táo bón|đi ngoài|đi cầu|đại tiện|!phân)", "vàng (da|mắt)", "thượng vị",
             "(đầy|chướng) (bụng|hơi)", "khó tiêu", "rối loạn tiêu hóa", "hậu môn", "men gan",
             "viêm gan", "sỏi mật", "nóng rát ~2 (cổ|ngực|bụng)", "nội soi (dạ dày|đại tràng)")),
        (2, ("(đau|quặn|sôi) ~2 bụng", "bụng ~2 (đau|quặn)", "(buồn)? nôn", "chán ăn", "ăn ~2 đau",
             "sau (khi)? ăn")),
    ],
    "ho-hap": [
        (3, ("ho ~3 (kéo dài|đờm|khan|dai dẳng|lâu|tuần|tháng|mãi|đêm|về đêm|máu)", "khò khè", "hen (suyễn|phế quản)", "(bệnh|cơn|bị) !hen",
             "suyễn", "phổi", "(viêm)? phế quản", "copd", "khạc ~1 đờm", "có đờm", "lao phổi",
             "thở (khò khè|rít)")),
        (2, ("khó thở", "(bị|hay|cơn|sốt|và|,) !ho", "ho (,|.|và|nhiều|quá|suốt|$)", "hụt hơi", "tức ngực khi (thở|ho)",
             "đau ngực khi (thở|ho)", "thuốc lá")),
    ],
    "than-kinh": [
        (3, ("(đau|nhức) (nửa)? đầu", "đầu ~1 (đau|nhức)", "mất ngủ", "khó ngủ", "ngủ không", "chóng mặt",
             "hoa mắt", "tiền đình", "động kinh", "co giật", "run (tay|chân)", "tay ~2 run", "parkinson",
             "(hay|bị|đãng trí|nhanh) ~1 quên", "lú lẫn", "đãng trí", "quên trước quên sau", "trí nhớ", "(sau|di chứng) ~2 (đột quỵ|tai biến)", "rối loạn giấc ngủ",
             "sa sút trí tuệ", "liệt mặt")),
        (2, ("(tê|dị cảm) ~2 (tay|chân|bì|ngón)", "(tay|chân) ~2 tê", "yếu ~1 (tay|chân)", "căng thẳng", "stress",
             "lo âu", "choáng váng", "ngất")),
    ],
    "noi-tiet": [
        (3, ("(tiểu|đái tháo) đường", "đường huyết", "tuyến giáp", "bướu (cổ|giáp)?", "cường giáp", "suy giáp",
             "mỡ máu", "cholesterol", "nội tiết", "khát (nước)? (nhiều|liên tục|suốt|hoài|miết|quá)", "hay khát", "uống nước nhiều",
             "hba1c", "béo phì", "đường ~3 cao")),
        (2, ("(tăng|sụt|giảm) cân ~2 nhanh", "(sụt|giảm) (ký|kg|kí)", "tiểu nhiều", "đi tiểu nhiều", "khối u ~2 cổ", "ra mồ hôi nhiều",
             "tê ~3 tiểu đường")),
    ],
    "than-tiet-nieu": [
        (4, ("(tiểu|đái) (buốt|rắt|máu|đêm|khó|dắt|són|ra máu|không hết|lắt nhắt)", "(tiểu|đái) ~2 (buốt|rắt|dắt)",
             "sỏi (thận|tiết niệu|niệu quản|bàng quang)", "!thận", "bệnh thận", "suy thận", "tiết niệu", "tiền liệt tuyến", "bàng quang",
             "nước tiểu", "tinh hoàn", "nam khoa", "bí tiểu", "đường tiểu", "tuyến tiền liệt")),
        (3, ("đau (vùng)? !hông", "đau mạn sườn", "đi tiểu", "buốt khi (đi)? tiểu", "phù ~1 mặt")),
    ],
    "co-xuong-khop": [
        (3, ("(đau|nhức|mỏi|sưng|cứng|viêm|thoái hóa|trật|tràn dịch) ~3 (khớp|gối|đầu gối|khuỷu|cổ tay|cổ chân|háng|xương)",
             "(khớp|gối|đầu gối) ~3 (đau|sưng|nhức|kêu|cứng)", "đau (thắt)? lưng", "lưng ~2 đau", "loãng xương", "gút", "gout",
             "thoát vị ~1 đĩa đệm", "gai cột sống", "cột sống", "bong gân", "sưng ~2 ngón (chân|tay)", "gãy ~1 (xương|tay|chân)",
             "xương khớp", "thoái hóa", "đau ~2 (vai|gót chân|bả vai)", "vai ~2 đau", "không giơ (được)? tay",
             "đau ngón chân cái", "ngón (chân|tay) ~3 sưng")),
        (2, ("(đau|mỏi) ~2 (vai gáy|cổ vai gáy|cổ gáy|gáy)", "nhức mỏi ~2 (tay|chân|người)", "đau cơ", "chuột rút",
             "đau (chân|tay|cổ)", "!ngã", "bị ngã", "tê ~2 (tay|chân)")),
    ],
    "tai-mui-hong": [
        (3, ("(đau|viêm|rát|ngứa|sưng|vướng) ~1 họng", "họng ~2 (đau|rát|sưng|vướng)", "viêm xoang", "xoang",
             "(nghẹt|ngạt|chảy|sổ|tắc) (nước)? mũi", "mũi ~2 (nghẹt|chảy|ngứa)", "hắt hơi", "viêm mũi", "(ù|đau|chảy mủ|nghe kém) ~1 tai",
             "tai ~2 (ù|đau|chảy|nghe|điếc|ngứa)", "nghe (kém|không rõ)", "khàn (tiếng|giọng)", "mất tiếng", "amidan",
             "chảy máu (cam|mũi)", "ngủ ngáy", "!ngáy", "tai mũi họng", "nuốt (đau|vướng|khó)", "polyp mũi", "ráy tai", "!khàn")),
        (2, ("sổ mũi", "sưng hạch ~1 cổ")),
    ],
    "mat": [
        (4, ("(mờ|đỏ|khô|cộm|đau|ngứa|nhức|mỏi|sưng|chảy nước|đo) ~1 (hai|bên)? !mắt", "mắt (tôi|em|mình|tui|bé|cháu|trái|phải) ~1 (đỏ|ngứa|mờ|đau|cộm|khô|sưng|nhức)", "!mắt ~3 (mờ|đỏ|khô|cộm|đau|ngứa|nhức|mỏi|sưng|nhìn|"
             "chảy|bị|cay|!lẹo)", "(cận|viễn|loạn|lão) thị", "(cận|viễn) ~2 độ", "độ cận", "nhìn (mờ|đôi|không rõ|nhòe)", "thị lực", "đục thủy tinh thể",
             "(đo|cắt|thay|làm) kính", "!lẹo", "mờ mắt", "đỏ mắt", "khô mắt", "đau mắt", "cận thị", "nhức mắt", "ngứa mắt", "khám mắt",
             "mỏi mắt", "nhìn xa", "đeo kính", "giác mạc", "võng mạc", "glôcôm")),
    ],
    "rang-ham-mat": [
        (4, ("răng", "(sưng|chảy máu|viêm|đau) ~1 (lợi|nướu|nứu)", "(lợi|nướu) ~2 (sưng|đau|chảy)", "nha (khoa|chu)", "cạo vôi",
             "niềng", "hôi miệng", "nhiệt miệng", "loét miệng", "quai hàm", "khớp thái dương", "tủy răng")),
    ],
    "da-lieu": [
        (3, ("(nổi|bị) ~1 (mẩn|mề đay|mày đay|ban|mụn|hột|nốt)", "mụn", "(ngứa|dị ứng) ~1 (da|toàn thân|khắp|người|ngoài)", "da ~1 (ngứa|nổi|khô|"
             "nấm|sần|bong|sạm|vảy|dị ứng)", "!da ~3 đỏ", "rụng tóc", "tóc ~2 rụng", "!nấm", "nấm (da|móng|đầu|kẽ)", "phát ban", "viêm da", "!chàm", "vảy nến", "zona",
             "!nám", "bị nám", "tàn nhang", "nốt ruồi", "da liễu", "móng (tay|chân) ~3", "!gàu", "lang ben", "hắc lào", "thủy đậu", "mẩn (đỏ|ngứa)", "mụn cóc",
             "nổi mẩn")),
        (2, ("ngứa", "dị ứng", "nổi ~2 đỏ")),
    ],
    "san-phu-khoa": [
        (5, ("(khám|siêu âm|có|mang|dọa sảy|sảy|que thử) thai", "thai (kỳ|sản|phụ)", "!bầu", "mang bầu", "có bầu", "(trễ|chậm|rối loạn|đau bụng|không đều) kinh",
             "kinh (nguyệt|không đều|trễ|ra nhiều)", "kinh nguyệt", "khí hư", "huyết trắng", "phụ khoa", "tránh thai", "(vùng kín|âm đạo|tử cung|buồng trứng)",
             "đặt vòng", "mãn kinh", "tiền mãn kinh", "sinh con", "hiếm muộn", "vô sinh", "rong kinh", "u nang buồng trứng", "đa nang", "trễ kinh",
             "chậm kinh", "đau bụng kinh", "(tháng|tuần) thai", "bầu bí", "sinh mổ", "đến tháng", "khám thai")),
    ],
    "yhct-phcn": [
        (5, ("(châm|cứu) cứu", "châm cứu", "bấm huyệt", "xoa bóp", "vật lý trị liệu", "phục hồi (chức năng|sau|vận động)?", "y học cổ truyền", "đông y",
             "thuốc nam", "thuốc bắc", "tập ~3 sau ~2 (đột quỵ|tai biến|mổ|phẫu thuật|chấn thương|tai nạn|gãy)", "đau (dây)? thần kinh tọa", "cổ truyền")),
        (2, ("(đau|mỏi) ~2 (vai gáy|cổ vai gáy)", "sau ~2 (đột quỵ|tai biến|chấn thương|tai nạn|mổ)", "đau lưng mãn tính")),
    ],
    "noi-tong-quat": [
        (4, ("(khám|kiểm tra) (sức khỏe)? (tổng quát|định kỳ|toàn thân)", "tổng quát", "sức khỏe (định kỳ|tổng thể)", "chưa biết ~3 khoa",
             "không biết ~4 khoa", "khám sức khỏe", "giấy khám sức khỏe")),
        (3, ("tầm soát", "ung thư")),
        (2, ("(mệt mỏi|mệt|uể oải|kiệt sức|suy nhược)", "(sụt|giảm|gầy) ~1 (cân|ký|kg|kí)", "sốt", "cảm cúm", "!cúm", "!ốm", "nhiều bệnh", "người già",
             "xét nghiệm", "đau nhức (toàn thân|khắp người|mình mẩy)", "ớn lạnh", "người ~2 mệt")),
    ],
    "nhi": [],
}  # fmt: skip

ALIASES: dict[str, tuple[str, ...]] = {
    "noi-tong-quat": ("nội tổng quát", "nội tổng hợp", "nội khoa", "khoa nội", "đa khoa"),
    "tim-mach": ("tim mạch", "khoa tim", "bác sĩ tim", "khám tim"),
    "tieu-hoa": ("tiêu hóa", "khoa tiêu hóa"),
    "ho-hap": ("hô hấp",),
    "than-kinh": ("(khoa|bác sĩ|khám|nội) thần kinh", "thần kinh (,|.|$)"),
    "noi-tiet": ("nội tiết",),
    "than-tiet-nieu": ("tiết niệu", "khoa thận", "thận tiết niệu", "khoa tiết niệu"),
    "co-xuong-khop": ("cơ xương khớp", "xương khớp", "khoa khớp", "khoa xương"),
    "tai-mui-hong": ("tai mũi họng",),
    "mat": ("(khoa|bác sĩ|khám|chuyên khoa) (về)? mắt",),
    "rang-ham-mat": ("răng hàm mặt", "nha khoa", "(khoa|bác sĩ|khám|chữa) răng", "nha sĩ"),
    "da-lieu": ("da liễu", "(khoa|bác sĩ|khám) da"),
    "nhi": ("(khoa|bác sĩ|khám) nhi", "nhi khoa", "nhi (,|.|$)", "nhi đồng"),
    "san-phu-khoa": ("sản phụ khoa", "khoa sản", "phụ khoa", "phụ sản", "bác sĩ sản", "khám sản"),
    "yhct-phcn": ("y học cổ truyền", "phục hồi chức năng", "đông y", "yhct", "phcn"),
}

_CHILD = (
    "(bé|em bé|cháu|trẻ|trẻ em|trẻ con|trẻ nhỏ|nhóc|con (tôi|em|mình|anh|chị|trai|gái|nhỏ|nhà)|con ~2 "
    "(sốt|ho|bị|biếng|nôn|quấy|khóc)|sơ sinh|cho con)"
)
_CHILD_ONLY = (
    "(biếng ăn|tiêm chủng|tiêm vắc xin|chậm (nói|lớn|tăng cân)|còi xương|suy dinh dưỡng|quấy khóc|bỏ bú|"
    "mọc răng ~2 sốt|tay chân miệng|dinh dưỡng ~3 (trẻ|bé))"
)
# Khoa riêng của trẻ vẫn khám được những việc này nên không nhường hẳn cho Nhi.
_SHARED_WITH_CHILD = {"mat", "rang-ham-mat", "tai-mui-hong", "da-lieu"}


@dataclass(frozen=True)
class Suggestion:
    department_id: str
    score: float
    matched: tuple[str, ...]


def named_department(text: Text) -> str | None:
    """Khoa người dùng gọi thẳng tên ("khoa nhi", "bác sĩ tim mạch")."""
    best: tuple[int, str] | None = None
    for department_id, patterns in ALIASES.items():
        for pattern in patterns:
            if match := text.find(pattern):
                size = len(match.group())
                if best is None or size > best[0]:
                    best = (size, department_id)
    return best[1] if best else None


def is_about_child(text: Text) -> bool:
    """Nói về trẻ dưới 16 tuổi. "Con tôi 30 tuổi" thì không."""
    if text.has(_CHILD_ONLY, "(bệnh)? nhi (khoa)?", "!nhi"):
        return True
    if not text.has(_CHILD):
        return False
    match = re.search(r"(?<!\S)(\d+) tuo", text.canon)
    return match is None or float(match.group(1)) < 16


def _is_denied(text: Text, start: int) -> bool:
    before = text.canon[:start].rsplit(". ", 1)[-1].rsplit(", ", 1)[-1]
    return bool(
        re.search(r"(?:kho\^ng|khong|chu\+a|chua|he\^1t|het) (?:bi5 |bi |co1 |co )?$", before)
    )


def suggest(
    raw: str, database_symptoms: dict[str, list[str]] | None = None, limit: int = 3
) -> list[Suggestion]:
    """Xếp hạng khoa theo mô tả; rỗng nếu không thấy triệu chứng nào."""
    text = Text(raw)
    scores: dict[str, float] = {}
    matched: dict[str, dict[str, None]] = {}

    def add(department_id: str, weight: float, start: int, end: int) -> None:
        scores[department_id] = scores.get(department_id, 0) + weight
        matched.setdefault(department_id, {})[_original(text, start, end)] = None

    for department_id, groups in LEXICON.items():
        for weight, patterns in groups:
            seen: list[tuple[int, int]] = []
            for pattern in patterns:
                for match in text.finditer(pattern):
                    span = match.span()
                    overlaps = any(span[0] < end and start < span[1] for start, end in seen)
                    if overlaps or _is_denied(text, span[0]):
                        continue
                    seen.append(span)
                    add(department_id, weight, *span)
    for department_id, phrases in (database_symptoms or {}).items():
        if department_id == "nhi":
            continue
        for phrase in phrases:
            match = text.find(re.sub(r"[^\w\s]", " ", phrase))
            if match and not _is_denied(text, match.start()):
                add(department_id, 1, *match.span())
    if named := named_department(text):
        scores[named] = scores.get(named, 0) + 6
        matched.setdefault(named, {})

    if is_about_child(text) and (scores or text.has(_CHILD_ONLY)):
        others = {key: value for key, value in scores.items() if key != "nhi"}
        best = max(others, key=others.__getitem__, default=None)
        bonus = 0.5 if best in _SHARED_WITH_CHILD and others[best] >= 3 else -0.5
        scores["nhi"] = scores.get("nhi", 0) + max(4.0, max(others.values(), default=0) - bonus)
        matched["nhi"] = matched.get("nhi", {}) | (matched.get(best, {}) if best else {})
        if child := text.find(_CHILD_ONLY):
            matched["nhi"][_original(text, *child.span())] = None
        scores.pop("san-phu-khoa", None)

    ranked = sorted(scores.items(), key=lambda item: -item[1])
    if not ranked:
        return []
    top = ranked[0][1]
    return [
        Suggestion(
            department_id, round(min(0.99, score / (score + 1.5)), 2), tuple(matched[department_id])
        )
        for department_id, score in ranked[:limit]
        if score >= max(1.0, top * 0.4)
    ]


def _original(text: Text, start: int, end: int) -> str:
    """Lấy lại đúng chữ người dùng gõ ứng với đoạn khớp trong bản chuẩn hóa."""
    first = text.canon[:start].count(" ")
    count = text.canon[start:end].count(" ")
    tokens = re.findall(r"\d+(?:[.,]\d+)?|[^\W\d_]+|[,;:.!?\n/]", text.raw)
    # Viết tắt được nở ra nhiều từ ("bs" → "bác sĩ") làm lệch vị trí: khi đó bỏ qua trích dẫn.
    if len(tokens) != text.canon.count(" "):
        return " ".join(re.sub(r"[\d^(+|]", "", word) for word in text.canon[start:end].split())
    return " ".join(tokens[first : first + count]).strip(" ,.").lower()
