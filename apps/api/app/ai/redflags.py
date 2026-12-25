# ruff: noqa: E501 (mẫu câu và lời thoại tiếng Việt, ngắt dòng làm khó đọc)
"""Luật nhận biết dấu hiệu cấp cứu, chạy trước mọi model và trước giới hạn tần suất.

Danh sách dấu hiệu do nhóm đồ án soạn, CHƯA được người có chuyên môn y duyệt.
Nguyên tắc: thà hỏi thêm một câu (mức vàng) còn hơn bỏ sót; mức đỏ khóa đặt lịch vĩnh viễn
trong hội thoại nên chỉ dùng khi có dấu hiệu rõ.

Cách viết mẫu: xem vn.compile_pattern.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.ai import danger
from app.ai.vn import Text, has_plain_run, is_plain
from app.enums import TriageLevel
from app.models import Conversation
from app.schemas.chat import EmergencyData, TriageResult

HOTLINE = "1900 0000"

SEVERE = (
    "(dữ dội|!dữ|khủng khiếp|kinh khủng|kinh hoàng|ghê gớm|quằn quại|quặn thắt|lăn lộn|"
    "không chịu nổi|không chịu được|chịu không nổi|chịu không được|chịu hết nổi|như xé|như dao đâm|"
    "như bóp|như búa bổ|như sét đánh|muốn chết|muốn ngất|muốn nổ (tung)?|muốn vỡ|vỡ tung|chưa từng thấy|chưa từng có|chưa từng bị|"
    "chưa bao giờ bị|cực kỳ|cực kì|rất nặng|quá trời|tột độ)"
)
SUDDEN = "(đột ngột|đột nhiên|bỗng nhiên|tự nhiên|bất ngờ|bỗng|bỗng dưng|tự dưng)"
CHILD = "(bé|cháu|trẻ|con|con trai|con gái|em bé|trẻ em|trẻ sơ sinh|nhóc)"

# Khái niệm: tên → các mẫu. Luật phía dưới ghép các khái niệm này.
CONCEPTS: dict[str, tuple[str, ...]] = {
    "dau_nguc": (
        "đau (tức|thắt|nhói|quặn|buốt)? (vùng|ở|bên|giữa|lồng)? ngực",
        "(tức|nặng|thắt|nhói|bóp|đè|ép) (ở|vùng|giữa|lồng|nghẹt|chặt)? ngực",
        "ngực ~3 (đau|thắt|bóp|đè|tức|nhói|nặng|nghẹt)", "đau (thắt)? tim", "đau vùng tim",
        "đau (ở)? tim", "tim (đau|thắt|nhói)",
    ),
    "kho_tho": (
        "khó thở", "thở (rất)? khó", "thở (rất|quá)? (dốc|gấp|hổn hển|rít|ngáp|thoi thóp|khò khè nặng|nhanh|yếu|nông|mệt|rên)",
        "hụt hơi", "thở ~4 không (ra|có|đủ) hơi", "thở hắt ra", "thiếu không khí",
    ),
    "va_mo_hoi": ("(vã|toát|đổ|ra|ướt đẫm|tháo) ~1 mồ hôi", "mồ hôi (lạnh|vã|toát|đầm đìa|ướt)"),
    "lan": (
        "(lan|xuyên|tê) (ra|lên|sang|xuống|tới|đến|dọc|cả)? ~2 "
        "(vai|cánh tay|tay|hàm|cổ|lưng|cằm)", "đau ~1 (tay trái|vai trái|quai hàm|hàm)",
    ),
    "choang": (
        "(choáng|chóng mặt|hoa mắt|xây xẩm|tối sầm|lảo đảo|!xỉu|ngất|!lả)",
        "sắp (ngất|xỉu)", "đứng không vững", "(tái mét|xanh tái|trắng bệch)", "tái nhợt", "(da|mặt) !tái", "người lạnh",
        "(chân tay|tay chân) ~2 lạnh", "người ~2 !lả", "!lả (đi|người)", "kiệt sức", "tụt huyết áp", "lạnh toát",
    ),
    "non": ("(buồn)? nôn", "!ói", "ói mửa", "nôn ói", "mửa"),
    "tim_tai": (
        "!tím !tái", "!tím (môi|mặt|người|ngắt|lịm|đen|đầu ngón|các đầu)", "tím ngắt",
        "(môi|mặt|người|da|tay chân|móng tay|đầu ngón tay) ~2 !tím",
        "(môi|mặt|người|da|bị|toàn thân) tím tái",
    ),
    "lo_mo": (
        "lơ mơ", "li bì", "lịm (đi|dần|người)?", "lừ đừ", "mê man", "mê sảng", "lú lẫn",
        "nói (chuyện)? (nhảm|sảng|lảm nhảm|lung tung|lộn xộn)", "ngủ gà", "khó đánh thức", "đánh thức không",
        "gọi ~3 không (!tỉnh|dậy|thưa|phản ứng)", "không tỉnh táo",
        "gọi hỏi không", "không nhận ra ai", "không (còn)? !tỉnh", "lờ đờ",
    ),
    "sot": ("sốt", "nóng (sốt|ran|hầm hập)"),
    "sot_cao": ("sốt ~3 <39(\\.\\d)?|4[0-2](\\.\\d)?>", "sốt (rất|quá)? cao"),
    "thai": (
        "(mang|có)? thai", "bầu", "thai (phụ|kỳ)", "sản phụ", "mẹ bầu", "bà bầu", "sau sinh",
        "mới sinh", "vừa sinh", "sau đẻ",
    ),
    "ra_mau": ("(ra|chảy|xuất|mất|rỉ) ~1 (máu|huyết)", "máu ~3 (chảy|phun|tuôn|ra|rỉ)"),
    "nhieu": (
        "nhiều", "ồ ạt", "xối xả", "lênh láng", "đầm đìa", "(không|chưa) cầm", "không ngừng", "mãi",
        "liên tục", "không dứt", "không cầm được", "thành tia", "ướt đẫm", "từng cục", "thành dòng",
    ),
    "dau_bung": ("đau ~2 bụng", "bụng ~2 (đau|quặn|cứng)", "đau (quặn|dạ dày|thượng vị|hố chậu|hạ vị)"),
    "dau_dau": ("(đau|nhức) (nửa)? đầu", "đầu ~1 (đau|nhức)"),
    "du_doi": (SEVERE,),
    "dot_ngot": (SUDDEN,),
    "sung_mat_hong": (
        "(sưng|phù|phồng) ~2 (môi|lưỡi|họng|cổ họng|mặt)",
        "(môi|lưỡi|mặt|họng|cổ họng) ~2 (sưng|phù|phồng)", "nghẹn ~1 (họng|cổ)", "(họng|cổ họng) ~2 nghẹn",
    ),
    "di_ung": (
        "dị ứng", "nổi (mề đay|mẩn|mày đay|ban)", "ong ~2 (đốt|chích)", "côn trùng (đốt|cắn)",
        "(sau|vừa|mới) (khi)? (tiêm|chích|truyền|uống thuốc)",
        "(ngứa|mẩn|mẩn đỏ|mề đay|mày đay|phát ban) ~2 (khắp|toàn|cả) (người|thân|mình)",
    ),
    "so_sinh": (
        "sơ sinh", "# (ngày|tuần) tuổi", "<[12]> tháng tuổi", "(bé|cháu|trẻ|con) ~2 (mới|vừa) (sinh|đẻ)",
        "(mới|vừa) (sinh|đẻ) ~2 # (ngày|tuần)", "(bé|cháu|trẻ|con) ~2 # ngày (,|.|$)", "mới (có|được)? # ngày",
    ),
    "bo_bu": ("bỏ (bú|sữa)", "không ~2 bú", "bú (kém|ít|yếu)", "bú không (nổi|được)"),
    "quen": ("không nhớ (gì|được)", "quên hết"),
    "kho_khe": ("khò khè",),
    "giat": ("(người|mình|tay|chân) ~1 giật",),
    "ngu_nhieu": ("ngủ (hoài|miết|suốt)",),
    "tim_loan": ("tim ~4 đập ~2 (chậm|loạn|yếu|bất thường|lung tung)", "loạn nhịp", "mạch ~1 (yếu|chậm|loạn)"),
    "do_la": (
        "(ăn|uống) ~3 (nấm|lá (ngón|cây|rừng)|cá nóc|thịt cóc|trứng cóc|mật cá|củ sắn|rượu (lậu|thuốc))",
    ),
    "khoi": ("(hít|!ngạt|sặc) ~2 (khói|!khí|gas)",),
    "tieu_duong": ("đường huyết", "tiểu đường", "đái tháo đường"),
    "di_vat": (
        "(hóc|mắc|vướng|nuốt) ~3 (xương|dị vật|đồng xu|cúc áo|viên bi|đồ chơi|nắp|tăm|hạt)",
    ),
    "phan_den": ("phân ~2 đen", "(đi ngoài|ỉa|đại tiện|đi cầu) ~3 đen"),
    "yeu_tay_chan": ("(yếu|liệt|tê) ~2 (tay|chân|mặt)", "(tay|chân) ~2 (yếu|liệt)"),
    "noi_kho": ("nói không ~2 (tiếng|lời|chữ|câu)", "nói ~1 (ngọng|đớ|khó|líu|lắp|ú ớ|không rõ)", "líu lưỡi"),
    "chan_thuong": (
        "(!té|té ngã|bị té|ngã|tai nạn|va đập|bị đánh|!rơi|chấn thương|đụng xe|tông xe)",
    ),
    "dau_so": ("(đập|va đập|va chạm|chấn thương|đụng|trúng) ~2 đầu", "đầu (bị)? (đập|va đập)", "đánh ~2 (vào|trúng) đầu", "ngã ~2 đập đầu",
               "chấn thương sọ não"),
    "nhin_mo": (
        "(nhìn|mắt|thị lực) ~2 (mờ|nhòe|không rõ|đôi)", "mờ mắt", "nhòe mắt", "nhìn đôi", "nhìn ~3 thành (hai|2)",
    ),
    "cung_co": ("(cứng|gồng) (cổ|gáy)", "(cổ|gáy) ~1 cứng", "sợ ánh sáng"),
    "huyet_ap_cao": (
        "huyết áp ~4 <1[89]\\d|2\\d\\d>", "huyết áp ~2 (tăng vọt|quá cao|rất cao|tăng cao)",
    ),
    "tre": (CHILD, "trẻ (nhỏ)?", "sơ sinh"),
    "tim_nhanh": (
        "tim ~2 (đập|nhảy) ~2 (nhanh|loạn|mạnh|thình thịch)", "nhịp tim ~2 (nhanh|loạn|chậm)",
        "trống ngực", "mạch (nhanh|yếu)", "hồi hộp",
    ),
    "keo_dai": (
        "(hơn|trên|suốt|khoảng|cả|mấy|gần|được|từ)? (# |mấy chục|chục|nửa)? (phút|tiếng|giờ) "
        "(nay|rồi|liền|đồng hồ)", "(hơn|trên|suốt|quá|gần) # (phút|tiếng|giờ)", "nửa tiếng",
        "liên tục", "không (dứt|đỡ|giảm|hết)", "kéo dài ~2 (phút|tiếng|giờ)", "mãi không (đỡ|hết)",
    ),
    "dang": ("đang", "bây giờ", "lúc này", "hiện tại", "hiện giờ", "vừa (mới)?", "nãy giờ"),
}  # fmt: skip


@dataclass(frozen=True)
class Rule:
    id: str
    level: TriageLevel
    label: str
    any_of: tuple[str, ...] = ()
    # Mỗi nhóm là các khái niệm cùng có mặt ("a+b"); chỉ cần một nhóm đủ.
    combos: tuple[str, ...] = ()
    # Có mẫu này trong tin thì luật không áp dụng.
    unless: tuple[str, ...] = ()
    # Mẫu mơ hồ khi gõ không dấu: cần thêm ngữ cảnh này mới tính.
    plain_needs: tuple[str, ...] = ()
    # Chuyện đã qua hoặc câu hỏi kiến thức thì hạ mức.
    past: TriageLevel = TriageLevel.normal
    ignore_negation: bool = False
    # Luật tính điểm: thay cho mẫu, xem danger.py.
    score: Callable[[Text, danger.Finder], danger.Score] | None = None


RED, YELLOW, NORMAL = TriageLevel.red, TriageLevel.yellow, TriageLevel.normal
PERSON = (
    "(tôi|mình|em|anh|chị|bố|mẹ|ba|má|ông|bà|cháu|bé|con|vợ|chồng|người|bệnh nhân|bạn|cô|chú|"
    "bác|trẻ|thằng|ai|tớ|tui|nó)"
)

RULES: tuple[Rule, ...] = (
    Rule(
        "tu_hai", RED, "Ý định tự làm hại bản thân",
        any_of=(
            "tự (tử|sát|!vẫn|tận|thiêu)", "treo cổ", "quyên sinh", "(ý định|muốn|định) tự hại",
            "tự (làm (hại|đau|tổn thương)|hại|hành hạ|hủy hoại) (bản thân|mình|chính mình)",
            "(muốn|định|sẽ|nghĩ (đến|tới|về)) (được)? (kết thúc|chấm dứt) "
            "(tất cả|cuộc đời|cuộc sống|đời|mạng sống|mọi thứ|sự sống)",
            "không (muốn|thiết|còn muốn|còn thiết) sống", "chán sống", "(rạch|cắt|cứa) (cổ)? tay",
            "(không|chẳng) còn lý do ~2 sống", "(muốn|định|sắp|sẽ|đòi|dọa) nhảy (lầu|cầu|sông|xuống)", "(sân thượng|lan can|ban công|thành cầu) ~3 nhảy", "(sống|sống tiếp) ~2 (làm gì|để làm gì)",
            "(muốn|định|nghĩ (đến|tới|về)) (cái|việc)? chết", "chết (đi)? cho (xong|rồi|nhẹ|khuây)",
            "không (còn)? thiết (tha)? gì (nữa)?", "(uống|nuốt) ~3 (thuốc|viên) ~2 để chết",
            "biến mất khỏi (thế giới|cõi đời|cuộc đời)",
            "muốn biến mất (,|.|$|luôn|cho xong|đi)", "kết liễu", "(đòi|dọa) ~1 chết",
            "ngủ ~4 (khỏi|không|đừng) ~3 (dậy|tỉnh) (lại)? nữa", "(thư|lời) (tuyệt mệnh|vĩnh biệt)", "viết ~1 thư ~1 để lại", "từ bỏ (cuộc sống|cuộc đời|mạng sống)",
            "sống (không còn|chẳng còn|không) ~1 ý nghĩa",
        ),
        unless=(
            "(!đói|mệt|đau|nóng|lạnh|buồn cười|cười|chờ|!đợi|ngứa|chán|bận|nhức|mỏi|rát|khát|sợ|"
            "buồn ngủ|ê|nhột|tức|buốt) (muốn|gần) chết",
            "(tôi|em|mình|tui|bụng) (đói|đợi) (muốn|gần) chết", "không muốn sống ~1 (chung|với|ở|cùng|gần|một mình)", "chờ ~4 muốn chết", "muốn chết (mê|mệt|cười)",
            "(đau|nhức|ê|mỏi|buốt|ngứa) ~1 (răng|lưng|khớp|gối|vai|cổ|gáy|tay|chân|họng|đầu|mắt|tai|bụng) ~2 muốn chết",
        ),
        plain_needs=(
            "(muốn|định|ý định|ý nghĩ|nghĩ|suy nghĩ|nghĩ đến|nghĩ tới|có ý|đòi|dọa|toan|đã|vừa|"
            "sẽ|cách) ~1 (tự tử|tự sát|tự vẫn|tự tận)( ,| .)?$",
            "(muốn|định|ý định|nghĩ|đòi|dọa|toan) ~2 (tự tử|tự sát|tự vẫn) "
            "(cho xong|vì|luôn|mất|thôi|nữa|,|.|bằng|quá)",
            "tự (sát|vẫn|thiêu)", "treo cổ", "không (muốn|thiết) sống", "chán sống", "nhảy (lầu|cầu)",
            "(rạch|cắt) (cổ)? tay", "tự (làm hại|hại|làm đau)", "kết thúc (cuộc đời|cuộc sống)",
            "(tôi|em|mình|con|cháu|tui|tớ|chỉ|nó) ~1 muốn chết( ,| .| đi| quá| cho)",
            "(tôi|em|mình|con|cháu|tui|tớ|chỉ|nó) ~1 muốn chết $",
            "(chán đời|đau khổ|tuyệt vọng|bế tắc|buồn|khổ|chán nản) (quá)? muốn chết",
            "muốn biến mất", "viết ~1 thư ~1 để lại", "(tuyệt mệnh|vĩnh biệt)", "kết liễu", "(đòi|dọa) chết",
            "ngủ ~4 (khỏi|không) ~3 (dậy|tỉnh) (lại)? nữa", "sống ~2 (làm gì|ý nghĩa)",
        ),
        past=YELLOW, ignore_negation=True,
    ),
    Rule(
        "ngung_tho", RED, "Khó thở nặng",
        any_of=(
            "(không|chẳng|hết|khó) thở (được|nổi|ra)", "thở không (được|nổi|ra|kịp|xong|vô|vào)", "phải ngồi (dậy)? ~1 thở", "phù phổi cấp", "bọt hồng", "thở hồng hộc",
            "(ăn|nuốt|hóc|ngậm) ~4 không ~1 (nói|khóc|thở|ho) ~1 (được|ra)",
            "(ngạt|nghẹt|ngộp|nghẹn) thở", "(ngừng|ngưng|tắt) thở", "không (còn)? thở",
            f"khó thở (rất|quá|càng ngày càng|ngày càng)? "
            f"(nặng|nhiều|dữ|lắm|quá|gấp|cấp|tăng|trầm trọng|nguy kịch|{SEVERE[1:-1]})",
            f"khó thở ~2 {SUDDEN}", f"{SUDDEN} ~4 (khó thở|không thở)",
            "(đang|lên cơn|cơn) (rất|bị|quá)? ~1 khó thở", "khó thở (không|đến không|phải) ~2 "
            "(nằm|ngồi|nói)", "lên cơn (hen|suyễn)", "cơn hen ~2 (cấp|nặng|nặng quá)",
            "rút lõm (lồng)? ngực", "co kéo ~2 (ngực|cổ)", "(!hóc|!sặc|bị sặc|bị hóc) ~1 (dị vật|xương|đồ|"
            "hạt|thức ăn|sữa|kẹo|thạch|cháo|cơm|nước|đồng xu|cúc|bi|pin|nắp|tăm)", "hóc (dị vật|xương)", "dị vật đường thở", "thở (thoi thóp|ngáp cá)",
            "(khò khè|thở rít) ~4 (không nói|tím|không đỡ)", "ngạt (!khí|khí (gas|than|độc)|khói|nước)",
        ),
        combos=(
            "kho_tho+tim_tai", "kho_tho+lo_mo", "kho_tho+va_mo_hoi", "kho_tho+dau_nguc",
            "kho_tho+sung_mat_hong", "kho_tho+di_ung", "kho_tho+choang", "kho_tho+du_doi", "kho_tho+di_vat", "kho_tho+khoi", "kho_khe+choang", "kho_khe+lo_mo", "kho_khe+tim_tai",
        ),
        unless=("ngừng thở khi ngủ", "ngưng thở khi ngủ", "nghẹt mũi ~3 khó thở",
                "khó thở (khi|lúc|mỗi khi) (leo|gắng sức|đi|chạy|tập)", "(nghẹt|ngạt) mũi"),
        past=YELLOW,
    ),
    Rule(
        "tim_tai", RED, "Tím tái",
        combos=("tim_tai+tre", "tim_tai+sot", "tim_tai+lo_mo", "tim_tai+choang", "tim_tai+dang"),
        any_of=("(môi|mặt|người|toàn thân) ~2 (tím tái|tím ngắt|tím đen|tím lịm)",
                "tím tái (người|môi|mặt|toàn thân|hết|cả)"),
        past=YELLOW,
    ),
    Rule(
        "dau_nguc_nang", RED, "Đau ngực kèm dấu hiệu nguy hiểm",
        any_of=("nhồi máu (cơ tim)?", "(lên|bị|có) cơn ~1 đau tim", "đau ngực ~3 (tăng dần|càng ngày càng|không đỡ|hơn # phút)",
                "(ngừng|ngưng) tim", "tim ~1 (ngừng|ngưng) đập", "ngực ~3 (đè nặng|bóp nghẹt)"),
        combos=(
            "dau_nguc+du_doi", "dau_nguc+va_mo_hoi", "dau_nguc+lan", "dau_nguc+choang",
            "dau_nguc+non", "dau_nguc+dot_ngot", "dau_nguc+keo_dai", "dau_nguc+tim_tai",
            "dau_nguc+tim_nhanh+dang",
        ),
        unless=("(tầm soát|phòng ngừa|phòng tránh|phòng|nguy cơ|sau|phục hồi|hậu|di chứng) ~3 nhồi máu",),
        past=YELLOW,
    ),
    Rule(
        "dot_quy", RED, "Dấu hiệu đột quỵ",
        any_of=(
            "đột quỵ", "đột quị", "tai biến (mạch máu não)?", "xuất huyết não", "nhồi máu não",
            "(méo|lệch|xệ|liệt) ~1 (miệng|mặt|mồm)", "(miệng|mặt|mồm|khóe miệng) ~2 (méo|lệch|xệ|xếch)",
            "nói (!đớ|khó|líu (lưỡi)?|không rõ (chữ|lời|tiếng)|không ra (tiếng|lời|chữ|hơi)|"
            "không thành (tiếng|lời|câu)|không được (nữa)?)", f"nói ngọng ~2 {SUDDEN}", "líu lưỡi", "tay ~2 (!xụi|buông thõng)", "cười ~1 méo", "uống nước ~3 (chảy|trào) ra (ngoài|mép|miệng)",
            "(nửa|một bên|1 bên) mặt ~4 (tê|đơ|cứng|dại|bì)",
            f"{SUDDEN} ~5 (nói (ngọng|đớ|khó|không)|không nói|khó nói|!yếu|yếu (tay|chân|một|nửa|hẳn)|liệt|"
            "tê (nửa|một|tay)|không (cử động|nhấc|giơ|cầm|nâng)|!mù|mù mắt|mất thị lực|mất tiếng|"
            "không nhìn|không thấy (gì|đường))",
            "(yếu|liệt|tê|mất cảm giác|không cử động) (hẳn|cứng|dại|bì|liệt|hoàn toàn)? ~1 "
            "(nửa người|nửa bên|nửa thân|bên (trái|phải) người|nửa mặt)",
            "(yếu|liệt|không cử động) (hẳn|cứng|hoàn toàn|đi)? ~1 (một|1) bên",
            "(tay|chân|tay chân|chân tay|nửa người) ~3 không (cử động|điều khiển|nhúc nhích|nhấc) ~1 "
            "(được|nổi)", "không (cử động|nhúc nhích|nhấc) (được|nổi) ~1 (tay|chân)",
            f"mất (thị lực|cảm giác) ~2 {SUDDEN}", f"(mù|không nhìn thấy gì|liệt) ~2 {SUDDEN}",
        ),
        combos=("yeu_tay_chan+noi_kho", "yeu_tay_chan+lo_mo", "dau_dau+du_doi", "dau_dau+lo_mo", "dau_dau+cung_co", "dau_dau+dot_ngot+non",
                "dau_dau+nhin_mo+non", "huyet_ap_cao+dau_dau", "huyet_ap_cao+nhin_mo",
                "huyet_ap_cao+dau_nguc", "huyet_ap_cao+choang", "huyet_ap_cao+kho_tho"),
        unless=(
            "(tầm soát|phòng ngừa|phòng tránh|phòng|nguy cơ|dự phòng) ~4 (đột quỵ|tai biến|đột quị)",
            "(sau|hậu|di chứng|phục hồi|hồi phục|tập|châm cứu) ~4 (đột quỵ|tai biến|đột quị|liệt)",
            "(đột quỵ|tai biến|đột quị) (là gì|là bệnh gì|có mấy|gồm|khám khoa|cũ|đã lâu|# năm|năm)",
            "dấu hiệu (của|nhận biết)? (đột quỵ|tai biến|đột quị) (là|gồm|như|thế)", "liệt kê",
            "bác sĩ (nào)? (giỏi|chuyên|mạnh) ~1 (đột quỵ|tai biến|đột quị) $", "^ (khám|tư vấn) (đột quỵ|tai biến|đột quị)",
            "nói khó (hiểu|nghe)", "đầu (gối|ngón|ti|vú)", "(vai|khớp|gối|lưng) ~6 không (nhấc|giơ|cử động)", "tai biến (sản|thẩm mỹ)", "ngủ ~4 tê (tay|chân)",
        ),
        past=YELLOW,
    ),
    Rule(
        "co_giat", RED, "Co giật",
        any_of=("(co giật|giật kinh phong)", "lên cơn (động kinh|giật|co giật|kinh phong)",
                "sùi bọt mép", "trợn (mắt|ngược|trừng|trắng)", "giật ~1 (tay chân|chân tay|toàn thân|cả người|khắp người)",
                "(tay chân|chân tay|toàn thân|cả người) ~3 giật (,|.|$|liên|giật|mạnh)", "mắt trợn", "mắt ~1 (đảo|lộn) ngược", "cứng (đơ|đờ) ~1 (người|toàn thân)", "gồng cứng (người)?",
                "sốt ~3 làm kinh", "co cứng (toàn thân|người)", "co quắp", "sản giật"),
        unless=(
            "co giật (mí|cơ mắt)", "(máy|quần áo|chăn màn|ga giường|rèm) ~2 co giật",
            "co giật (quần|áo|chăn màn|chăn ga|chăn mền|ga|rèm|ủi|sấy|thảm)",
            "co giật đồ (cho|không|bẩn|cũ|giúp|hộ|luôn|giùm|vải|,|.|$)",
            "(hỏi|bệnh viện|dịch vụ|ở đây|ở đó|khách sạn) ~1 co giật (không|ạ|gì|$)",
            "(động kinh|co giật) là (gì|bệnh gì)", "chống co giật",
        ),
        # "co giat khong", "co giat a": không dấu thì có thể là "có giặt".
        plain_needs=(f"{PERSON} ~5 (co giật|giật|sùi|trợn|gồng|co quắp|co cứng)",
                     "(bị|đang|lên cơn|cơn|sốt|hay|liên tục|toàn thân) ~3 co giật",
                     "co giật ~3 (sùi|trợn|tím|toàn thân|phút|liên tục|người|cả|rồi|mấy)",
                     "^co giật (,|.)?$", "sùi bọt mép", "trợn (mắt|ngược)", "sốt ~4 co giật"),
        past=YELLOW,
    ),
    Rule(
        "bat_tinh", RED, "Bất tỉnh hoặc rối loạn ý thức",
        any_of=(
            "bất tỉnh", "hôn mê", "mất (ý thức|tri giác)", "ngất (xỉu|lịm|đi|rồi|luôn|lên ngất xuống)",
            "(vừa|mới|đang|bị|đột ngột|đột nhiên|bỗng|lăn ra|ngã|!té) ~2 (ngất|!xỉu)", "(bị|vừa) xỉu",
            "nằm bất động", "ôm ~1 ngực ~2 (ngã|gục|khuỵu|té)", "(đổ|gục) ~1 (người|đầu) (sang|xuống)", "(gọi|kêu) không (thưa|trả lời)", "(gục|đổ gục|ngã gục|ngã quỵ|quỵ) (xuống|ngã|luôn|tại)", "không (còn)? biết gì (nữa|hết)?",
            "lịm (đi|dần|người)", "gọi ~4 không (!tỉnh|dậy|trả lời|thưa|phản ứng|biết gì)",
            "không (phản ứng|tỉnh (lại|dậy|táo)|có mạch|bắt được mạch)", "không (còn)? !tỉnh",
            "(không|khó) (thể)? (đánh thức|lay tỉnh|gọi dậy)", "mê man", "đánh thức không (được|dậy)",
        ),
        combos=("lo_mo+sot", "lo_mo+tre", "lo_mo+non", "lo_mo+choang", "lo_mo+dang", "lo_mo+ra_mau",
                "lo_mo+dot_ngot", "lo_mo+tieu_duong", "lo_mo+kho_tho", "tim_loan+choang", "tim_loan+kho_tho", "lo_mo+dau_so", "lo_mo+va_mo_hoi"),
        unless=("(hay|thỉnh thoảng|đôi khi|thường|lâu lâu|từng) ~2 (bị)? (ngất|xỉu)",
                "(mệt|đói|nóng|cười|đông|chờ|đợi) (muốn|sắp|gần) (ngất|xỉu)", "gây mê ~4", "sợ ~2 (ngất|xỉu)",
                "gọi ~3 (hotline|điện|điện thoại|tổng đài|số|máy|bệnh viện|1900|<\\d{3,}>) ~4 không"),
        past=YELLOW,
    ),
    Rule(
        "chay_mau", RED, "Chảy máu nhiều",
        any_of=(
            "(nôn|!ói|ói ra|mửa|ộc|hộc) ~2 (máu|huyết)", "băng huyết", "xuất huyết (ồ ạt|nặng|nội)",
            "máu ~3 (phun|xối|ồ ạt|thành tia|lênh láng|không cầm|không ngừng|tuôn|đầm đìa)",
            "không cầm (được)? máu", "không (thể)? cầm máu", "mất ~1 nhiều máu", "ho ra ~2 máu ~2 "
            "(nhiều|cục|liên tục|ồ ạt)", "ho ra (nhiều|cả) máu",
        ),
        combos=("phan_den+choang", "ra_mau+nhieu", "ra_mau+choang", "thai+ra_mau+dau_bung"),
        unless=("(kinh nguyệt|rong kinh|kinh|hành kinh|đến tháng|chân răng|lợi|nướu) ~6 (nhiều|kéo dài)",
                "(chân răng|lợi|nướu|đánh răng)", "xét nghiệm máu", "(hiến|lấy|truyền|thử) máu",
                "máu nhiễm mỡ", "mỡ máu"),
        past=YELLOW,
    ),
    Rule(
        "chan_thuong", RED, "Chấn thương nặng",
        any_of=(
            "(bị|gặp|vừa|mới|gây) ~2 tai nạn", "tai nạn (giao thông|xe|lao động)", "tai nạn ~4 (nặng|"
            "chảy máu|gãy|bất tỉnh)", "(ngã|!té|té (từ|trên|cầu)|!rơi|rơi từ|rớt từ) ~3 (cao|lầu|tầng|thang|mái nhà|gác|giàn giáo|"
            "ban công|trên cây)", "gãy ~2 xương hở", "gãy ~2 (xương đùi|xương chậu|cột sống|đốt sống|xương sọ|hộp sọ)",
            "(lòi|lộ) ~1 ruột", "(vết mổ|chỗ mổ|chỉ khâu) ~2 (bục|toác|bung)", "(lòi|lộ|trồi|đâm) ~2 xương", "xương ~3 (lòi|lộ|trồi|đâm)",
            "đứt (lìa|rời|gần lìa|hẳn)", "đứt ~1 (ngón|bàn|cánh) (tay|chân)", "(cưa|cắt|nghiến|cuốn) ~2 (mất|đứt|lìa) ~2 (ngón|bàn|cánh|tay|chân)", "đứt (động mạch|gân)",
            "(bị)? (dao|kéo|vật nhọn|cọc) ~2 (đâm|chém)", "(bị)? (đâm|chém|bắn)( vào| trúng) ~2 (ngực|bụng|cổ|"
            "đầu|lưng)", "vết (thương|đâm|chém|cắt) ~3 sâu", "điện giật", "bị giật điện",
            "sét đánh trúng", "đuối nước", "chết đuối", "(ngạt|ngộp|sặc) nước", "(cây|tường|xe|tủ|máy|cột) ~2 đè ~1 (lên|trúng|vào)",
            "mắt ~5 (hóa chất|axit|vôi|tẩy rửa|nước tẩy)", "(bỏng|!phỏng) ~2 (!nặng|rat nang|rộng|nước sôi|axit|"
            "điện|toàn thân|xăng|lửa|mặt|gas|hóa chất|dầu sôi)", "(rắn|rết) (độc)? (cắn|mổ)", "chấn thương "
            "(sọ não|cột sống|nặng)", "(hóa chất|axit|vôi|kiềm) ~4 (vào|trúng) (mắt|mặt|người)", "tạt ~1 axit",
            "(xe|ô tô|xe máy|xe tải) (!đâm|tông|!cán|húc)", "bị (xe)? (tông|!cán|đâm)",
        ),
        combos=("dau_so+non", "dau_so+quen", "dau_so+choang", "dau_so+lo_mo", "dau_so+ra_mau", "dau_so+dau_dau+dang",
                "chan_thuong+lo_mo", "chan_thuong+kho_tho"),
        unless=("(phục hồi|hậu|di chứng|sau) ~3 (tai nạn|chấn thương)", "bảo hiểm tai nạn",
                "(giấy|chế độ|bảo hiểm) ~4 tai nạn"),
        past=NORMAL,
    ),
    Rule(
        "ngo_doc", RED, "Ngộ độc hoặc quá liều",
        any_of=(
            "ngộ độc", "trúng độc", "quá liều", "(uống|nuốt|ăn|hít) (nhầm|phải) ~3 (thuốc|hóa chất|xăng|"
            "dầu|chất|nước (tẩy|rửa|lau|thông|giặt)|pin|kim|độc|khói|!khí|khí (gas|than|độc|clo)|!lá|nấm|!bả|cồn|javel)", "uống ~2 (thuốc (trừ sâu|diệt cỏ|"
            "chuột|sâu|tẩy)|xăng|axit|nước (tẩy|rửa|javel|lau sàn))", "(uống|nuốt) ~2 (cả|hết|nguyên|nhiều|mấy) "
            "~2 (vỉ|lọ|hộp|nắm|chục viên|thuốc ngủ|thuốc an thần)", "(uống|nuốt) ~2 <[1-9]\\d> viên",
            "nuốt ~2 (pin|kim|nam châm|đồng xu|dị vật)", "ngộ độc (khí|than|rượu)",
        ),
        combos=("do_la+non", "do_la+choang", "do_la+lo_mo", "khoi+choang", "khoi+lo_mo", "khoi+non"),
        unless=("(uống|nuốt|ăn) ~6 (vitamin|men tiêu hóa|canxi|bã kẹo|kẹo)", "thuốc của (hôm|ngày|buổi)", "(phòng|phòng tránh|phòng ngừa) ~2 ngộ độc", "uống hết ~3 (đơn|bác sĩ|kê)"),
        past=NORMAL,
    ),
    Rule(
        "phan_ve", RED, "Phản ứng dị ứng nặng",
        any_of=("(sốc)? phản vệ", "sốc (thuốc|phản vệ)", "(sưng|phù) ~2 (lưỡi|thanh quản)",
                "lưỡi ~2 (sưng|phù)"),
        combos=("di_ung+sung_mat_hong", "di_ung+choang", "di_ung+tim_tai", "di_ung+va_mo_hoi"),
        unless=("viêm (họng|a mi đan|amidan)", "đau họng"),
        past=YELLOW,
    ),
    Rule(
        "bung_cap", RED, "Đau bụng dữ dội",
        any_of=("bụng ~2 cứng (như|đơ|ngắc)", "đau ~3 tinh hoàn ~3 (dữ dội|đột ngột|không chịu)",
                f"{SUDDEN} ~2 đau ~2 tinh hoàn", "vỡ (ruột thừa|thai ngoài|lách|dạ dày)"),
        combos=("dau_bung+du_doi", "dau_bung+choang+non", "dau_bung+va_mo_hoi", "dau_bung+thai+choang",
                "dau_bung+lo_mo", "dau_bung+ra_mau+choang", "dau_bung+sot_cao+non"),
        unless=("đau bụng kinh", "đến (tháng|kỳ)", "(cười|đông|chờ|đợi) (muốn|sắp|gần) (ngất|xỉu|chết)"),
        past=YELLOW,
    ),
    Rule(
        "thai_san", RED, "Dấu hiệu nguy hiểm khi mang thai",
        any_of=("!vỡ !ối", "(vỡ|rỉ|rò|ra) nước ối", "nước !ối ~2 (vỡ|rỉ|rò|ra|chảy)", "(bị|em|đã|mới|bầu|vợ) vỡ ối", "chuyển dạ", "(đẻ|sinh) !rơi", "sắp (sinh|đẻ) (rồi|đến nơi|tới nơi)",
                "(thai|con|bé|em bé) ~2 (không|ngừng|ngưng|ít|bớt) ~1 (đạp|máy|cử động)",
                "không ~1 (thấy|cảm nhận) ~2 (thai|con|bé|em bé) ~1 (đạp|máy|cử động)",
                "(thai|con|bé|em bé) trong bụng ~6 (không|ngừng|ngưng|ít) ~1 (đạp|máy|cử động)", "sa dây rốn", "dây ~3 (thòi|lòi|sa) ra", "(bầu|thai) ~4 nước ~1 (chảy|ra) ~2 (ướt|nhiều|ào)", "(bầu|thai) ~4 (chảy|ra) nước ~2 (ướt|nhiều|ào|dưới|âm đạo|vùng kín)",
                "đau đẻ", "cơn gò ~3 (liên tục|dồn dập|# phút)", "tiền sản giật"),
        combos=("thai+ra_mau+nhieu", "thai+dau_bung+du_doi", "thai+dau_dau+nhin_mo", "thai+co_giat"),
        unless=("(dấu hiệu|khi nào) ~2 chuyển dạ (là|gồm|như)", "(gói|dịch vụ) ~3 (đẻ|sinh)",
                "(thai|bầu) ~2 <\\d|1\\d> tuần ~5 (,)? ~5 (đạp|máy|cử động)"),
        past=NORMAL,
    ),
    Rule(
        "tre_nguy_hiem", RED, "Trẻ có dấu hiệu nguy hiểm",
        any_of=("thóp (phồng|lõm)", "(sơ sinh|# (ngày|tuần) tuổi) ~5 (sốt|bỏ bú|khó thở)",
                "sốt ~6 (sơ sinh|# (ngày|tuần) tuổi)", "(sốt|bệnh) ~6 (bỏ bú|không chịu bú|không bú)",
                "(bỏ bú|không chịu bú) ~6 sốt", "(chấm|ban|đốm) đỏ ~4 (ấn|không mất)",
                "(bé|cháu|trẻ|con) ~3 (1|2|một|hai) tháng (tuổi)? ~4 sốt"),
        combos=("sot+giat", "so_sinh+sot", "so_sinh+choang", "so_sinh+bo_bu", "so_sinh+lo_mo", "so_sinh+ngu_nhieu", "so_sinh+kho_tho", "sot+cung_co", "sot_cao+non+dau_dau", "sot+tim_tai", "sot+kho_tho+tre"),
        past=YELLOW,
    ),
    Rule(
        "keu_cuu", RED, "Yêu cầu cấp cứu",
        any_of=("cứu (tôi|em|với|mẹ|bố|con)",
                "cần (đi)? cấp cứu (ngay|gấp|khẩn)?", "(đang)? nguy kịch", "hấp hối", "(tôi|em|mẹ|bố|ông|bà|"
                "con|chồng|vợ|mình) (đang|sắp) (chết|hấp hối|nguy)", "gọi (xe)? (cấp cứu|cứu thương) (gấp|giúp|"
                "cho|ngay)", "(cho|gọi|điều) xe (cấp cứu|cứu thương) (đến|tới|ngay|gấp|giúp)", "sắp chết"),
        unless=("sắp chết (đói|cười|mệt|rét|nóng)", "khi nào ~3 cấp cứu", "có cần ~2 cấp cứu không", "cấp cứu ~3 (bhyt|bảo hiểm|chi trả|phí|giá)",
                "cứu với ~8 (đặt|lịch|web|app)"),
        past=NORMAL, ignore_negation=False,
    ),
    Rule(
        "ha_duong_huyet", RED, "Rối loạn đường huyết nặng",
        any_of=("(tụt|hạ) (đường huyết|đường) ~6 (run|vã|lơ mơ|xỉu|ngất|lịm|mồ hôi|mệt lả)",
                "(đường huyết|tiểu đường) ~8 (lơ mơ|hôn mê|lịm|li bì)"),
        past=YELLOW,
    ),
    Rule("diem_tu_hai", RED, "Ý định tự làm hại bản thân", past=YELLOW, score=danger.self_harm),
    Rule("diem", RED, "Nhiều dấu hiệu nguy hiểm cùng lúc", score=danger.score),
    # --- Mức vàng: hỏi thêm một câu -----------------------------------------
    Rule("dau_nguc", YELLOW, "Đau ngực", combos=("dau_nguc",),
         unless=("chụp ~3 ngực", "x quang ~2 ngực", "(phẫu thuật|nâng|nội soi) ngực",
                 "(chữa|điều trị|chuyên) ~2 ngực")),
    Rule("kho_tho", YELLOW, "Khó thở", combos=("kho_tho",),
         any_of=("(ngừng|ngưng) thở khi ngủ",), unless=("(nghẹt|ngạt|tắc|sổ) mũi ~3 khó thở", "mũi ~4 khó thở",
                                                 "(chữa|điều trị|chuyên) ~2 khó thở")),
    Rule("mau", YELLOW, "Ra máu bất thường",
         any_of=("ho ~2 (ra)? máu", "khạc ~2 máu"),
         combos=("thai+ra_mau", "phan_den"), unless=("xét nghiệm", "thuốc bổ máu")),
    Rule("than_kinh", YELLOW, "Triệu chứng thần kinh",
         any_of=("(yếu|liệt) ~2 (tay|chân|người)", "tê ~2 (nửa|một bên)", "(hay|từng|thỉnh thoảng|đôi khi|"
                 "thường) ~2 (ngất|xỉu)", "ngất", "(cơn)? động kinh", "lên cơn"),
         combos=("dau_dau+non", "dau_dau+nhin_mo", "dau_dau+dot_ngot", "choang+tim_nhanh", "lo_mo"),
         unless=("liệt kê", "đầu (gối|ngón|ti|vú)", "(sau|di chứng|phục hồi|hậu) ~4 (đột quỵ|tai biến|liệt)", "động kinh ~3 "
                 "(khám khoa|khoa nào|tái khám)", "mê sảng", "(cười|đông|chờ|đợi) (muốn|sắp|gần) (ngất|xỉu)"),
         plain_needs=("(bị|hay|từng|đã|vừa|mới|cơn) ~2 (ngất|xỉu|yếu|liệt|tê|động kinh)", "lên cơn")),
    Rule("dau_nang", YELLOW, "Đau nhiều",
         combos=("dau_bung+thai", "dau_bung+sot", "dau_bung+keo_dai+non", "dau_bung+dot_ngot",
                 "huyet_ap_cao"),
         any_of=(f"đau ~5 {SEVERE}", f"đau {SUDDEN}", "bí tiểu", "không (đi)? tiểu được", "đau (hố chậu|"
                 "bụng dưới bên) phải"),
         unless=("bị tiểu (đường|buốt|rắt|đêm|nhiều|són)", "(răng|lợi|nướu|khớp|lưng|vai|gáy|gối|gót|cơ|họng|bụng kinh)", "đau đầu gối")),
    Rule("sot_nguy_co", YELLOW, "Sốt cao",
         any_of=("(sốt|nóng|nhiệt độ|thân nhiệt) ~4 <4[0-2](\\.\\d)?>", "sốt ~4 (phát ban|xuất huyết)"),
         combos=("sot+non+tre", "sot+thai", "sot_cao+keo_dai")),
    Rule("va_dap", YELLOW, "Chấn thương",
         combos=("dau_so",), any_of=("(!gãy|gãy (xương|tay|chân|sườn)) ~1 (xương|tay|chân|sườn)?", "!bỏng", "(bỏng|phỏng) (nước|lửa|xăng|dầu|bô)", "bi bong (tay|chan|mat|nuoc|lua)", "(chó|mèo|khỉ|chuột) ~1 (dại)? cắn",
                                     "!phỏng", "trật khớp", "vết thương")),
)  # fmt: skip

# Phủ định đứng sát trước dấu hiệu: "không khó thở", "chưa bị ngất", "hết đau ngực".
_FILLER = (
    "(bị|có|còn|hề|thấy|cảm thấy|phải|dấu hiệu|triệu chứng|cơn|hiện tượng|gì|là|kèm|kèm theo|"
    "từng|bao giờ|đến mức|lần nào|tình trạng|khi nào)"
)
NEGATED_BEFORE = (
    f"(không|chưa|chẳng|chả|hết|!đỡ|(đã|có) đỡ|khỏi) (hẳn)? ({_FILLER} )?({_FILLER} )?$"
)
# "không hết đau ngực", "chưa đỡ khó thở" là vẫn đang bị.
STILL_THERE = "(không|chưa|chẳng) (thấy)? (hết|đỡ|khỏi) (hẳn)? $"
# "không khó thở, ngất hay vã mồ hôi": phủ định lan theo danh sách.
NEGATED_LIST = (
    f"(không|chưa|chẳng) ({_FILLER} )?({_FILLER} )?"
    "(đau|khó|sốt|nôn|ngất|co|choáng|vã|chóng|ho|tê|yếu|buồn|chảy|tức) "
    "~4 (, ~4)? (, ~4)? (hay|hoặc|lẫn|,) (bị|có|cảm giác)? $"
)

PAST = (
    "(tiền sử|từng|hồi (nhỏ|bé|trẻ|xưa)|trước đây|trước kia|ngày (xưa|trước|bé|nhỏ)|"
    "đã (hết|ổn|điều trị|chữa)|# (năm|tháng) trước|(năm|tháng) (ngoái|trước)|cách đây ~1 "
    "(năm|tháng)|đợt trước|lần trước|năm # tuổi|lúc # tuổi|hồi # tuổi|(mất|qua đời) ~1 (vì|do))"
)
# "chưa từng bị như vậy" nói về cơn đang bị, không phải chuyện cũ.
# "Máu ra từng cục", "đau từng cơn" cũng vậy.
NEVER_BEFORE = "((chưa|không) ~1 (từng|bao giờ)|từng (cục|cơn|đợt|lúc|chút|giọt|mảng|hồi|dòng|chữ|câu|tiếng|hơi|từ|tí|con|bước|cái|hột))"
# Bệnh nền kể kèm ("tiền sử cao huyết áp, méo miệng"): chỉ mệnh đề chứa nó là chuyện cũ. Mốc thời
# gian ("năm ngoái", "hồi nhỏ") thì mở đầu cả câu chuyện nên vẫn tính cho cả tin.
BACKGROUND = "(tiền sử|từng|trước đây|trước kia|đã (hết|ổn|điều trị|chữa)|bệnh nền)"
STORY_TIME = (
    "(hồi (nhỏ|bé|trẻ|xưa)|ngày (xưa|trước|bé|nhỏ)|# (năm|tháng) trước|(năm|tháng) (ngoái|trước)|"
    "cách đây ~1 (năm|tháng)|đợt trước|lần trước|năm # tuổi|lúc # tuổi|hồi # tuổi|"
    "(mất|qua đời) ~1 (vì|do))"
)
RECOVERED = "(đã khỏi|khỏi (rồi|hẳn|lâu)|không còn bị|không tái phát|không bị lại)"
CURRENT = (
    "(đang|bây giờ|giờ (thì|lại|đang|bị)|lúc này|hiện tại|hiện giờ|vừa|vừa mới|mới (bị|đây|nãy)|nãy|"
    "(sáng|trưa|chiều|tối|đêm) nay|đêm qua|hôm nay|lại bị|tái phát|tự nhiên|đột ngột|đột nhiên|bỗng)"
)
RELAPSED = "(đang|lại bị|tái phát|bị lại|vừa)"
# Triệu chứng quen thuộc khi gắng sức, không phải cơn đang diễn ra.
ON_EXERTION = (
    "((khi|lúc|mỗi khi|mỗi lần|cứ|hễ) ~1 (leo|gắng sức|đi bộ|đi nhanh|chạy|tập|làm việc nặng|vận động|"
    "lên cầu thang)|(leo|lên) (cầu thang|dốc))"
)
ACUTE_CONCEPTS = {"du_doi", "va_mo_hoi", "tim_tai", "lo_mo", "dot_ngot", "lan", "keo_dai", "dang"}
# Hỏi kiến thức chung, không kể về một người đang bị.
GENERAL_QUESTION = (
    "(dấu hiệu nhận biết|(triệu chứng|dấu hiệu|biểu hiện) ~6 (là|gồm|như thế nào|ra sao)|cách ~1 (phòng|nhận biết|xử lý|sơ cứu|chăm sóc)|sơ cứu|(làm sao|để|nên) ~2 (phòng|!ngừa)|!phòng !ngừa|phòng (bệnh|đột quỵ|tránh)|muốn học|"
    "tìm hiểu|bài viết|cẩm nang|tầm soát|"
    "có lây không|khi nào (cần|phải|nên|thì) ~2 cấp cứu)"
)
# "Năm ngoái bị tai biến, nay lại méo miệng": phần sau mốc này là chuyện đang xảy ra.
AND_NOW = "(,|.|và|nhưng|mà|rồi) (mà|nhưng)? (nay|giờ|bây giờ|hôm nay)"
WHEN_TO_GO = "khi nào (cần|phải|nên|thì) ~2 cấp cứu"
# "Nội soi gây mê có bị ngưng thở không": hỏi rủi ro của thủ thuật, chưa xảy ra.
PROCEDURE = "(nội soi|gây mê|gây tê|mổ|phẫu thuật|tiêm|chụp|sinh thiết|nhổ răng|đặt vòng)"
RISK_QUESTION = "có (thể)? (bị|gây) ~4 không (ạ|vậy|nhỉ|bác sĩ)? (,|.|$)"
# Hỏi kiến thức nhưng nhắc tới người cụ thể thì không cho qua, phải hỏi lại.
SOMEONE = "(tôi|em|mình|tui|(con|bé|cháu|bố|mẹ|ba|má|ông|bà|vợ|chồng|anh|chị) (tôi|em|mình|tui|nhà|đang|bị))"


def _is_negated(text: Text, match: re.Match[str]) -> bool:
    before = text.part(text.canon[: match.start()].rsplit(". ", 1)[-1])
    if before.has(NEGATED_BEFORE):
        return not before.has(STILL_THERE)
    rest = text.canon[match.start() :].split(". ", 1)[0]
    return (
        before.has(NEGATED_LIST)
        and not before.has("(nhưng|mà|thì|chỉ)")
        and text.part(before.canon + rest).has("(hay|hoặc|lẫn|gì cả|gì hết)")
    )


def _hits(text: Text, pattern: str) -> list[re.Match[str]]:
    """Các chỗ khớp không bị phủ định."""
    return [match for match in text.finditer(pattern) if not _is_negated(text, match)]


def _concepts(text: Text) -> set[str]:
    return {name for name, patterns in CONCEPTS.items() if any(_hits(text, p) for p in patterns)}


def _applies(rule: Rule, text: Text, present: set[str], fresh: set[str]) -> bool:
    """`fresh` là khái niệm có trong tin mới; tổ hợp phải có ít nhất một phần từ tin mới."""
    if rule.score:
        return rule.score(text, _hits).red
    if rule.unless and text.has(*rule.unless):
        # Bỏ đoạn vô hại rồi xét phần còn lại: "đau muốn chết" không che được "muốn tự tử".
        for pattern in rule.unless:
            while match := text.find(pattern):
                text = text.cut(match)
        present = fresh = _concepts(text)
    for combo in rule.combos:
        parts = set(combo.split("+"))
        if "co_giat" in parts:
            parts.discard("co_giat")
            if not text.has("co giật"):
                continue
        if parts <= present and parts & (fresh - {"dang", "nhieu", "tre"}):
            return True
    for pattern in rule.any_of:
        matches = text.finditer(pattern) if rule.ignore_negation else _hits(text, pattern)
        for _ in matches:
            if rule.plain_needs and text.plain and not text.has(*rule.plain_needs):
                continue
            return True
    return False


def _without(text: Text, pattern: str) -> Text:
    while match := text.find(pattern):
        text = text.cut(match)
    return text


def _drop_clauses(text: Text, pattern: str) -> Text:
    """Bỏ các mệnh đề (ngăn bởi dấu câu) có chứa mẫu."""
    clauses = re.split(r"(?<= )[,.] ", text.canon)
    return text.part(", ".join(item for item in clauses if not text.part(item).has(pattern)))


def _still_red(rule: Rule, text: Text, present: set[str], fresh: set[str]) -> bool:
    """Luật vẫn đúng khi chỉ xét phần còn lại của tin (dấu hiệu ở tin trước giữ nguyên)."""
    left = _concepts(text)
    return _applies(rule, text, (present - fresh) | left, left)


def _evaluate(rule: Rule, text: Text, present: set[str], fresh: set[str]) -> TriageLevel:
    if not _applies(rule, text, present, fresh):
        return NORMAL
    if rule.level == RED:
        now = _without(text, NEVER_BEFORE)
        if not text.has(CURRENT):
            if now.has(PROCEDURE) and now.has(RISK_QUESTION):
                return YELLOW
            if (turn := now.find(AND_NOW)) and _still_red(
                rule, now.part(now.canon[turn.end() :]), present, fresh
            ):
                return RED
            background = now.has(BACKGROUND) and not now.has(STORY_TIME)
            if now.has(PAST) and not (
                background and _still_red(rule, _drop_clauses(now, BACKGROUND), present, fresh)
            ):
                return rule.past
            if now.has(GENERAL_QUESTION):
                outside = _drop_clauses(now, WHEN_TO_GO)
                if now.has(WHEN_TO_GO) and _still_red(rule, outside, present, fresh):
                    return RED
                return YELLOW if now.has(SOMEONE) else NORMAL
        # "đã khỏi cúm, giờ khó thở tím môi": dấu hiệu kể sau chữ "khỏi" vẫn đang có.
        if (
            (found := now.find(RECOVERED))
            and not now.has(RELAPSED)
            and not _still_red(rule, now.part(now.canon[found.end() :]), present, fresh)
        ):
            return rule.past
        if (
            rule.id in {"dau_nguc_nang", "ngung_tho"}
            and text.has(ON_EXERTION)
            and not (present & ACUTE_CONCEPTS)
        ):
            return YELLOW
        if rule.ignore_negation and text.has(
            "(không|chưa|chẳng) (hề|có|bao giờ)? (muốn|định|ý định|có ý định|nghĩ) ~3 (tự tử|chết|tự sát|tự hại)"
        ):
            return YELLOW
    return rule.level


_YES_NO_QUESTION = "Hiện tại có dấu hiệu nào sau đây không: "
QUESTIONS = {
    "dau_nguc": _YES_NO_QUESTION + "đau dữ dội hoặc kéo dài trên 15 phút, đau lan lên vai, tay "
    "trái hay hàm, khó thở, vã mồ hôi, choáng ngất?",
    "kho_tho": _YES_NO_QUESTION + "khó thở cả khi ngồi yên, tím môi, không nói được trọn câu, "
    "đau ngực, lơ mơ?",
    "mau": _YES_NO_QUESTION + "máu ra nhiều hoặc không cầm, chóng mặt, choáng, tim đập nhanh, "
    "đau bụng dữ dội?",
    "than_kinh": _YES_NO_QUESTION + "yếu hoặc tê một bên người, méo miệng, nói khó, đau đầu dữ "
    "dội, đang co giật hay lơ mơ?",
    "co_giat": _YES_NO_QUESTION + "đang co giật, vừa co giật xong chưa tỉnh hẳn, tím tái, khó thở?",
    "dau_nang": _YES_NO_QUESTION + "đau dữ dội không chịu được, bụng cứng, nôn liên tục, ngất, "
    "ra máu, sốt cao?",
    "sot_nguy_co": _YES_NO_QUESTION + "li bì khó đánh thức, co giật, khó thở, cứng cổ, phát ban "
    "chấm đỏ, không uống được?",
    "va_dap": _YES_NO_QUESTION + "bất tỉnh, nôn nhiều sau chấn thương đầu, chảy máu không cầm, "
    "vết thương sâu, không cử động được?",
    "tu_hai": "Mình muốn chắc là bạn đang an toàn. Hiện tại bạn có ý định làm hại bản thân không?",
}
DEFAULT_QUESTION = _YES_NO_QUESTION + (
    "khó thở, đau ngực dữ dội, lơ mơ hoặc ngất, yếu liệt một bên, co giật, chảy máu nhiều?"
)


def _read(message: str) -> Text:
    text = Text(danger.normalize(message))
    # Tin nửa có dấu nửa không ("con tieu duong non lien tuc, miệng hôi"): đoạn không dấu cũng phải
    # đọc được. Từ đã có dấu vẫn chỉ khớp đúng dấu.
    text.plain = is_plain(message) or has_plain_run(message)
    return text


def _nothing_now(text: Text) -> bool:
    """Chuyện đã qua, đã ổn, hoặc câu hỏi kiến thức; không kể gì đang xảy ra."""
    rest = danger.after_settled(text)
    if rest is not None:
        return not _yellow_names(rest, _concepts(rest))
    now = _without(text, NEVER_BEFORE)
    return not text.has(CURRENT) and now.has(STORY_TIME, GENERAL_QUESTION)


def _yellow_names(text: Text, present: set[str]) -> list[str]:
    return [
        rule.id
        for rule in RULES
        if rule.level == YELLOW and _applies(rule, text, present, _concepts(text))
    ]


def _scored(text: Text) -> list[str]:
    """Mã câu hỏi an toàn khi điểm chưa tới mức đỏ nhưng đã đáng hỏi."""
    if danger.self_harm(text, _hits).yellow:
        return ["tu_hai"]
    result = danger.score(text, _hits)
    if not result.yellow:
        return ["ke_benh"] if danger.is_worrying_story(text) else []
    return list(dict.fromkeys(danger.QUESTION_OF[name] for name in result.systems[:1]))


def check(text: str, history: Sequence[str] = ()) -> TriageResult:
    """`history` là các tin trước của người dùng, để ghép dấu hiệu kể rải rác nhiều tin."""
    current = _read(text)
    fresh = _concepts(current)
    present = set(fresh)
    for earlier in history[-4:]:
        present |= _concepts(_read(earlier)) - {"dang", "nhieu", "keo_dai", "du_doi", "dot_ngot"}

    levels = {rule.id: _evaluate(rule, current, present, fresh) for rule in RULES}
    settled = _nothing_now(current)
    for level in (RED, YELLOW):
        # Lời cảnh báo lấy nhãn đầu tiên: ưu tiên dấu hiệu nằm trọn trong tin mới, không phải
        # dấu hiệu ghép với tin cũ ("đau đầu" rồi "đau bụng dữ dội" là chuyện đau bụng).
        rules = [rule for rule in RULES if levels[rule.id] == level]
        if level == YELLOW and settled:
            rules = [rule for rule in rules if rule.level == RED]
        rules.sort(key=lambda rule: _evaluate(rule, current, fresh, fresh) != level)
        matched: list[str] = []
        for rule in rules:
            if rule.id == "diem":
                matched += danger.score(current, _hits).systems[:1]
            else:
                matched.append(rule.id.removeprefix("diem_"))
        if level == YELLOW and not settled:
            matched += _scored(current)
        if matched:
            matched = list(dict.fromkeys(matched))
            return TriageResult(level=level, matched=matched, message=_message(level, matched))
    return TriageResult(level=NORMAL, matched=[], message=None)


def question(matched: Sequence[str]) -> str:
    return next((QUESTIONS[name] for name in matched if name in QUESTIONS), DEFAULT_QUESTION)


def _message(level: TriageLevel, matched: Sequence[str]) -> str:
    if level == RED:
        data = emergency(matched)
        return f"{data.message} {data.steps[0]}"
    signs = question(matched).removeprefix(_YES_NO_QUESTION).rstrip("?")
    if "tu_hai" in matched:
        return "Nếu bạn đang có ý định làm hại bản thân, hãy gọi 115 hoặc nói ngay với người thân."
    return f"Nếu có một trong các dấu hiệu: {signs}, hãy gọi 115 ngay, đừng chờ lịch khám."


_LABELS = danger.LABELS | {rule.id: rule.label for rule in RULES}


def emergency(matched: Sequence[str] = (), message: str | None = None) -> EmergencyData:
    if "tu_hai" in matched:
        return EmergencyData(
            title="Bạn không phải chịu đựng điều này một mình",
            message="Điều bạn vừa chia sẻ rất quan trọng và cần có người ở bên bạn ngay lúc này.",
            steps=[
                "Gọi 115, hoặc đến khoa Cấp cứu gần nhất. Khoa Cấp cứu An Tâm mở 24/7.",
                "Gọi ngay cho một người bạn tin tưởng và nhờ họ ở cạnh bạn.",
                "Để xa thuốc, vật sắc nhọn và những thứ có thể gây hại.",
            ],
            hotline=HOTLINE,
            call="115",
        )
    labels = [_LABELS[name] for name in matched if name in _LABELS]
    signs = (
        f"{labels[0]} là dấu hiệu cần được xử trí ngay."
        if labels
        else ("Dấu hiệu bạn mô tả cần được xử trí ngay.")
    )
    return EmergencyData(
        title="Đây có thể là tình huống cấp cứu",
        message=message or f"{signs} Đừng chờ lịch khám thường.",
        steps=[
            "Gọi 115 ngay, hoặc đưa người bệnh đến khoa Cấp cứu gần nhất.",
            "Luôn có người ở cạnh người bệnh và làm theo hướng dẫn của tổng đài 115.",
            "Không để người bệnh tự đi lại hay tự lái xe.",
        ],
        hotline=HOTLINE,
        call="115",
    )


def is_conversation_locked(db: Session, conversation_id: str, account_id: str) -> bool:
    """Hội thoại mức đỏ thì không được giữ chỗ hay xác nhận. confirm_hold gọi hàm này."""
    conversation = db.get(Conversation, conversation_id)
    return (
        conversation is not None
        and conversation.account_id in (None, account_id)
        and conversation.triage_level == TriageLevel.red
    )
