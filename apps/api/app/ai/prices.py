"""Tìm dịch vụ trong bảng giá theo cách người dùng hay gọi."""

from collections.abc import Sequence

from app.ai.vn import Text, words, words_of
from app.schemas.catalog import ServiceOut

# Cách gọi thường gặp → chữ có trong tên dịch vụ.
_ALIASES = (
    ("(xét nghiệm|thử) máu (tổng quát|cơ bản)|công thức máu|tổng phân tích máu", "tế bào máu"),
    ("(xét nghiệm|đo|thử) ~2 (tiểu đường|đái tháo đường|đường huyết|đường)", "đường huyết"),
    ("(chụp|x quang|xquang) ~2 (phổi|ngực)", "x quang ngực"),
    ("(chụp)? (x quang|xquang)", "x quang"),
    ("(đo)? điện (tâm đồ|tim)|ecg", "điện tim"),
    ("siêu âm ~2 bụng", "siêu âm ổ bụng"),
    ("lấy cao (răng)?|cạo (vôi|cao)|tẩy cao răng", "cạo vôi"),
    ("(hàn|trám) răng", "trám răng"),
    ("nhổ răng", "nhổ răng"),
    ("(đo|khám|cắt) (mắt|kính|độ|khúc xạ)|đo thị lực", "đo thị lực"),
    ("(khám|kiểm tra) (sức khỏe)? (tổng quát|định kỳ)|gói khám", "khám sức khỏe tổng quát"),
    ("cholesterol", "mỡ máu"),
    ("(nội)? soi (dạ dày|bao tử)", "nội soi dạ dày"),
    ("(tập)? vật lý trị liệu|phục hồi chức năng", "vật lý trị liệu"),
    ("(xét nghiệm|thử) nước tiểu", "nước tiểu"),
    ("(đo)? chức năng (hô hấp|phổi)", "chức năng hô hấp"),
)
_NOISE = frozenset(
    words(
        "giá tiền bao nhiêu chi phí phí hết mất khoảng tầm cho tôi mình em anh chị hỏi xin biết là "
        "bảng vậy thế ạ à nhé có không được ở đây bệnh viện an tâm dịch vụ làm một lần cái muốn "
        "thì sao và với của bên mấy đồng nghìn triệu trả đóng tốn cần phải xem ơi bạn bác sĩ khám "
        "bhyt bảo hiểm y tế loại các những như nào thế gì đi luôn nha dạ vâng nếu "
        "nhịn ăn uống trước nhiêu"
    )
)


def is_general_visit(query: str) -> bool:
    """Chỉ hỏi "giá khám", không nêu dịch vụ nào."""
    return not _wanted(query)


def _wanted(query: str) -> list[str]:
    text = Text(query)
    added: list[str] = []
    for pattern, name in _ALIASES:
        if match := text.find(f"({pattern})"):
            added += words(name)
            text = text.cut(match)
    own = [
        word for word in words_of(text.canon.split()) if word not in _NOISE and not word.isdigit()
    ]
    return list(dict.fromkeys(added + own))


def match(services: Sequence[ServiceOut], query: str) -> tuple[list[ServiceOut], bool]:
    """(dịch vụ, có khớp hết lời hỏi hay không). Không khớp hết thì trả các mục gần nhất."""
    wanted = _wanted(query)
    if not wanted:
        return [item for item in services if item.code.startswith("KB-")], True
    scored = []
    for item in services:
        own = set(words(item.name)) | set(words(item.code.split("-")[0]))
        if item.code.startswith("XN-"):
            own |= set(words("xét nghiệm"))
        scored.append((sum(word in own for word in wanted), item))
    best = max((score for score, _ in scored), default=0)
    exact = best == len(wanted)
    if best == 0 or (not exact and best < 2):
        return [], False
    return [item for score, item in scored if score == best], exact
