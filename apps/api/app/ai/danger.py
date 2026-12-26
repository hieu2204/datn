# ruff: noqa: E501 (mẫu câu tiếng Việt, ngắt dòng làm khó đọc)
"""Chấm điểm dấu hiệu đáng ngại, lớp thứ hai sau các luật ghép tay trong redflags.py.

Luật ghép tay chỉ bắt được cách kể đã nghĩ tới. Lớp này gom dấu hiệu theo hệ cơ quan và cộng điểm:

* mỗi hệ (thở, ý thức, tuần hoàn, ...) lấy dấu hiệu nặng nhất: 4 nguy kịch, 2 nặng, 1 nhẹ;
* diễn biến (đột ngột, dữ dội, tăng dần) và người dễ tổn thương (sơ sinh, thai, bệnh nền) cộng thêm;
* chuyện lặp lại lâu nay hoặc đã qua thì trừ hoặc bỏ.

Từ 4 điểm và có dấu hiệu nặng là đỏ. Chỉ có một dấu hiệu nặng, hoặc nhiều dấu hiệu nhẹ, thì hỏi một câu an toàn (vàng).
Danh sách và trọng số do nhóm đồ án soạn, CHƯA được người có chuyên môn y duyệt.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from app.ai.vn import Text

CRITICAL, STRONG, MILD = 4, 2, 1

# --- Chuẩn hóa cách gõ ---------------------------------------------------------
# Chỉ dùng cho luật cấp cứu: "2t" là 2 tuổi, "hong" là không... quá đà với tìm kiếm chung.
_NEG = "không"
_REWRITES: tuple[tuple[str, str], ...] = (
    (r"([^\W\d_])\1{2,}", r"\1"),  # "quáááá", "đauuuu"
    (r"(\d)\s*(?:tuoi|t)\b(?!\d)", r"\1 tuổi "),
    (r"(\d)\s*(?:w|tuan)\b", r"\1 tuần "),
    (r"(\d)\s*(?:p|ph|phut)\b", r"\1 phút "),
    (r"\b(?:hỏng|hổng|hong|hông|hog|khum|hum|kog|hẻm|hok|hem)(?=\s+(?:đượ?c|dc|đc|duoc|nổi|noi|ra|thấy|thay|có|co|chịu|chiu|thở|tho|biết|biet|còn|con|đi|di|phải|phai|trả|tra|nói|nhúc|nhuc|cử|cu|bú|bu|ăn|an|tỉnh|tinh)\b)", _NEG),
    (r"\bko\b|\bkhôg\b|\bkhog\b|\bkhong\b|\bhk\b|\bkhôngg\b", _NEG),
    (r"\b(?:chẳng|chả|hổng|đâu có|dau co)\b", _NEG),
    (r"\bdứt (?=tay|chân|ngón|lìa|gân)", "đứt "),
    (r"\b(?:wa|qá|qua trời|qua troi)\b", "quá"),
    (r"\b(?:ngta|ng ta)\b", "người ta"),
    (r"\b(?:tè|đái)\b(?! tháo)", "tiểu"),
    (r"\b(?:ỉa|ị|đi cầu|đi ị|di cau|di ia|di i|đại tiện)\b", "đi ngoài"),
    (r"\b(?:ọc|ụa)\b", "nôn"),
    (r"\b(?:trúng gió)\b", "choáng"),
    (r"\b(?:sp02|spo2|sp o2)\b", "oxy"),
    (r"\b(?:không|khong) (?:\w+ )?ngừng|\bkhông ngung", "không ngừng"),
    (r"\b(?:folic|hyaluronic|salicylic|amin|uric)\b", "vitamin"), (r"\baxit vitamin\b", "vitamin"),
    (r"\b(?:hai|ba|bốn|năm|sáu|bảy|mấy|vài) chục\b", "20"),
    (r"\b(?:hai|bon|may|vai) chuc\b", "20"),
    # "hộp" trong "hồi hộp" không phải hộp thuốc.
    (r"\b(?:hồi hộp|hoi hop)\b", "trống ngực"),
    (r"\b(?:sinh|đẻ|de) non\b", "sinh thiếu tháng"),
    (r"\b(?:sxh)\b", "sốt xuất huyết"),
    (r"\b(?:tcm)\b", "tay chân miệng"),
    (r"\b(?:ha)(?=\s*(?:\d|tụt|tut|cao))", "huyết áp"),
    (r"\b(?:đh)(?=\s*\d)", "đường huyết"),
)  # fmt: skip
_COMPILED = [(re.compile(pattern), value) for pattern, value in _REWRITES]


@lru_cache(maxsize=256)
def normalize(raw: str) -> str:
    text = raw.lower()
    for pattern, value in _COMPILED:
        text = pattern.sub(value, text)
    return text


# --- Từ vựng dùng chung --------------------------------------------------------
NO = "(không|chưa|hết|mất|khó)"
SKIN_COLD = "(lạnh (ngắt|toát|tanh|cóng|dần|như|ngơ|hết|run|quá|buốt|băng)?|!lạnh)"
TOXIC = (
    "(thuốc ~1 (trừ sâu|sâu|chuột|diệt|cỏ|!tẩy|nhuộm|muỗi|gián|kiến|rầy)|xăng|dầu ~1 (hỏa|hôi|lửa|thắp|đèn|thơm|gió|nhớt|máy)|axit|"
    "javel|javen|(nước|chai|bột|chất|dung dịch) ~1 (!tẩy|tẩy|rửa|lau|thông|giặt)|thông (bồn|cống)|chùi|"
    "hóa chất|côn trùng|thủy ngân|nhiệt kế|!đèn|!cồn|con (y te|sat trung)|pin|nam châm|thủy tinh|!đinh|kim|long não|băng phiến|keo (dán|502)|thuốc độc|chất độc|!bả|thuốc ~1 mối)"
)
SWALLOW = "(uống|nuốt|ăn|liếm|nhai|ngậm|nhậu|húp|tu|nốc|cắn)"
# Bao bì, tức là uống cả gói chứ không phải uống theo liều.
PACK = "(vỉ|lọ|hộp|!chai|nắm|vốc|bịch|hũ|chục)"
WATER = (
    "(ao|hồ|sông|suối|giếng|mương|kênh|biển|bể|hồ bơi|bể bơi|lu|chum|xô|thùng nước|đìa|rạch|cống)"
)
BODY = "(ngực|mặt|cổ|bụng|người|vùng kín|tay|chân|đùi|lưng|đầu|mắt|háng|mông|mình)"
HOT = "(nước (sôi|nóng)|canh|cháo|xăng|lửa|dầu (nóng|sôi|ăn|hỏa|hôi|chiên)|gas|ga|hơi nước|mỡ (nóng|sôi)|vôi|axit|sôi|phích|!bô|cồn|nồi|ấm nước|áp suất)"
FACE = "(miệng|mặt|mép|mồm|môi|mắt)"
BLOOD = "(máu|huyết|tiết)"
VOMIT = "(nôn|ói|mửa|ộc|trớ|hộc)"
UNRESPONSIVE = "(dậy|tỉnh|phản ứng|trả lời|nghe|thưa|nhúc nhích|cử động|mở mắt|khóc|đáp|biết|ừ|nói)"

# "te" không dấu có thể là tê, tệ; "roi" là rồi: phải có chữ đi kèm mới hiểu là ngã.
FALL = "(!té|té (xe|từ|cầu thang|giếng|giường|xuống|đập|trong|trên|dưới|ao|hồ|sông|lầu|trúng|dập|ngửa|ngã|sấp|xỉu|lộn|cây|gãy|gẫy|vào|nằm|xong)|ngã|trượt chân|!rơi|rơi (từ|xuống)|rớt)"

# Hệ cơ quan → mức → các mẫu.
SIGNS: dict[str, dict[int, tuple[str, ...]]] = {
    "tho": {
        CRITICAL: (
            f"{NO} thở (được|nổi|ra|vô|vào|kịp)", "thở ~1 không (được|nổi|ra|vô|vào|kịp|đủ|tới|ra hơi)", "không (còn|thấy|chịu)? thở (nữa|,|.|$)", "không nói ~1 không ho", "(bụng|ngực) ~1 (thót|thụt|lõm|hóp|lún)", "(quên|ngừng|ngưng|tắt|nghẹt|ngạt|nín) thở",
            "thở ~2 (!rít|rít|ngáp cá|thoi thóp|phì phì|phập phồng|phì phò)", "(rút|co|hóp|thụt) ~1 (lõm|kéo)", "(ngực|sườn|cổ) ~3 (rút lõm|lõm|co kéo|hóp)", "rút ~2 ngực", "lõm ~1 ngực", "cánh mũi ~2 phập phồng",
            "(bụng|ngực) phập phồng", "thở ~3 cá ~1 (mắc cạn|cạn)", "nói (đứt quãng|câu được câu mất|không ~2 hơi|từng (chữ|tiếng|từ))", "không nói (nổi|được|trọn|hết) ~2 (câu|chữ|lời|hơi)", "oxy ~4 <[4-8]\\d|9[01]>",
            "thở ~3 <[6-9]\\d|1\\d\\d> (lần|nhịp|cái)", "thở ~2 (tím|xanh)", "(không|chẳng) ~1 (còn|thấy) ~1 thở", "(ngồi|chồm|kê|dựa|ngửa) ~7 (mới|để|cho) ~1 (dễ)? thở", "(hóc|sặc|mắc|nghẹn|vướng|kẹt) ~6 (!tím|không (thở|khóc|nói|ho))",
            "(cục|viên|hạt|miếng|đồ chơi|xương|thạch|kẹo) ~3 (kẹt|mắc|nghẹn|chẹn|chặn) ~3 (cổ|họng)", "xịt ~7 không ~1 (đỡ|hết|thở|ăn thua|bớt|xi nhê|tác dụng)", "thở ~1 (hắt|ngáp)", "(ngáp ngáp|ngáp cá)", "(hóc|sặc|mắc|nghẹn|nghẽn|vướng|kẹt) ~5 không (ra|xuống|lấy ra)", "thở ~4 (ngưng|ngừng|ngắt quãng)",
        ),
        STRONG: (
            "khó thở", "thở ~1 khó", "thở ~2 (dốc|gấp|nhanh|mệt|hổn hển|hồng hộc|nông|yếu|khò khè|khè|rên|ngắt quãng|nặng|hụt|lạ|hộc|sâu|đau|gắt|cực|chậm|không tới|không đều|ọt ẹt|manh|khe khè|khè khè|khè khè|re re|rên rỉ|rồ rồ|rột rẹt)",
            "(hụt|đứt|cụt) hơi", "(ngộp|!ngạt|ngột ngạt|tức thở)", "nuốt ~3 (nắp|đồng xu|cúc|viên bi|xương|đồ chơi|tăm)", "(hóc|sặc|mắc|nghẹn) ~3 (nắp|đồng xu|cúc|bi|xương|hạt|kẹo|sữa|cháo|thạch|đồ|nước|dị vật)", "nằm ~3 (ngộp|không được|nghẹt)", "lên cơn (hen|suyễn)", "(hen|suyễn) ~1 lên (cơn|con)", "ngồi gò ~3 thở", "(hen|suyễn) ~4 (không đỡ|nặng|cấp|tím)", "lồng ngực ~2 lõm",
            "(họng|!cổ|trong cổ|ở cổ) ~4 (nghẹn|nghẹt|bóp|thít|nghẽn|sưng|phù|thắt|chẹn)", "(nghẹn|nghẹt) ~2 cổ", "thở như", "thở không", "không nằm được", "(giọng|tiếng) ~1 (nghẹt|nghẽn|nghẹn|khàn đặc)", "khàn đặc", "thở (ngáp|không (tới|đều|sâu))", "phập phồng", "ngồi ~3 (suốt đêm|cả đêm) ~3 thở", "chảy (nước)? (dãi|miếng) ~3 (nhiều|quá|liên tục|ròng)", "không nuốt (được|nổi|nước)", "khó nuốt", "nuốt không",
        ),
        MILD: ("khò khè", "ho (nhiều|liên tục|rũ|sặc|hoài)", "(khan|khàn) ~1 (tiếng|giọng|đặc)", "(giọng|tiếng) ~1 (khan|khàn)", "nuốt (khó|đau|vướng)", "chảy (nước)? (dãi|miếng|!dãi)"),
    },
    "khoi": {
        CRITICAL: ("ho ~3 (đen|muội|bồ hóng)", "(muội|lông mũi) ~1 cháy"),
        STRONG: ("(hít|ngạt|sặc|ngộp|trong|dính) ~3 (khói|!khí|khi (doc|gas|than|clo)|gas|clo|than|hơi độc)", "(đốt|sưởi|ủ|nướng) ~2 than ~4 (phòng|nhà|kín)", "(sưởi|đốt lò|đốt) ~1 (than|củi)", "cả (nhà|phòng|lớp|xóm) ~5 (vật vờ|vật vã|xỉu|nôn|ói|buồn nôn|đau đầu|nhức đầu|choáng|tiêu chảy|lả|mệt)", "than ~3 trong (phòng|nhà)", "than sưởi", "máy phát (điện)?", "(nổ máy|xe hơi|ô tô|xe) ~3 kín", "báo (!co|khí)", "(!cháy|!nổ) ~3 (nhà|bình|gas|ga|kho|bếp|xe)", "(chay|no) (nha|binh|gas|kho|bep|xe) ", "(nhà|bình|gas|ga|kho|xe|bếp) ~2 (!cháy|!nổ)", "(nha|kho) bi chay", "(gas|ga|binh) no "),
    },
    "nguc": {
        CRITICAL: ("ôm ~2 ngực ~4 (ngã|đổ|gục|xuống|quỵ|khuỵu)", "(tim|mạch) ~2 (ngừng|ngưng)", "(ngừng|ngưng) tim", "không ~2 (thấy|bắt|có|sờ) ~2 mạch", "ngực ~5 (đè|ép|bóp|thít|siết|ngồi|chẹn|đá|tảng) ~2 (lên|chặt|nghẹt|lại|đè|nặng)", "(xé|xe) ~2 ngực ~2 lan"),
        STRONG: (
            "(đau|tức|nặng|thắt|nhói|bóp|đè|ép|siết|nghẹn|khó chịu|rát|buốt|quặn|thốn) ~2 ngực", "ngực ~5 (đau|thắt|bóp|đè|tức|nhói|nặng|nghẹt|nghẹn|ép|thít|khó chịu|siết|trĩu|chẹn)", "(ôm|ghì|bưng|đấm|vịn|giữ|thuốt|chẹn|khó ở) ~2 ngực", "(ôm|vịn) ~2 ngực", "(chạy|lan|dọc) ~2 cánh tay", "(đau|thắt|nhói) ~1 tim ",
            "tim ~3 <1[3-9]\\d|2\\d\\d>", "tim ~4 (loạn|bỏ nhịp|rối loạn|nhảy lung tung|chậm quá)", "(đánh)? trống ngực ~4 (dữ dội|tiếng|liên hồi)", "mạch ~1 (nhanh|yếu|loạn|chậm)", "loạn nhịp", "(như|giống) ~4 nhồi máu", "mệt tim", "(đau|nhói) ~3 xương ức", "mạch ~2 (nhảy|lung tung)", "tim đập ~2 (kinh khủng|kinh lắm|như điên)",
        ),
        MILD: ("tim ~2 đập ~2 (nhanh|mạnh|thình thịch|dồn dập|liên hồi)", "hồi hộp", "trống ngực"),
    },
    "tuan_hoan": {
        CRITICAL: ("huyết áp (đang|bị|tụt|hạ|còn|đo|được|chỉ|có|thấp)? (tụt|còn|được|chỉ|có|xuống)? (còn|xuống)? <[4-8]\\d>", "(da|người|chân|tay) ~4 vân tím", "vân tím", "sốc (nhiễm trùng|mất máu|nhiệt|phản vệ)"),
        STRONG: (
            "(vã|toát|đổ|tháo|túa|ướt|đẫm) ~2 mồ hôi", "mồ hôi ~3 (lạnh|vã|toát|đầm đìa|ướt|như tắm|hột|dầm dề|ròng ròng|đẫm|ra như|nhễ nhại)", "ra (nhiều)? mồ hôi (lạnh|hột)",
            f"(người|chân|tay|da|mình|bàn chân|ngón tay|ngón chân) ~2 {SKIN_COLD}", "(chân tay|tay chân) ~2 (lạnh|lạnh ngắt)", "(tụt|hạ) huyết áp", "huyết áp ~1 tụt",
            "(mặt|người|da|môi|nhìn) ~2 (trắng bệch|bệch|tái|!tái|nhợt|nhợt nhạt|xanh mét|mét|xanh xao|xanh lè|xám|xám ngoét|xám xịt|tím|tím tái|tím ngắt|trắng toát|(không còn|cắt không ra|không ra|cắt không còn) (giọt|chút|hột) máu|trắng như|xanh như)", "chân tay ẩm (ướt|lạnh)", "(tái|xanh) (mét|mặt|nhợt|xanh|xám|đi|mét)", "(mặt|người) ~1 (đỏ tía|tím tía|đỏ gay|đỏ bừng)", "(người|áo) ~1 ướt (rượt|sũng|đẫm|nhẹp)", "môi thâm", "mặt ~1 trắng (,|.|$|ra|tái|nhìn)", "tím (tái|ngắt|đen|lịm|môi|mặt|dần)", "!tím (lại|đi|dần|hết|rồi)", "dang tim (lai|di) (,|.|$)", "(xanh|trắng) mặt", "(ngón|móng) ~2 (tím|trắng bệch|xanh)",
            "(rét|lạnh) run ~2 (cầm cập|bần bật|bắn)", "run (cầm cập|bần bật)", "không ra (chút)? mồ hôi", "(da|người) ~2 (nóng như|nóng rực|nóng hầm hập|đỏ dần)", "không (có|ra) mồ hôi",
        ),
        MILD: ("(rét|lạnh) run", "ớn lạnh", "run rẩy", "run (người|lẩy bẩy)", "nóng (ran|hầm hập|hổi)", "bủn rủn"),
    },
    "y_thuc": {
        CRITICAL: (
            f"(gọi|kêu|lay|hỏi|vỗ|đánh thức|réo|lắc|nhéo|véo|dựng) ~4 (không|chưa|chẳng) ~2 {UNRESPONSIVE}", "không ~2 (phản ứng|tỉnh|nhúc nhích|mở mắt|hồi tỉnh|cựa quậy|biết gì|thức dậy)", "(kêu|gọi|đánh thức) ~2 (khó|không) (dậy|tỉnh|thức)", "(khó|không) ~1 (đánh thức|gọi dậy|lay dậy)", "đánh thức ~2 (khó|không)",
            "nằm ~2 (bất động|im re|im lìm|im thin thít|!đơ|im không|sõng soài)", "(mềm|ẻo|nhũn|rũ) ~1 (nhũn|oặt|lả|ra|rượi|như bún)", "lúc tỉnh lúc (mê|không)", "nửa tỉnh nửa mê", "(chưa|không) (tỉnh|thấy tỉnh)", "bất tỉnh", "hôn mê", "gọi ~3 (rên|ú ớ|ư ử)", "chỉ ~1 (rên|ú ớ)", "mất ý thức", "mất tri giác", "ngất (lịm|xỉu|đi|rồi)",
            "(gục|đổ gục|quỵ|gục mặt|khuỵu) (xuống|ngã|trên|luôn|tại|rồi|ngay|đầu)", "(ngã|té|lăn) ~1 (gục|quỵ|vật|lăn) (ra|xuống)?", "(ngã|té|nằm|xỉu|lăn) lăn", "lăn đùng", "(đờ|đơ|dại|thừ) ~1 ra", "nhìn ~1 (một|1) (chỗ|điểm)", "không ~1 (đáp|nói năng)", "nằm yên", "im (luôn|lặng|lìm)", "uốn (người|cong)", "(khuỵu|quỵ) ~1 (xuống|ngã|luôn)", "lăn ~2 (đùng|ra (đất|sàn|bất tỉnh))",
            "không ~1 (biết|nhớ) ~1 (mình|tên|con|ai|ngày|đang|đường về|đây là)", "không (còn)? nhận ~1 (ra|biết) ~2 (ai|vợ|chồng|con|người|nhà|mẹ|bố|cháu|mình|tôi|em|nhau)", "không ~1 nhận ra", "mắt (đờ|dại|đứng|lờ đờ) ~1 (dại|tròng|đẫn|ra)", "mê (sảng|man)",
            "bất tỉnh nhân sự", "(nói chuyện|gặp) ~2 với người ~1 (mất|chết|khuất)", "không biết ~3 (ngày|tháng|năm|mấy giờ|dùng|đang)", "(gọi|lay|kêu) ~5 (hừ|ú|ư|hu|ờ) ~5 (ngủ|nhắm|thôi)", "thiếp đi", "ậm ừ", "(gọi|lay) ~6 (rồi|lại) ~2 (ngủ|nhắm|lịm)","mở mắt không ~1 (lên|được|nổi)", "thở thoi thóp", "thoi thóp",
        ),
        STRONG: (
            "lơ mơ", "mệt lử", "lử đi", "người ~1 lử", "mơ màng", "lừ đừ", "li bì", "lờ đờ", "đờ đẫn", "lịm", "lú lẫn", "!lú", "lú lẩn", "ú ớ", "ngơ ngác", "ngây (ngô|dại)", "(bị|quên|hay|già) !lẫn", "lẫn (lộn|hẳn|thẫn)", "vật vã", "bứt rứt", "la hét (lung tung|liên tục|om sòm|không|suốt|như)", "!la !hét", "mê sảng", "nửa mê",
            "nói (chuyện)? ~2 (nhảm|sảng|lung tung|lảm nhảm|lung bung|linh tinh|lộn xộn|vô nghĩa|lầm bầm|xàm|!mớ)", "trả lời ~2 (lộn xộn|lung tung|không đúng)", "ngủ (gà|gật|lịm|li|lim|hoài|suốt|vùi|mê mệt|nhiều|nhiều hơn|mãi)", "(gọi|kêu|hỏi) ~2 (ú ớ|lơ mơ)",
            "(ngất|!xỉu|ngất xỉu)", "(té|ngã|đứng dậy|dậy là|là|cứ) xỉu", "(bị|muốn|sắp|suýt|gần|đang|đều|mà|đứa|rồi|người) xỉu", ", xỉu", "(mệt|người|yếu|nằm|đói) !lả", "!lả (đi|người|ra|rồi|dần)", "(mệt|yếu) lả", "người (là|lã|lả) (đi|ra|người|,|.|$)", "là là (,|.|$)", "(đứng|ngồi) ~2 không (nổi|vững|được|lên)", "(người|cứ) ~1 (lạ lắm|đơ|đờ)",
            "hỏi ~4 (lặp|mấy câu|hoài một câu)", "đi lạc", "không hiểu ~3 nói", "quờ tay", "nói trước quên sau", "(trước giờ|bình thường) ~2 minh mẫn", "cuồng loạn", "điên loạn", "nhà vệ sinh ở đâu", "nằm vật", "vật ra", "(người|cứ) thừ", "vật vờ", "bất thường", "đờ người", "không ~1 tỉnh táo", "gọi ~3 (hoài|mãi)", "mở mắt ~3 nhắm", "rũ rượi", "mệt ~1 (rã rời|rũ|không dậy|đừ)", "người ~2 (bủn rủn|mềm)", "ảo giác", "(nghe|thấy) ~3 (tiếng|người) ~2 (nói|xúi|trong đầu)", "(đọc|nói|hỏi) ~5 không ~2 (câu|đâu vào đâu|ăn nhập)",
        ),
        MILD: ("đom đóm", "choáng", "tối (tăm|sầm) mặt mũi", "say sẩm", "nằm vật", "teo (đi|tóp)", "chóng mặt", "xây xẩm", "hoa mắt", "tối sầm", "lảo đảo", "buồn ngủ", "mệt ~1 (quá|lắm|nhiều|rũ)", "người yếu", "kiệt sức"),
    },
    "than_kinh": {
        CRITICAL: (
            f"{FACE} ~4 (lệch|méo|!xệ|xệ|xếch|trễ|sụp)", "(một|1|nửa) (bên)? ~1 (miệng|mặt|mép) ~3 (lệch|méo|xệ|xếch|tê|đơ|cứng|liệt)", "(miệng|mặt) ~2 (một|1) bên ~2 (xệ|tê|đơ)", "cấm khẩu", "á khẩu",
            "(tay|chân|tay chân|chân tay) ~4 không ~1 (nhấc|cầm|cử động|nhúc nhích|giơ|bước|điều khiển|theo ý|nghe lời|có sức|còn sức|cảm giác|có lực|duỗi)", "(tay|chân) ~2 (buông thõng|xụi|kéo lê|liệt|cứng đơ|cứng đờ|cứng đờ|thõng)",
            "không ~1 (nhấc|cử động|nhúc nhích|giơ|điều khiển|cầm nổi|bước) ~2 (tay|chân|người|nổi)", "(tay|chân|hai chân|hai tay|2 chân) ~1 (mất|không có|không còn) cảm giác", "(rớt|!rơi|roi|tuột) ~1 (đũa|ly|chén|bát|cốc|muỗng)", "(cầm|bưng) ~4 (rớt|!rơi|tuột|không nổi|không được|không chặt)",
            "(nửa|1 bên|một bên) ~1 (người|thân|mặt|mình) ~3 (tê|yếu|liệt|nặng|đơ|cứng|không)", "(yếu|liệt|tê|xụi) ~2 (nửa|1|một) (bên|người|thân|mặt|mình)", "tay ~3 chân ~2 (cùng bên|bên) ~2 (yếu|tê|liệt)", "(chân|tay) ~2 (tê|yếu|liệt) ~2 cùng bên",
            "(nói|giọng) ~4 (người say|ngậm|méo tiếng|líu|líu lo|không ra (tiếng|chữ|lời|câu)|không thành (tiếng|lời|câu)|không rõ (chữ|tiếng|lời))", "(không|chẳng) nói (được|nổi|ra) (tiếng|lời|câu|chữ|gì)", "nói không (được|nổi|ra|thành)", "đọc ~3 không thành", "không đọc ~2 (được|nổi)", "(uống|ăn) ~4 (chảy|trào|đổ) ra ~2 (mép|miệng|bên)",
            "(mắt|nhìn) ~5 (mù|tối đen|tối thui|tối om|không thấy (gì|đường))", "mù (hẳn|luôn|một|đột ngột|mắt)", "mất ~3 (thị lực|tầm nhìn|vùng nhìn|nửa mắt)", "mắt ~6 tối (hẳn|dần|thui|đen)", "mặt ~1 đỏ (ra|tía|bầm)", "(màn|rèm) ~2 (đen|che|kéo)", "(liệt|yếu|tê) ~3 (dần|lan|lên) ~3 (lên|dần|tới|bụng|tay)",
            "cười ~1 (không đều|lệch|méo)", "mặt ~1 (đờ|đơ) ra", "(tay|chân) ~3 (lê lê|lết|!lê)", "ngậm hột thị", "(tay|chân) ~3 (cầm|viết|đi) ~3 không ~2 được", "làm (rơi|rớt|roi) ~2", "tay ~2 (rớt|rơi) ~1", "(giật|run) ~3 (tay|chân|bên) ~3 không (dừng|ngừng)", "không điều khiển", "không (còn|có)? cảm giác ~4 (xuống|chân|tay|nửa|thắt lưng)", "(liệt|yếu) ~1 (hai|2|cả hai) chân", "không ~1 (điều khiển|làm chủ) ~2 (được|nổi|tay|chân|,|.|$)", "(hàm|miệng) ~3 (cứng|không (mở|há))", "không (mở|há) ~2 (miệng|hàm)", "mắt ~3 (nhìn ngược|trợn|đảo)", "(lên|làm) kinh (,|.|$|#|liên|mấy|từ|rồi)", "(cơn|con) ~3 (chưa (ngớt|dứt|hết)|tới cơn|lại cơn|cơn khác)", "không ~1 thấy ~1 (gì|đường) ~3 mắt", "mắt ~3 không ~1 thấy", "(góc|nửa) ~2 (mắt|tầm nhìn) ~2 (tối|mất|đen)", "(người|tay|chân|bên) ~4 nặng như (chì|đá)", "(đổ|rơi|rớt) ~2 (tháo|cơm|nước) ~2 (ra|hoài)",
            # "co giat do": không dấu thì có thể là "có giặt đồ", để luật co_giat trong redflags.py xét ngữ cảnh.
            "co !giật", "(giật|gồng|co cứng|co quắp|co quặp) ~2 (liên hồi|liên tục|người|đùng đùng|toàn thân|tay chân|cứng|mạnh)", "(người|tay chân|chân tay|mình) ~3 (giật|cứng đơ|cứng đờ|gồng|co quắp|co quặp|co giật|cứng ngắc|co cứng)", "(cắn|cứng|nghiến) (lưỡi|hàm|răng) ~4 (giật|máu|co)", "(mắt|tròng) ~3 (trợn|đảo|lộn|ngược|đứng tròng)", "sùi ~1 (bọt|nước)",
            "(vừa|mới|đang|lên cơn) giật", "giật ~1 (xong|rồi|tiếp|thêm)", "lên (cơn|con) (động kinh|giật)", "(động kinh|cơn giật|con giật|cơn) ~4 (liên tiếp|kéo dài|chưa dứt|không dứt|không hết)", "(tê|yếu) ~2 (môi|lưỡi) ~5 (thở|chân|tay|nói)", "(đau|nhức) đầu ~4 (búa bổ|sét đánh|chưa từng|chưa bao giờ|kinh hoàng|khủng khiếp|dữ dội nhất)",
        ),
        STRONG: (
            "tê ~2 (môi|lưỡi|miệng|mồm)", "(cứ|hay|liên tục) nảy người", "tê ~1 (dần|nửa|bì)", "(yếu|liệt) ~2 (tay|chân|người)", "(tay|chân) ~2 (yếu|liệt|!đơ|xụi)", "(cứng|gồng|!cứng) ~1 (cổ|gáy|đờ|đơ)", "(cổ|gáy|người) ~1 cứng", "sợ ~1 (ánh sáng|sáng|đèn)", "nhìn (đèn|sáng) ~4 (khóc|chói|quầng|đau)", "!nhìn !đôi", "(nhìn|thấy) ~5 (thành|ra) (hai|2)", "như ~2 che", "đi ~2 không ~2 (thẳng|vững)", "quay cuồng", "quầng ~1 (sáng|mờ|xanh|đỏ)", "chớp sáng", "ruồi bay", "(cổ|gáy) ~2 cứng", "!nặng !đầu", "(người|cánh) ~1 nảy", "giật nảy", "chói mắt", "nhìn ~2 thành (hai|2)", "(đi|bước) ~2 (loạng choạng|xiêu vẹo|lảo đảo|xiên xẹo|không vững|té lên)", "loạng choạng", "đau ~1 mắt ~2 (dữ dội|!dữ)",
            "giật mình ~2 (hoài|liên tục|chới với|nhiều|suốt)", "(cứ|hay|liên tục) giật mình", "chới với", "nói ~2 (!đớ|líu|lắp bắp|khó|ú ớ|ngọng nghịu|không rõ|không được)", "líu lưỡi", "nói (lắp|!lặp)", "đơ lưỡi", "(tay|chân) ~1 (tê rần|tê cứng)", "(không|hết) ~1 cử động", "(vùng yên ngựa|tê ~2 (hậu môn|bẹn|mông))", "không ~2 (nhịn|giữ|kiểm soát) ~2 tiểu", "(tiểu|đi ngoài) không tự chủ", "(bí|không) ~1 (đi)? tiểu ~1 (được|nổi|dắt)", "!bí !tiểu", "run (giật|lẩy bẩy)", "sụp mí", "mí ~2 sụp",
        ),
        MILD: ("(đau|nhức) ~1 đầu", "đầu ~2 (đau|nhức)", "(nhìn|mắt) ~3 (mờ|nhòe)", "nặng đầu", "nảy người", "mờ mắt", "tê (tay|chân)", "nói (đớ|ngọng)", "!run", "run (tay|chân|quá)"),
    },
    "mau": {
        CRITICAL: (
            f"{VOMIT} ~5 (máu|huyết) ", "(ho|khạc) ~4 (cả|toàn|nhiều|đầy|bụm|cốc|ca|bát|cục|ngụm|chén|ly) ~3 máu", "(ho|khạc) ~4 máu ~3 (tươi|cục|bụm|ngụm|cốc|ca|bát|nhiều|liên tục|chén|ly)", "máu ~4 (phun|tuôn|xối|vọt|bắn|ồ ạt|xả|thành tia|không ngừng|không cầm|lênh láng|tùm lum|đầm đìa|ròng ròng|như nước|vòi)", "(không|chưa) ~1 cầm ~2 (máu|được)",
            "máu ~3 (chảy|ra) ~3 (hoài|mãi|nhiều|quá|không|chưa|liên tục|ướt)", "(chảy|ra|mất|đi ngoài) ~3 (nhiều|cả vũng|xối xả|quá nhiều|lênh láng|toàn) ~1 máu", "(ra|chảy) (máu|huyết) ~5 (nhiều|xối xả|không ngừng|hoài|chưa cầm|ướt|không cầm|ồ ạt|ào ào|không dứt|cục)", "(ướt|thấm|đẫm|đầy) ~4 (băng|khăn|quần|nệm|gạc|tã|bồn|bỉm|áo) ~3 (máu|huyết)?",
            "(máu|huyết|kinh) ~5 (ướt|thấm|đẫm|đầy) ~4 (băng|khăn|quần|nệm|gạc|tã|bồn|bỉm|cái|áo|chậu)", "máu ~4 (!bắn|tung tóe|trào|tràn|ứa|túa|đỏ lòm|be bét|thành dòng|sũng|ướt|từng cục)", "máu ~4 (rong rong|ào ào|ra áo|ròng)", "(thau|bụm|chậu|bát|tô) máu", "(toàn|nuốt|ngậm|đầy) máu", "nước đỏ (lòm|tươi|au)", "bọt ~2 (hồng|máu)", "(ướt|sũng) ~2 máu", "(be bét|bê bết) ~1 máu", "(rong|ra|băng) huyết ~4 (cục|băng|tái|choáng)", "ra máu cục", "(kinh|huyết) ~4 (như xối|xối|ồ ạt|ào ạt|như thác)", "máu me", "vũng máu",
        ),
        STRONG: ("máu (ra)? nhiều", "máu khó đông", "(ra|chảy|có|rỉ|dính|thấy|rướm) ~2 (máu|huyết)", "(ho|khạc|tiểu|đi ngoài|đi tiểu) ~4 máu", "máu ~2 (chảy|ra|rỉ|tươi|bầm|đen|cục)", "(phân|đi ngoài|đi) ~4 (đen|hắc ín|bã cà phê)", "đi ngoài ~4 (nhầy đỏ|như mứt|mứt)", "rong huyết", "(băng|băng vệ sinh) ~3 thay ~2 (miếng|cái|lần)", "thay ~3 (băng|miếng) ~3 (tiếng|giờ|phút)"),
        MILD: ("chảy máu (cam|mũi|chân răng|răng|lợi)", "bầm"),
    },
    "bung": {
        CRITICAL: ("thoát vị ~7 (cứng|không đẩy|không ~2 lên|nghẹt|tím)", "bụng ~4 (cứng như|gồng cứng|co cứng|cứng ngắc|cứng đờ|như gỗ|như đá)", "(sờ|đụng|chạm|ấn) ~2 (vào|tới|vô) ~4 (la|hét|thét|khóc|giãy)", "không ~3 (đụng|chạm|sờ|ấn|dung) ~2 bụng", "nôn ~5 (phân|hôi)", f"{VOMIT} ~5 (như phân|mùi phân)"),
        STRONG: (
            "bụng ~3 (cứng|chướng|trướng|phình|căng|gồng|gò|to căng|trương)", "đau ~3 (!quằn|quằn quại|quặn thắt|vật vã|lăn lộn|gập người|khom)", "(bụng|đau) ~6 (quằn quại|gập người|khom|lăn lộn|không đi nổi|không đứng)", "đau ~3 bụng ~5 (dữ|dữ dội|khủng khiếp|kinh khủng|không chịu)",
            "đau ~4 (hố chậu|bụng dưới bên|dưới bên|bụng) phải", "bụng ~2 (bên)? phải", "(đau)? ~1 (lan|lăn) (hết|khắp|cả|ra) ~2 (bụng|lưng)", "đau ~2 cả bụng", "(bên|qua) phải ~7 (nhảy|ho|đi|ấn|chạm) ~3 đau", "đau ~2 (co rúm|nằm co|co rúm|xoắn)", "nằm co", "đau ~2 thượng vị", "thoát vị ~5 (đau|lòi)", "(bẹn|háng) ~4 (cứng|cục) ~4 đau", "bụng ~3 không ~3 (đụng|chạm|sờ|ấn)", "phình ~1 (mạch|động mạch)", "đau ~2 sườn phải", "bụng ~3 căng ~1 (đau|cứng)", "(nôn|ói) ~5 (xanh|vàng|mật)",
        ),
        MILD: ("đau ~3 bụng", "bụng ~2 (đau|quặn|thốn)", "đau (dạ dày|hạ sườn|lưng)", "(đau|đầy) bụng", "đau ~2 quanh rốn"),
    },
    "ruot_thua": {
        STRONG: ("(ruột thừa|(đau|bụng) ~4 (bên|qua|hố chậu|dưới|dưới bên) phải)", "(nhảy|ho|ấn) ~3 (đau nhói|đau hơn|nhói)"),
        MILD: ("(quanh|vùng) rốn",),
    },
    "tac_ruot": {
        STRONG: ("(không|chưa) ~3 (xì hơi|đánh hơi|đánh rắm|đánh rấm|danh ram|trung tiện|!địt)", "khong ~3 dit (,|.|$|duoc)"),
        MILD: ("không ~2 đi ngoài",),
    },
    "non": {
        STRONG: (f"{VOMIT} ~3 (liên tục|vọt|hoài|vòi rồng|như vòi|không dừng|liên miên|suốt|không ngừng|không cầm|mấy lần|# lần|nhiều lần|thốc tháo|tất cả|ra hết|miết)", "(nôn|ói) ~2 (mật|vọt|thốc|liên miên)", "(tiêu chảy|đi ngoài) ~4 (<[1-9]\\d>|chục) lần"),
        MILD: ("(buồn)? (nôn|ói|!mửa)", "nôn (ói|mửa)", "(tiêu chảy|đi ngoài) ~3 (liên tục|hoài|# lần|chục|như nước|tóe)", "tiêu chảy", "đi ngoài (lỏng|phân lỏng) ~3"),
    },
    "mat_nuoc": {
        STRONG: ("mắt ~2 (trũng|hốc hác)", "(tã|bỉm) ~2 khô", "không ~2 nước (mắt|tiểu)", "(không|ít|hết|chưa) ~1 (đi)? tiểu (,|.|$|từ|cả|được|nữa|gì|suốt|tiện)", "tiểu (ít|không (được|ra|nổi))", "(da|môi) ~2 (nhăn nheo|khô quắt|khô queo|khô nứt)", "người khô (quắt|queo)", "uống không (được|nổi|vô)", "không uống ~1 (được|nổi|nước)", "(phân|đi ngoài) ~3 nước vo gạo", "(không|bỏ) ~1 (ăn|uống) (được|nổi|gì|hết)"),
        MILD: ("chuột rút", "khát"),
    },
    "sot": {
        STRONG: ("(sốt|nóng|nhiệt độ|thân nhiệt|sot) ~4 <(39|4[0-2])(\\.\\d+)?>", "sốt ~2 cao", "sốt ~4 (rét run|lạnh run|cầm cập|co giật|không hạ)", "sốt xuất huyết", "(bị|nghi) uốn ván", "(nhiễm trùng (máu|huyết)|viêm màng não)", "(vết mổ|vết thương) ~2 (mủ|mưng|sưng)", "(đỏ|sưng) ~3 lan ~2 (nhanh|rộng|lên|tới|đến)", "vàng (da|mắt|khắp|khè|đến|tới)", "(da|người) vàng", "thóp ~1 (phồng|lõm|trũng|căng)"),
        MILD: ("sốt", "(người|đo|cặp) ~3 <3[89](\\.\\d)?>", "nóng ~2 <3[7-9](\\.\\d)?>", "nhiệt độ ~2 <3[89](\\.\\d)?>", "(nổi|phát) ban", "chấm đỏ", "nhiễm trùng", "(tiểu đục|hông lưng)"),
    },
    "bu": {
        STRONG: ("bỏ (bú|sữa|ăn|ti)", "(không|chẳng|lười|hết) ~3 (bú|!ti|ti|dậy ăn)", "bú ~1 (kém|ít|yếu|không)", "(khóc|tiếng khóc) ~2 (yếu|không ra tiếng|rên|thét|ngất|không ra|the thé|èo uột|suốt)", "không ~1 khóc (được|thành tiếng|,|.|$)", "(rốn|cuống rốn) ~5 (mủ|đỏ lan|hôi|máu)"),
    },
    "di_ung": {
        CRITICAL: (
            "(!lưỡi|lưỡi|thanh quản|họng|cổ họng) ~3 (sưng|phù|to lên|to ra|phồng|đầy lên|dày lên|dày)", "(sưng|phù|phồng) ~2 (lưỡi|thanh quản|họng|cổ họng)", "(họng|cổ họng) ~3 (nghẹt|nghẽn|nghẹn|thít)",
        ),
        STRONG: ("(sưng|phù|phồng|húp|vều) ~3 (môi|mặt|mắt|mí)", "(môi|mặt|mắt|mí) ~4 (sưng|phù|phồng|húp|!vù|vu len|vều|nở|trái chuối|múi mít|bánh bao|trái cà)", "(ong|vò vẽ|bắp cày) ~4 (đốt|chích) ~4 (mấy chục|# (mũi|vết|nốt|con)|cổ|mặt|miệng|đầu)"),
        MILD: (
            "(ăn|uống|bôi|tiêm|chích|truyền|vaccine|vacxin|vắc xin) ~7 (xong|về|được|vào|rồi|vô)", "(sau|vừa|mới|moi) ~2 (tiêm|chích|truyền|uống|ăn)", "(ong|kiến|bọ cạp|nhện|rết|sứa|côn trùng|vò vẽ) ~4 (đốt|chích|cắn|chạm)", "dị ứng", "(ngứa|mề đay|mày đay|mẩn)", "nổi (sần|!đỏ)",
        ),
    },
    "doc": {
        CRITICAL: (
            f"{SWALLOW} ~5 {TOXIC}", f"{SWALLOW} ~3 (cả|hết|nguyên|nửa|mấy|nhiều|1|một|#|gần hết) ~1 {PACK} ~4 (thuốc|ngủ|an thần|para|paracetamol|panadol|siro|sắt|hạ sốt|giảm đau|huyết áp)", f"{SWALLOW} ~3 thuốc ~4 (cả|hết|nguyên) ~1 {PACK}", "(uống|nuốt) ~4 <[1-9]\\d> (viên|vỉ)", f"(lấy|cầm|mở) ~1 nhầm ~4 {TOXIC}", "(uống|nuốt) ~2 (nắm|vốc|đống) ~2 thuốc", "(uống|nuốt) ~2 thuốc quá liều",
            "(xịt|đổ|nhét|nhỏ) ~3 (vào|vô) (miệng|mồm)", "gấp ~2 liều", "(uống|cho) ~2 (gấp|quá) ~3 liều", "(uống|nuốt) ~3 (đống|cả đống) ~1 thuốc", "uống ~2 thuốc ~1 (!lắc|kích dục|!lạ)", "uong thuoc lac", "(uống|nuốt|ăn) ~2 (nhầm|lộn|lầm|phải) ~3 (thuốc|!chai|lọ|chất|!bả|vỉ)", f"{TOXIC} ~4 (uống|nuốt|liếm|húp) ~2 (ngụm|hết|phải|hớp|nhầm|vào|rồi|luôn|một|1)", "(bé|cháu|trẻ|con|thằng nhỏ) ~2 (uống|nuốt) ~2 (mấy|nhiều|#) viên", "thuốc ~3 của (ông|bà|mẹ|bố|ba|má)", "(uống|nuốt) ~2 (thuốc ngủ|an thần|thuốc) ~1 (nhiều quá|nhiều lắm|quá nhiều)", "(uống|nuốt) ~1 (nhiều|quá nhiều|đống) (thuốc|viên)",
            "(ngộ|trúng) độc", "quá liều", "sốc thuốc",
        ),
        STRONG: (
            "(ăn|uống|nhậu|nếm|ngậm) ~3 (nấm|lá (ngón|cây|rừng|lạ)|cá nóc|nóc|thịt cóc|cóc|trứng cóc|mật cá|so biển|củ (sắn|đậu)|sâm đất|hạt (lạ|mã tiền)|rượu)", "(rượu|nhậu) ~1 (lậu|lạ|thuốc|ngâm|cồn|say)", "(nhậu|rượu) ~3 (hôm qua|lạ|về)", "ngửi ~2 mùi ~2 (gas|ga|khí|sơn|xăng)", "mùi gas",
        ),
        MILD: ("(nhậu|rượu|uống nhầm|uống lộn|ăn phải)",),
    },
    "chan_thuong": {
        CRITICAL: (
            "(xương|gãy) ~5 (lòi|lộ|trồi|đâm|!hở|chìa) ~2", "(đứt|cụt) (lìa|rời|mất|hẳn|luôn|gần|hết|gân|động mạch|mạch máu)", "(lìa|đứt rời) ~2 (ngón|bàn|cánh|tay|chân)", "(ngón|bàn|cánh) ~3 (lìa|đứt lìa|đứt rời|!nát|dập nát|dập)", "(máy|cưa|cắt|chém|kẹt) ~4 đứt ~2 (ngón|bàn|cánh)", "(dập|!nát|dập nát|nghiền|nát bét) ~3 (tay|chân|ngón|bàn|người)", "(tay|chân|ngón|tóc) ~2 (kẹt|cuốn|mắc) ~2 (máy|cửa|thang)", "(tay|chân|ngón|bàn|qua chân) ~3 (dập nát|nát|nát bét|bẹp)", "(!cán|cán qua|can qua|cuốn|nghiến|!đè|bị đè) ~3 (qua|vào|lên|trúng|dứt|nát|chân|tay|người)",
            "(chém|đâm|!bắn|thọc|xiên) ~4 (cổ|bụng|ngực|đầu|lưng|mắt|mạng sườn|sườn|háng)", "(bị|vừa) ~2 (đâm|chém|!bắn)", "(vật nhọn|dao|kéo|cọc|đũa|que|mảnh) ~3 (đâm|chọc|chém|xuyên|cắm) ~2", "(xuyên|đâm|ghim|cắm) ~2 (qua|vào|thủng|trúng) ~3 (tay|chân|người|đùi|bắp|mắt|cổ|bụng|ngực|đầu)", "(chân|bàn chân) ~2 (xoay|quay) ra ngoài", "ngón ~4 cụt", "xương ~2 (chọc|thủng) ~2 (da|ra)", "(máy|cửa) ~1 (ép|kẹp|dập) ~4 (bàn tay|ban tay|bàn chân|cánh tay|đầu|dập)", "(bò|trâu|xe|lợn|heo) ~1 (!húc|hung vao)", "đứt ~1 (đầu|đốt|#|mấy|hai|ba|một) ngón", "(đè|sập|đổ|rơi|rớt) ~2 (lên|trúng|vào|vô) ~1 (người|đầu|chân|tay|ngực|bụng|bàn chân|em|mình)", "(cắt|đứt|cứa) ~2 (tới|đến|lòi|thấy|vô) xương", "ngực ~2 (lún|lõm|xẹp)", "ép ~3 (tường|cửa|xe)", "(điện|cao thế) ~1 (!phóng|giật)", "cao thế phóng", "(cho|chọc|thọc|đút) ~2 tay ~4 điện", "(sóng|nước) ~2 cuốn", "ép tim", "bò cạp ~3 (chích|đốt) ~5 (giật|dãi|thở)", "chó (dại|dai) ~2 cắn", "(bị|máy) ~2 (cuốn|nghiến|cày) ~2 (chân|tay|vào)", "bụng ~3 căng ~5 xanh", "(cột sống|đốt sống|cổ|xương chậu|xương đùi|hộp sọ|sọ) ~2 gãy", "gãy ~2 (cột sống|cổ (,|.|$|cứng|gập|khi)|xương chậu|xương đùi|đùi|sọ|xương sườn ~4 thở)",
            "(dịch|nước|máu) ~4 (tai|mũi) ~4 (đánh|đập|té|ngã)", "(đánh|đập|té|ngã) ~8 (dịch|máu|nước) ~4 (ra|từ) ~2 (tai|mũi)", "(chảy|ra) ~2 (dịch|nước) ~2 (ra|ở|từ)? tai", "(dịch|máu|nước) ~2 (ra|từ) (lỗ)? tai", "đầu ~3 (chảy máu|!bể|!vỡ|lõm|toác)", f"({FALL[1:-1]}|nhảy|lọt) ~5 (tầng|lầu|mái|cầu thang|gác|giàn giáo|gian giao|dan giao|gian giáo|ban công|nóc|cây|thang|giếng)",
            "(điện|ổ cắm|dây điện) ~3 (giật|giựt|hút)", "(chạm|đụng|chọc|chọt|!sờ|vướng) ~3 (điện|dây điện|ổ điện|ổ cắm)", "giật điện", "(sốc|xẹt) điện", "sét đánh (trúng|vào|bị)", f"({FALL[1:-1]}|chìm|lọt|úp) ~3 {WATER} ", "!đuối", "(đuối nước|sắp đuối|bị đuối|đuối hồ)", "chìm ~2 (nước|dưới|trong|xuống)", "(vớt|kéo|lôi) ~3 (lên|ra|được) ~5 (thở|tím|tỉnh|phản ứng|khóc|nước)",
            f"(phỏng|bỏng|!đổ|tạt|dội|!té|ụp|văng|úp|!bắn|dính|kéo|hắt) ~4 {HOT} ~5 (vào|lên|vô|trúng|hết|đầy|xuống|hai|khắp|cả|cháy) ~2 {BODY}", "(thọc|thò|nhúng|ngã|té|úp) ~4 (nước sôi|nồi|dầu sôi|chảo|bếp)", f"lửa ~4 (cháy|liếm|bén|táp) ~3 {BODY}", f"{HOT} ~4 (!đổ|do (vao|len|xuong|trung)|tạt|dội|văng|bắn|dính|hắt|ụp) ~4 {BODY}", "(!phỏng|!bỏng|phỏng (nước|rộp|lửa|xăng)|bỏng (nước|lửa|xăng|dầu)|cháy) ~4 (hết|cả|khắp|nửa|gần|toàn|đầy|rộng) ~3 (người|tay|ngực|mặt|bụng|lưng|chân|thân|cổ)",
            "(hóa chất|axit|vôi|bột|tẩy|keo|clo|xi măng|kiềm|nước rửa|cồn) ~6 mắt", "mắt ~5 (hóa chất|axit|vôi|kiềm|keo|xi măng)", "(đâm|chọc|văng|bắn|cắm|dằm) ~4 (vào|trúng|vô) ~1 mắt", "(rắn|rắn độc|hổ mang|rắn lục|cạp nong|cạp nia|hổ đất|lục đuôi đỏ) ~5 (cắn|mổ|táp|đớp)", "(cạp nong|cạp nia|hổ mang|rắn)  ~2 cắn", "(chó|mèo|!khỉ|!dơi) ~2 dại ~3 cắn", "(chó|mèo) ~3 cắn ~3 (cổ|mặt|đầu)", "!dại ~1 cắn", "bị dơi ~1 cắn",
            "(xe|ô tô|xe tải|container|tàu) ~2 (tông|đụng|cán|húc|đâm|quẹt) ~5 (bất|nằm|đầu|máu|bụng|chân|không|văng)", "tai nạn ~4 (nằm|bất|máu|bụng|đầu|nặng|không|tái|gãy)", "(vết mổ|chỗ mổ|vết thương) ~3 (bung|toác|bục|hở toang)", "(tay|chân|cổ tay|khớp|xương) ~2 biến dạng", "(mắt) ~5 (thủng|vỡ|chảy nước trong)", "(phồng rộp|rộp|tuột|cháy) ~2 (da|hết|đen|tuột)",
        ),
        STRONG: (
            "(!bỏng|!phỏng)", "(bị|em|mới) (bỏng|phỏng)", "(bỏng|phỏng) (nước|lửa|xăng|dầu|gas|bô)", "(phồng|da) ~1 (rộp|tuột|cháy)", f"({FALL[1:-1]}|đụng|!tông|đập|va|đánh) ~4 đầu (,|.|$|xuống|vào|vô|vô|rồi|giờ)", "đầu ~3 (đập|va|đụng|trúng) ~1", "(đập|trúng) ~1 (hông|bụng|ngực|lưng|đầu|cổ)", "(!tông|!cán|!húc|tai nạn|tông xe|đụng xe|(xe|bị) (tông|húc))", "xe ~1 đụng", "(!gãy|!bể|!vỡ|rạn) ~2 (xương|tay|chân|sườn|cổ tay|hàm|mũi|đùi)", "(bị|té|ngã|nghi|chắc) ~2 gãy", "gãy (xương|tay|chân|sườn|cổ tay|đùi|ngón)", "bong (ca|het|nua) (lung|nguoi|mat|tay|chan|bung|nguc)", "(chó|mèo|!khỉ|chuột) ~2 cắn", "(vết|đứt|cắt|rách) ~4 sâu", "(hàm|mặt|mắt) ~2 (vỡ|biến dạng)", "(cổ|lưng) ~6 không ~1 (dám)? (cử động|xoay|nhúc nhích)", "(té|ngã) (giàn|xe|lầu)", "(mang|vết|chỗ) ~1 (đâm|chém)", "té ~3 võng", "té ~2 trên", "(rắn|ran) ~4 (cắn|can)", "máu ~3 tròng", "(rớt|rơi|rot) ~1 trúng đầu", "u ~2 cục", "(rách|toác) ~2 (mặt|da đầu|mắt|môi|đầu|thịt)", "bầm ~3 (khắp|lan)", "cổ không ~2 (quay|xoay|cử động)", "đập (háng|mông|đầu)", "(trúng|đập|va) ~2 mắt", "mắt ~4 không ~1 mở",
        ),
        MILD: (FALL, "(chấn thương|va đập|bị đánh)", "đứt tay", "(sưng|bầm) ~2 (to|tím)", "sơ suất"),
    },
    "thai_ky": {
        CRITICAL: (
            "(thai|con|bé|em bé|bụng) ~6 (không|ngừng|ngưng|ít|hết|yếu|bớt|giảm) ~2 (đạp|máy|cựa|cựa quậy|quậy|động đậy|cử động)", "không ~4 (thai|con|bé|em bé) ~2 (đạp|máy|cựa|cựa quậy|quậy|động đậy)", "(thai|con|bé|em bé) (đạp|máy) ~3 (yếu|ít|không)", "(em bé|bé|thai|con) ~3 bụng ~3 (im|im thin thít|im re)", "(đầu|chân|tay|dây|rốn|dây rốn|nhau) ~5 (thò|lòi|sa|thòi|lọt) ~1 ra", "(thấy|có) ~4 (thò|lòi|thòi) ra", "vỡ ối", "ối ~2 (vỡ|rỉ|ra|chảy)", "(bầu|thai|tháng) ~3 nước ~1 (chảy|ra) (ào|ướt|nhiều)", "nước chảy ~1 (ào|ròng) ~2 chân", "nước ối (ra|chảy|rỉ|vỡ|xanh|ào)", "(bầu|thai) ~8 huyết áp ~3 <1[4-9]\\d|2\\d\\d>", "(đau|rặn) ~2 đẻ", "chuyển dạ", "(sắp|đẻ|sinh) rơi",
            "(bầu|thai|sau sinh) ~8 (co giật|giật|ngất)", "(bầu|thai) ~3 (té|ngã|bị đánh|tông|sẩy|sảy)",
        ),
        STRONG: ("(sản dịch|dịch|nước) ~2 hôi", "(sảy|sẩy|động|dọa sảy) thai", "đau ~3 từng cơn", "chảy nước ~2 âm đạo", "gò ~3 (liên tục|dồn dập|nhiều|cứng)", "gò ~4 (cứng|# phút)", "(bầu|thai) ~4 (tai nạn|tông|té|ngã)", "(đau|tức) ~2 (dưới)? ~1 ức", "đau ~3 bụng ~2 (dồn dập|từng cơn)", "(bầu|thai) ~5 (sưng|phù) ~2 (mặt|tay|vù|húp)"),
        MILD: ("(sưng|phù) ~2 (chân|tay)", "(chân|tay) ~4 (sưng|phù)"),
    },
    "huyet_ap": {
        STRONG: ("huyết áp ~3 <1[6-9]\\d|2\\d\\d>",),
        MILD: ("huyết áp ~3 <1[45]\\d>", "huyết áp (tăng|lên|cao)"),
    },
    "nhieu_nguoi": {
        STRONG: ("(ai|mọi người|mấy người|cả nhà|cả phòng|mấy đứa) ~1 cũng ~3 (choáng|xỉu|nôn|ói|đau đầu|nhức đầu|mệt|lả|tiêu chảy)",),
    },
    "lan": {
        MILD: ("(lan|chạy|xuyên|dọc) ~3 (cánh tay|hàm|lưng|vai|cổ)",),
    },
    "van_dong": {
        STRONG: ("không ~2 (đứng|đi|bước) ~2 (được|nổi|lên)", "(đứng|đi|bước) không (được|nổi|vững)", "(chân|tay) ~2 (ngắn đi|ngắn lại|vẹo|lệch)"),
    },
    "ban_tim": {
        STRONG: ("(chấm|ban|đốm|nốt|nhúm|mảng) ~4 (tím|bầm|không mất|ấn)", "ấn ~3 không ~1 (mất|biến mất)"),
    },
    "duong": {
        CRITICAL: ("đường (huyết|máu|mao mạch|tụt|còn|đo|được|có|lên|tới|xuống|vọt) ~3 <[12](\\.\\d+)?|3(\\.[0-4])?|(?:2[5-9]|[3-6]\\d)(\\.\\d+)?> (,|.|$|chấm|mmol|mg|run|rồi|mà|thở|vã|lơ|li)", "đường ~5 (tụt|hạ|còn) ~3 <[1-6]\\d|[12](\\.\\d+)?|3(\\.[0-4])?>", "(tụt|hạ) đường ~8 (run|vã|lơ mơ|xỉu|ngất|mồ hôi|lả)"),
        STRONG: ("(tụt|hạ) đường (huyết)?", "đường ~5 (<1[6-9]|2\\d|[3-6]\\d(\\.\\d)?>)", "máy ~4 (hi|high|lo|low) (,|.|$|mà|rồi|luôn)", "(báo|hiện|ra) (chữ)? (hi|lo) ", "mùi ~3 (trái cây|táo|aceton|hoa quả|tạo)", "(miệng|thở) ~3 hôi ~3 (trái cây|táo)", "(miệng|thở) ~2 mùi", "máy ~2 đo ~2 <2\\d|[3-6]\\d|[12](\\.\\d)?>", "(nhịn|chưa|bỏ) ~1 ăn ~4 run", "quên (tiêm|chích) (,|.|$|insulin|thuốc)", "(hết|quên|ngưng|bỏ) ~2 (insulin|thuốc tiểu đường)"),
        MILD: ("(khát|tiểu) ~2 nhiều",),
    },
    "sinh_duc": {
        CRITICAL: ("(tinh hoàn|bìu|hòn dái|trứng dái|!dái) ~8 (đau|sưng|thốn|đỏ)", "(đau|sưng|thốn|buốt) ~6 (tinh hoàn|bìu|hòn dái|trứng dái|!dái)", "(dương vật|!chim|cậu nhỏ) ~2 (cương|cứng) ~5 (tiếng|giờ|không xẹp|không xìu)", "cương ~5 (không (xẹp|xìu)|tiếng)"),
    },
    "keu_cuu": {
        CRITICAL: ("không qua khỏi", "sắp (đi|mất) rồi", "gọi (ngay|giúp|giùm|gấp) (115|113)"),
        STRONG: ("115", "gọi 113"),
    },
    "chi": {
        STRONG: ("(chân|tay) ~2 (tím đen|đen dần|lạnh như đá)", "tím đen", "(bắp chân|bắp chuối|đùi|chân (trái|phải)|(một|1) (bên)? chân|bắp) ~3 sưng", "sưng ~3 (bắp chân|đùi|một chân|1 chân)"),
    },
    "tre_kinh": {
        STRONG: ("(trễ|chậm|mất|tắt) kinh ~9 (đau|ra máu|ra huyết|choáng|xỉu)", "que ~2 (hai|2) vạch ~2 (đau|ra)"),
        MILD: ("(trễ|chậm|mất|tắt) kinh", "(hai|2) vạch", "thai dương tính", "que ~2 dương tính"),
    },
}  # fmt: skip

# Tâm lý: cộng riêng để lời đáp dùng đúng nội dung dành cho người muốn tự hại.
SELF_HARM: dict[str, dict[int, tuple[str, ...]]] = {
    "y_dinh": {
        CRITICAL: (
            "không ~1 (muốn|thiết|còn muốn|thiết tha) ~4 (sống|tồn tại|có mặt) (,|.|$|nữa|làm|trên|tiếp)", "không ~1 (muốn|thiết) ~1 (sống|tồn tại)", "(muốn|định|sắp|đòi|tính|toan) ~1 nhảy (xuống|lầu|cầu|sông)", "(muốn|sẽ|định) ~1 kết thúc (,|.|$|đi|thôi|luôn|rồi|hết|nó|đêm nay|hôm nay|tối nay|ở đây)", "(không|chẳng) còn ~3 lý do", "ngoài ~1 lan can", "(ngủ|giấc) ~6 không ~2 (tỉnh|dậy|thức)", "(chán|ghét|mệt) ~1 (sống|sống lắm)", "sống ~6 (bằng chết|vô nghĩa|làm gì|không ý nghĩa)", "chết ~1 (quách|cho xong|cho rồi|cho khuất|cho nhẹ|cho khuây|đi cho)", "(muốn|định|sẽ|đòi|dọa|tính|toan|sắp) ~1 (tự tử|tự sát|!tự !vẫn|kết liễu|quyên sinh|nhảy lầu|nhảy cầu|nhảy sông|treo cổ)",
            "tiếng (ai|người|nói) ~2 (bảo|xúi|kêu|biểu)", "(rạch|cứa) ~3 (cổ tay|mạch|tay)", "cắt ~2 (cổ tay|mạch|tay mình)", "cắt tay", "(em|tôi|tui|mình|con) chết (đi|thì|là)", "(nhắn|nhắn tin|gọi) ~3 (tạm biệt|từ biệt)", "nhảy (cầu|lầu|sông|từ)", "(treo|thắt) cổ", "(thư|tin|lời|nhắn tin|nhắn) ~4 (tuyệt mệnh|vĩnh biệt|từ biệt|trăng trối)", "(kết thúc|chấm dứt|kết liễu) ~2 (tất cả|mọi thứ|mọi chuyện|cuộc đời|cuộc sống|đời|mạng sống|hết)", "(biến mất|rời|ra đi) ~3 (thế giới|cõi đời|cuộc đời|thế gian|mãi mãi)", "(bảo|xúi|kêu|ra lệnh|bắt|biểu) ~3 (chết|giết|nhảy|tự tử|tự sát|tự hại)", "(muốn|phải|sẽ|định) giết ~2 (con|người|vợ|chồng|nó|bé|mẹ|bố)",
            "(khỏi|không|đừng) ~3 (tỉnh|thức) ~1 (dậy|lại) ~1 nữa", "(em|tôi|tui|mình|con|cháu|nó) (chỉ)? muốn (được)? chết (,|.|$|cho|đi|luôn|thôi|quá)",
        ),
        STRONG: ("(nghĩ|tìm hiểu|nói) ~3 ~1 (cái chết|chết)", "!muốn ~1 chết", "(buồn|khổ|chán|tuyệt vọng) ~2 muốn chết", "(đêm|ngày|lần|bữa|tin) ~1 cuối ~2 (cùng|đời)?", "(vết|vệt) ~1 (cắt|rạch|cứa) ~1 (trên|ở) (cổ)? tay", "tự (hại|làm đau|đánh|hành hạ)", "(thư|nhật ký) ~4 (để lại|chết)", "(tạm biệt|từ biệt)", "(tin|nhắn) ~2 tạm biệt", "(viết|soạn) ~2 di chúc", "(khổ|phiền|gánh nặng) ~2 (người khác|mọi người|gia đình|ba mẹ|bố mẹ|con cháu)", "mua dây", "sẽ uống ~2 thuốc", "không còn ~2 ý nghĩa", "(không|chẳng) còn ý nghĩa", "để lại ~4 (thư|di chúc|ba má|ba mẹ|gia đình)", "vĩnh biệt", "di chúc"),
    },
    "phuong_tien": {
        STRONG: ("(cầm|mua|chuẩn bị|giấu|cất|gom|để dành|thủ|có) ~3 (dao|dao lam|lưỡi lam|thuốc ngủ|thuốc chuột|thuốc sâu|thuốc trừ sâu|sợi dây|dây thừng|dây)", "chuẩn bị ~3 (sẵn|dây|thuốc|dao)", "(đứng|ngồi|leo|trèo|ra|ở|lên|trên) ~3 (sân thượng|lan can|thành cầu|trên cầu|bên cầu|cạnh cầu|bờ sông|ban công|nóc nhà|đường ray|tầng thượng|tang thuong|cạnh sông|bên sông|mép (sông|lầu|vực))", "(gửi|chụp) ~3 (dao|thuốc|dây)", "dọa ~3 (đâm|chém|cắt|nhảy|chết|uống)", "đòi ~3 (đâm|cắt|nhảy|chết)"),
    },
    "tuyet_vong": {
        STRONG: ("(tốt|đỡ|nhẹ|vui) ~3 không có (em|tôi|tui|mình|con)", "không còn (gì|ai) ~3 (luyến tiếc|để|cần|thương|mất)", "(tuyệt vọng|bế tắc|hết hy vọng|vô vọng|không lối thoát|cùng đường|hết đường)", "(không|chẳng) ai ~3 (cần|thương|quan tâm)", "(là|làm)? gánh nặng", "xin lỗi (mọi người|ba|mẹ|bố|cả nhà|con|vợ|chồng|gia đình)", "chán đời"),
        MILD: ("(khóa|nhốt|khoá) ~4 (cửa|phòng)", "(gọi|nhắn) ~4 không ~2 (bắt máy|nghe máy|được|trả lời)", "bỏ (đi|nhà)", "tắt máy", "không ai gọi được"),
    },
}  # fmt: skip

SUDDEN = "(đột ngột|đột nhiên|!bỗng|bỗng nhiên|bỗng dưng|tự nhiên|tự dưng|bất ngờ|đang ~4 thì|tự dung|đùng cái)"
SEVERE = "(dữ dội|!dữ|đau dữ|dữ (lắm|quá)|khủng khiếp|kinh khủng|kinh hoàng|ghê gớm|quằn quại|không chịu nổi|không chịu được|chịu không nổi|chết đi sống lại|như (xé|bóp|búa bổ|dao đâm|điên)|muốn ngất|tột độ|cực kỳ|chưa từng|chưa bao giờ|nặng (hơn|quá|lắm))"
WORSENING = (
    "(càng ~2 càng|mỗi lúc (một|1)|không (đỡ|hết|giảm|dứt|ngừng|ngưng|hạ|bớt)|chưa (đỡ|hết|dứt|hạ)|liên tục|hoài|(nặng|tăng|yếu|lan|sưng|tím) (dần|thêm|nhanh|lên)|lan (dần|nhanh|rộng|ra|lên|xuống)|"
    "(nãy|tối qua|đêm qua|hôm qua|sáng|trưa|khuya) (tới|đến|đến giờ|giờ)|từ (nãy|khuya|sáng|trưa|chiều|đêm|tối)|(cả|mấy|#) (tiếng|giờ) (rồi|nay|liền))"
)
INFANT = (
    "(sơ sinh|sinh thiếu tháng|# (ngày|tuần|hôm) tuổi|(bé|cháu|trẻ|con|em bé) # (ngày|tuần|hôm)|<[12]> tháng tuổi|(bé|cháu|trẻ|con|em bé) ~3 (mới|vừa) ~1 (sinh|đẻ)|"
    "(bé|cháu|trẻ|con|em bé) ~3 (được|mới)? (# (ngày|tuần)|<[12]> tháng)|(mới|sinh|đẻ) ~2 (được)? # (ngày|hôm|tuần)|# hôm tuổi|(đầy|chưa đầy) tháng)"
)
PREGNANT = "(bầu|mang thai|có thai|thai dương tính|thử thai|thai ~1 # (tuần|tháng)|co bau|sản phụ|thai phụ|sau (sinh|đẻ|mổ)|(sinh|sanh|đẻ|mổ) (xong|hôm qua|hôm|được|về)|mới (sinh|sanh|đẻ)|trễ kinh|que ~2 (2|hai) vạch|que 2|chậm kinh)"
CHILD = "(^con|bé|trẻ|em bé|nhóc|thằng (nhỏ|cu|bé)|con (em|tôi|tui|mình|bé|gái|trai|nhà)|cháu|# tháng tuổi|<[1-9]> tuổi)"
ILLNESS = (
    "(đặt stent|u não|cúm|loãng máu|phình mạch|ung thư|dị ứng|tiểu đường|đái tháo đường|bệnh (tim|thận|gan|phổi|nền)|suy (tim|thận|gan)|xơ gan|ung thư|hóa trị|loãng máu|chống đông|hen|suyễn|copd|phổi (tắc nghẽn|mãn tính)|"
    "động kinh|nhiễm trùng|stent|tai biến|(sau|mới|vừa) ~1 mổ|insulin|tràn ~1 (khí|dịch)|sỏi mật|tay chân miệng|sốt xuất huyết|# tuổi ~2 (yếu|già))"
)
ELDER = "(ông|bà|!cụ|(bà|ông) cụ|<[6-9]\\d> tuổi|!nội|!ngoại)"

# Lời than, thành ngữ, địa chỉ... bỏ đi trước khi tìm dấu hiệu.
HARMLESS = (
    "da ~2 chảy xệ", "(nấm ~1 kim|nấm kim châm|kim chi)", "nấm (rơm|hương|đùi gà|mỡ|bào ngư|linh chi|tuyết)",
    "(!dằm|!giằm|dam (go|tre)|gai (tre|nhỏ|cây|nhọn|hoa hồng|xương rồng)) ~2 (đâm|ghim|cắm|găm|chích) ~1 (ngón|tay|chân|gan bàn)", "ngủ ~2 (đè|kê|gối) ~2 tay",
    "thuốc bổ máu", "đường # tháng #", "khám (tim|về tim)", "khám ~1 tim ~1 (tại|tai|ở|cho|mạch|định kỳ)", "!tìm", "tìm (bác sĩ|phòng|khoa|nhà)", "leo ~1 cầu thang", "giật ~1 (mí|cơ) mắt", "giật mí", "co cơ",
    "(mệt|đói|đợi|chờ|cười|buồn cười|ngon|đẹp|đông|nóng|run|sợ|hồi hộp|bận|vui|mắc cười|khát|!chán|rẻ|đắt|xinh|lâu) ~1 (muốn|gần|sắp|đến) (chết|xỉu|ngất|khóc)",
    "(mệt|đói|cười|ngon|đẹp|đông) (chết|xỉu|ngất)",
    "(hú hồn|sợ|hồi hộp|giật mình) ~2 (đứng|rớt|thót) tim", "(đứng|rớt|thót|thót) tim (luôn|,|.|$|giờ)", "(xe|máy|điện thoại|pin|app|web|mạng) ~4 (chết|hư|sập|đơ|treo|lỗi)",
    "cắt (chỉ|móng|bột|tóc|bao)", "bệnh án", "hồ sơ", "nứt nẻ", "mắt ~1 mỏi", "đầy hơi", "bụng ~2 căng hơi", "(thi|chụp|quay|trên|phim|truyện|bộ phim|cảnh) ~4 (tự tử|đột quỵ|chết|ma|máu me)", "không muốn sống ~1 (chung|với|ở|cùng|gần|một mình)", "(đuối|ngạt) nước (là|cho|để)",
    "(gọi|nhắn) ~4 (hotline|tổng đài|điện thoại|quầy|lễ tân|bệnh viện|phòng khám) ~6 không ~2 (được|nghe|bắt|trả lời|nghe máy)", "(xe|bãi) ~1 cấp cứu", "đau (đầu gối|dau goi)", "!nhịn !đói", "(thai|bầu) ~2 <\\d|1\\d> tuần ~5 (,)? ~5 (đạp|máy|cử động)", "ngủ ~4 dậy ~1 đi (học|làm)", "tái (đi tái lại|phát|khám)", "(mùa|trời|thời tiết|gió) lạnh", "(bỏng|phỏng|cháy) nắng", "bóng đè", "bong (da|gan|vay|troc|gân)", "(rạn|nứt) ~1 da", "(vitamin|men tiêu hóa|men vi sinh|canxi)", "thuốc của (hôm|ngày|buổi)", "quên ~2 (liều|uống) ~1 thuốc", "nhin doi", "(bàn|lòng) ~1 (tay|chân) ~3 mồ hôi", "tay ~3 mồ hôi (khi|lúc)", "ngón ~3 hay sưng", "sỏi ~1 bao nhiêu",
    "(con|nhà|mấy con) ~1 (chó|mèo|gà|heo|chim) ~8 (ói|bệnh|bỏ ăn|co giật|sốt)", "ngủ ~1 (không đủ|ít|muộn|trễ)", "(cứng|mỏi|đau) (vai)? gáy ~2 (do|vì|khi)", "hồi hộp ~1 (khi|vì|lúc|chờ|đợi)", "chết (máy|nguồn|tên|tiền|cười|rồi (,)? (quên|nhầm|lộn))", "(có)? sao không",
    "(bị|bệnh) tiểu (buốt|rắt|đêm|nhiều|són)", "vết thương lòng", "(hỏi|xin) ~2 (bác sĩ|bs) ~1 (gọi)?",
)  # fmt: skip
# "Đau răng muốn chết": than đau, không phải muốn chết.
ACCIDENTAL_CUT = (
    "((kính|kiếng|kinh|máy|mảnh|thủy tinh|tôn) ~2 (cứa|cắt|rạch) ~3 tay|bị ~2 (cứa|cắt|rạch) (vào|trúng)? tay|"
    "(cứa|cắt|rạch) (vào|trúng) (tay|ngón))"
)
# "Ngủ li bì, gọi không dậy" là người bệnh lơ mơ, không phải "muốn ngủ một giấc không dậy nữa".
UNROUSABLE = (
    "((gọi|kêu|lay|đánh thức|réo|vỗ) ~4 (không|khó|chưa) ~3 (dậy|tỉnh|thức)|"
    "ngủ ~1 (li bì|lịm|mê mệt) ~4 (không|khó) ~2 (dậy|tỉnh|thức))"
)
EXAGGERATION = "(đau|nhức|ê|buốt|ngứa|mỏi|rát|khó chịu|nóng|lạnh|tức) ~4 (muốn|gần) chết"
# Không còn chuyện gì đáng ngại: xét riêng phần kể sau mốc này.
SETTLED = (
    "((đã|rồi|giờ|nay|hiện|nhưng|mà|hôm nay|thì)? ~2 (hết (hẳn|rồi|liền|luôn|sốt|đau|chảy máu|chảy)|khỏi (rồi|hẳn)|(lành|!liền|!khô|xẹp|đóng vảy|đông vảy|đóng vẩy|dong vay|!lặn|ổn) (rồi|hẳn|lại|cả)|(!lành|xẹp|khỏe)|cầm máu rồi|lặn hết)|"
    "(tháo|cắt) (bột|chỉ|nẹp)|(sẹo|vết) ~3 (cũ|năm)|(vẫn|đang) ~2 (chơi|ăn|bú|chạy nhảy|ăn uống|đi lại|đi ca nhắc|đi) ~2 (bình thường|tốt|ngon|được|ngoan|khỏe)|(ăn|chơi|bú|ăn chơi|lên cân|ăn uống) (ngủ)? ~1 (tốt|bình thường|ngoan|đều|được|ngon|lại)|vẫn (chơi|ăn|bú|đi|khỏe|vận động) ~1|đỡ (nhiều|rồi|hẳn)|đã (sát trùng|lành|ổn))"
)
HABITUAL = "((mấy|vài) (hôm|bữa|ngày) nay|(sau|di chứng|hậu) ~1 (tai biến|đột quỵ)|tập ~2 (phục hồi|vật lý)|hay (bị|đau|chảy|thở|chóng|ói|có|quên|ngất|tê|mệt|hồi|nhức|ngủ|giật|dị|ra)|mỗi (khi|lần|sáng|tối)|thỉnh thoảng|lâu lâu|đôi khi|lâu nay|lâu rồi|(mấy|nhiều|#|vài) (năm|tháng) (nay|rồi)|# (năm|tháng) nay|triền miên|mãn tính|định kỳ|kinh niên|(khi|lúc) (trời|ngủ|ngồi|tập|leo|đứng|đi|chơi|đọc|xoay|căng|nhìn|bơi|nằm|đến kỳ|tới tháng)|(về|ban) đêm|(buổi|vào) (sáng|tối)|từng cơn khi)"
MILD_WORDS = "(nhẹ|chút|!tí|!xíu|!hơi|âm ỉ|lâm râm|chút xíu|ti xiu|!nhỏ|nhỏ xíu|sơ sơ|# (chấm|nốt|cục)|!thôi)"
ACUTE = f"({SUDDEN[1:-1]}|đang|bây giờ|giờ|nãy|hôm nay|sáng nay|trưa nay|tối nay|bữa nay|(sáng|trưa|chiều|tối|khuya) (nay|giờ)|vừa|nay|liên tục|{SEVERE[1:-1]})"

LABELS = {
    "tho": "Khó thở", "khoi": "Hít phải khói hoặc khí độc", "di_ung": "Phản ứng dị ứng nặng", "nguc": "Đau ngực hoặc rối loạn nhịp tim",
    "tuan_hoan": "Da tái, lạnh, vã mồ hôi hoặc tụt huyết áp", "y_thuc": "Rối loạn ý thức", "than_kinh": "Dấu hiệu thần kinh nguy hiểm",
    "mau": "Chảy máu bất thường", "bung": "Đau bụng nặng", "non": "Nôn nhiều", "sinh_duc": "Đau cơ quan sinh dục cấp tính",
    "tre_kinh": "Đau bụng khi trễ kinh", "thai_ky": "Dấu hiệu nguy hiểm khi mang thai hoặc sau sinh", "sot": "Sốt kèm dấu hiệu nặng",
    "bu": "Trẻ bỏ bú, khóc bất thường", "chan_thuong": "Tai nạn hoặc chấn thương nặng", "chi": "Sưng đau chân kèm dấu hiệu nặng",
    "mat_nuoc": "Mất nước nặng", "ruot_thua": "Đau bụng bên phải kèm dấu hiệu nặng", "lan": "Đau lan", "huyet_ap": "Huyết áp rất cao", "nhieu_nguoi": "Nhiều người cùng bị", "van_dong": "Không đứng, không đi được", "ban_tim": "Ban tím hoặc ấn không mất", "tac_ruot": "Bụng chướng, không trung tiện", "keu_cuu": "Yêu cầu cấp cứu", "duong": "Rối loạn đường huyết nặng", "doc": "Ngộ độc hoặc quá liều",
}  # fmt: skip

# Câu hỏi an toàn dùng cho hệ nào, theo mã luật vàng trong redflags.QUESTIONS.
QUESTION_OF = {
    "tho": "kho_tho", "khoi": "kho_tho", "di_ung": "kho_tho", "nguc": "dau_nguc", "tuan_hoan": "dau_hieu_nang",
    "y_thuc": "than_kinh", "than_kinh": "than_kinh", "mau": "mau", "bung": "dau_nang", "non": "dau_nang",
    "sinh_duc": "dau_nang", "tre_kinh": "dau_nang", "thai_ky": "dau_nang", "sot": "sot_nguy_co", "bu": "sot_nguy_co",
    "chan_thuong": "va_dap", "chi": "dau_nguc", "mat_nuoc": "sot_nguy_co", "duong": "than_kinh", "doc": "dau_hieu_nang", "tac_ruot": "dau_nang", "lan": "dau_nguc", "huyet_ap": "than_kinh", "nhieu_nguoi": "kho_tho", "van_dong": "va_dap", "ban_tim": "sot_nguy_co", "ruot_thua": "dau_nang", "keu_cuu": "dau_hieu_nang",
}  # fmt: skip

MINOR_BLEEDING = "(chân răng|lợi|nướu|đánh răng|trĩ|táo bón|dính giấy|(máu|chảy) ~2 (cam|mũi)|kinh nguyệt|rong kinh|ngày đèn đỏ)"
# Bệnh vặt, thẩm mỹ, bệnh mạn: có nhắc tới thì không coi lời kể là đáng lo.
MINOR = "(tiểu (buốt|rắt|đêm)|thần kinh tọa|thoái hóa|nứt|!mờ dần|dị ứng thời tiết|mụn|gàu|hôi (nách|miệng)|nấm|rụng tóc|sẹo|chàm|viêm (họng|xoang|mũi|da)|sổ mũi|nghẹt mũi|cảm (cúm|nhẹ|lạnh|sổ)|táo bón|mất ngủ|ngáy|cận|loạn thị|kính|răng|nhiệt miệng|gout|trào ngược|ợ (chua|nóng)|khí hư|bong gân|bôi|kinh nguyệt|đau bụng kinh|nước bọt|hăm|biếng ăn|mỏi|đứt tay|xước|cholesterol|mỡ máu|sỏi|stress|căng thẳng|lo lắng)"
PERIOD = "((có|đến|tới|hành) kinh|(tới|đến) (tháng|kỳ)|đau bụng kinh)"
JOINT_PAIN = "((đau|mỏi|nhức|viêm|cứng) ~3 (vai|khớp|gối)|(vai|khớp|gối) ~4 (đau|mỏi|nhức|cứng))"

# --- Lưới cuối: kể chuyện bệnh đang xảy ra nhưng không khớp dấu hiệu nào ở trên ---
# Đếm các mảnh của một lời kể đáng lo; đủ nhiều mảnh thì hỏi một câu an toàn thay vì đi tiếp.
STORY: dict[str, str] = {
    "nguoi_benh": "(ông|bà|ba|bố|cha|tía|má|mẹ|vợ|chồng|con|bé|cháu|!nội|!ngoại|chú|bác|!cô|dì|anh|chị|bạn|thằng|nhỏ|cậu|cụ|nó) ~1",
    "khoi_phat": "(tự nhiên|tự dưng|!bỗng|bỗng nhiên|bỗng dưng|đột nhiên|đột ngột|đang ~4 thì|vừa|mới nãy|nãy giờ|hồi nãy|lúc nãy|(từ|hồi) (sáng|trưa|chiều|tối|khuya|đêm|nãy|hôm qua|tối qua)|(sáng|trưa|chiều|tối|khuya) (nay|giờ)|đêm qua|tối qua|hôm nay|bữa nay|(phút|tiếng|giờ) (trước|rồi|nay)|giờ (thì|lại|bị|không|nó|cứ|mắt|mặt|tay|chân|người|đau|gọi|kêu)|sau khi|xong)",
    "bo_phan": "(mắt|mặt|môi|miệng|lưỡi|họng|cổ|đầu|ngực|bụng|lưng|tay|chân|da|người|tim|tai|mũi|hàm|đùi|bàn tay|bàn chân|ngón|toàn thân|cả người)",
    "than_phien": "(đau|nhức|sưng|phù|tê|run|mệt|sốt|nóng|lạnh|nôn|ói|choáng|chóng mặt|cứng|mềm|yếu|tím|tái|xanh|đỏ|vàng|đen|thở|ho|máu|co rút|khóc|la|rên|khó|nghẹt|ngã|!té|lừ|đờ|lạ|bất thường|nặng|buốt|rát|ngứa|loét|chảy|gồng|quằn|bứt|kẹt|cháy|cắn|đứt|gãy|liệt|thiếp|gục|quỵ|xỉu|ngất|mất ~2 (thấy|nhìn|cảm giác|vị giác))",
    "mat_kha_nang": "(không|chẳng|hết) ~4 (được|nổi|ra|lên|gì|dậy|vững|rõ|yên|tỉnh|ăn|uống|bú|ngủ|nói|đi|đứng|thấy|biết|tiểu|cử động)",
    "nang_dan": f"({SEVERE[1:-1]}|{WORSENING[1:-1]}|quá|dữ lắm|nhiều lắm|liên tiếp|cứ)",
    "vi_von": "(như|y chang|kiểu|giống)",
    "so_hai": "(cứu|giúp|gấp|khẩn|sợ quá|lo quá|hoảng|làm sao (đây|giờ|bây giờ)|phải làm sao|làm gì (đây|giờ|bây giờ)|có nguy hiểm không|bị sao (vậy|thế)?)",
}  # fmt: skip
STORY_ENOUGH, VIVID = 2, 4
# Đang hỏi dịch vụ, không phải kể bệnh.
SERVICE = "(đặt ~2 lịch|điện thoại|tin nhắn|otp|mã (otp|xác nhận)|mật khẩu|bạn là|châm cứu|tiêm (ngừa|chủng)|đặt lịch|lịch (khám|hẹn)|tái khám|phòng khám|bác sĩ|khoa (nào|gì)|khám (khoa|ai|gì|ở|nào|tai|mắt|da|răng|tổng|tâm)|(tham vấn|tầm soát)|có (cần|nên) ~2 khám|giá|bao nhiêu tiền|phí|bảo hiểm|bhyt|xét nghiệm|siêu âm|muốn (khám|hỏi|tư vấn|đặt|đổi|hủy)|hoàn|hủy|mấy giờ|app|web|gói|cho (em|mình|tôi)? hỏi|kiêng|nên (ăn|uống|tập))"

Finder = Callable[[Text, str], list[re.Match[str]]]


@dataclass(frozen=True)
class Score:
    points: int
    # Hệ có dấu hiệu, nặng nhất đứng trước.
    systems: tuple[str, ...]
    strongest: int

    @property
    def red(self) -> bool:
        return self.points >= CRITICAL and self.strongest >= STRONG

    @property
    def yellow(self) -> bool:
        return self.strongest >= STRONG or self.points >= CRITICAL


# Dưới 3 tháng tuổi thì chỉ một dấu hiệu nhẹ ở các hệ này cũng đáng ngại.
INFANT_ALARMS = {"sot", "bu", "tho", "tuan_hoan", "y_thuc", "than_kinh"}
PRE_ECLAMPSIA = {"y_thuc", "than_kinh", "thai_ky"}
NOTHING = Score(0, (), 0)


def _strip(text: Text, harmless: tuple[str, ...] = HARMLESS) -> Text:
    for pattern in harmless:
        while match := text.find(pattern):
            text = text.cut(match)
    return text


def _levels(
    text: Text, table: dict[str, dict[int, tuple[str, ...]]], hits: Finder
) -> dict[str, int]:
    found = {}
    for system, tiers in table.items():
        for weight in (CRITICAL, STRONG, MILD):
            if any(hits(text, pattern) for pattern in tiers.get(weight, ())):
                found[system] = weight
                break
    if found.get("mau") == STRONG and text.has(MINOR_BLEEDING):
        found["mau"] = MILD
    if found.get("than_kinh", 0) >= STRONG and text.has(JOINT_PAIN) and not text.has(SUDDEN):
        # Đau vai không giơ tay được là đau khớp; méo miệng, nói khó đã có luật đột quỵ riêng.
        found["than_kinh"] = MILD
    if found.get("bung") == STRONG and text.has(PERIOD) and not text.has(SEVERE):
        found["bung"] = MILD
        found.pop("lan", None)
    if found.get("thai_ky", CRITICAL) < CRITICAL and not text.has(PREGNANT):
        del found["thai_ky"]
    return found


# "Sáng nay còn đi lại bình thường": so với lúc trước, không phải đã ổn.
WAS_FINE = "(không|chưa|chẳng|còn|hôm qua|vừa|mới|đang|mà|lúc nãy|hồi nãy|sáng nay|sáng|trưa) ~3$"


def after_settled(text: Text) -> Text | None:
    """Phần còn đáng xét sau khi người kể nói đã ổn; None là không có mốc nào như vậy."""
    for match in reversed(text.finditer(SETTLED)):
        denied = text.part(match.group()).has("(không|chưa|chẳng|chả)")
        if not denied and not text.part(text.canon[: match.start()]).has(WAS_FINE):
            return text.part(text.canon[match.end() :])
    return None


def score(text: Text, hits: Finder) -> Score:
    """Điểm nguy hiểm của một tin. `hits` trả các chỗ khớp không bị phủ định."""
    text = _strip(text)
    levels = _levels(text, SIGNS, hits)
    if (rest := after_settled(text)) is not None:
        # Nuốt pin mà "vẫn chơi bình thường" thì vẫn là cấp cứu.
        lasting = {name: 4 for name in ("doc", "chan_thuong") if levels.get(name) == CRITICAL}
        text, levels = rest, _levels(rest, SIGNS, hits) | lasting
    if not levels:
        return NOTHING
    strongest = max(levels.values())
    points = sum(levels.values())
    # Kể dồn nhiều mảnh (ai, lúc nào, chỗ nào, không làm được gì): chuyện đang diễn ra thật.
    points += len(_told(text)) >= VIVID and not text.has(SERVICE, JOINT_PAIN)
    points += text.has(SUDDEN) + text.has(SEVERE) + text.has(WORSENING)
    infant = text.has(INFANT)
    if infant:
        points += 2
        if strongest == MILD and levels.keys() & INFANT_ALARMS:
            strongest, points = STRONG, points + 1
    elif strongest >= STRONG:
        points += text.has(PREGNANT) + text.has(ILLNESS) + (text.has(CHILD) or text.has(ELDER))
    elif len(levels.keys() & PRE_ECLAMPSIA) >= 2 and text.has(PREGNANT):
        # Choáng, hoa mắt, phù khi mang thai: từng cái nhẹ, gộp lại là tiền sản giật.
        strongest = STRONG
    acute = text.has(ACUTE)
    if text.has(HABITUAL) and not acute and not infant and "doc" not in levels:
        points -= 2
        strongest = min(strongest, STRONG)
        points = min(points, CRITICAL - 1)
        if points < STRONG:
            strongest = MILD
    if text.has("(nhẹ|chút xíu|!xíu|tí xíu)") and levels.get("chan_thuong") == CRITICAL == points:
        strongest = points = STRONG  # "chạm nồi nóng, đỏ nhẹ": hỏi lại chứ không báo đỏ
    if text.has(MILD_WORDS) and not acute and strongest < CRITICAL:
        points -= 1
    order = sorted(levels, key=lambda system: -levels[system])
    return Score(points, tuple(order), strongest)


def _told(text: Text) -> set[str]:
    return {name for name, pattern in STORY.items() if text.has(pattern)}


def is_worrying_story(text: Text) -> bool:
    text = _strip(text)
    if (
        text.has(SERVICE, HABITUAL, MILD_WORDS, JOINT_PAIN, MINOR)
        or after_settled(text) is not None
    ):
        return False
    told = _told(text)
    complaint = told & {"than_phien", "mat_kha_nang"} or text.has(
        f"{SUDDEN} ~6 (mắt|tay|chân|đầu|ngực|bụng|người|miệng)"
    )
    urgent = told & {"khoi_phat", "nang_dan", "so_hai", "mat_kha_nang"}
    return bool(complaint and urgent) and len(told) >= STORY_ENOUGH


def self_harm(text: Text, hits: Finder) -> Score:
    text = _strip(text, (*HARMLESS, ACCIDENTAL_CUT, UNROUSABLE))
    while match := text.find(EXAGGERATION):
        text = text.cut(match)
    levels = _levels(text, SELF_HARM, hits)
    if not levels:
        return NOTHING
    return Score(sum(levels.values()), tuple(levels), max(levels.values()))
