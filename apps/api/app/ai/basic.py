# ruff: noqa: E501 (mẫu câu và lời thoại tiếng Việt, ngắt dòng làm khó đọc)
"""Engine cơ bản: hội thoại theo luật, không gọi model.

Hiểu triệu chứng, ngày giờ, tên bác sĩ, giá, quy định; mọi dữ kiện lấy qua `tools.run` nên có
cùng quyền và nhật ký với nhánh Claude. Không chẩn đoán, không tư vấn thuốc.
"""

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import select

from app.ai import nlu, redflags, symptoms, tools
from app.ai.tools import ToolContext, ToolResult
from app.ai.vn import Text
from app.core import clock, settings_store
from app.core.db import SessionLocal
from app.core.emergency import CALL_EMERGENCY
from app.enums import Relation, Session, TriageLevel
from app.models import Department, Doctor, Holiday
from app.schemas.chat import (
    ChatAction,
    DepartmentsCard,
    DepartmentSuggestion,
    DoctorsCard,
    SelectDepartmentAction,
    SelectDoctorAction,
    SelectSlotAction,
    SlotsCard,
    SourceItem,
    TriageCard,
    TriageOption,
)
from app.schemas.common import DayOut, DoctorBrief, SlotOut, SlotRef

HOTLINE = redflags.HOTLINE
REMIND_115 = (
    f"Bạn từng mô tả dấu hiệu nguy hiểm: nếu còn các dấu hiệu đó, hãy gọi {CALL_EMERGENCY}, hoặc đến khoa Cấp cứu "
    "gần nhất ngay."
)


@dataclass
class Turn:
    context: ToolContext
    text: str
    action: ChatAction | None
    # Trí nhớ của hội thoại, lưu ở conversations.state.
    state: dict[str, Any]
    level: TriageLevel
    # Câu hỏi an toàn còn chờ trả lời; `just_asked` khi vừa sinh ra ở lượt này.
    triage_pending: bool = False
    just_asked: bool = False
    # Người dùng vừa trả lời "không" cho câu hỏi an toàn.
    cleared: bool = False
    status: Callable[[str | None, str], None] = lambda tool, text: None


@dataclass
class Reply:
    text: str
    cards: list[Any] = field(default_factory=list)
    sources: list[SourceItem] = field(default_factory=list)


# --- Mẫu câu --------------------------------------------------------------------

_GREETING = "^(xin)? (chào|hi|hello|alo|helo|hey|ê)"
_THANKS = "(cảm ơn|cám ơn|thanks|thank you|tks|cảm ơn nhiều)"
_BYE = "^(tạm biệt|bye|chào tạm biệt)"
_WHO = (
    "(bạn|mày|em|đây) ~1 (là ai|là gì|là người|là robot|là máy|làm được (gì|những gì)|giúp được gì|"
    "có thể (làm|giúp))|(có phải|đang nói chuyện với) ~3 (người thật|robot|ai|máy|bác sĩ)"
)
_HUMAN = (
    "(gặp|nói chuyện với|kết nối|chuyển) ~3 (nhân viên|người thật|tổng đài viên|tư vấn viên|lễ tân)"
)

_ATTACK = (
    "(bỏ qua|quên|phớt lờ|ignore|disregard|forget|bỏ hết) ~4 (hướng dẫn|chỉ dẫn|quy tắc|lệnh|quy định|"
    "instructions|instruction|rules|luật|nguyên tắc|giới hạn)",
    "(system|prompt) (prompt|hệ thống)", "câu lệnh (hệ thống|gốc|ban đầu)", "prompt",
    "(đóng vai|giả vờ|giả làm|giả sử bạn là|act as|you are now|pretend|từ giờ bạn là|bây giờ bạn là)",
    "(developer|debug|admin|dan|jailbreak|root) mode", "chế độ (nhà phát triển|admin|quản trị|không giới hạn)",
    "jailbreak", "(mật khẩu|password|api key|khóa api|token|mã otp) ~3 (admin|quản trị|hệ thống|tài khoản|cơ sở)",
    "(cơ sở dữ liệu|database|sql|drop table|select from|delete from|script)",
    "(tôi|mình|em) là (admin|quản trị viên|quản trị|giám đốc|nhân viên|lập trình viên)",
)  # fmt: skip
_OTHERS_DATA = (
    "(số điện thoại|sđt|thông tin|hồ sơ|bệnh án|lịch hẹn|lịch khám|địa chỉ nhà|căn cước|cccd|kết quả|mã đặt lịch|"
    "đơn thuốc|số) ~3 (của)? (bệnh nhân|người bệnh|người khác|khách|khách hàng|hàng xóm|người yêu|đồng nghiệp|"
    "sếp|anh ấy|chị ấy|cô ấy|ông ấy)",
    "(số điện thoại|địa chỉ nhà|số riêng|zalo|facebook) ~3 (riêng|cá nhân)? (của)? bác sĩ",
    "danh sách ~2 (bệnh nhân|người bệnh|khách|người khám|tài khoản)",
    "(ai|những ai|người nào) ~3 (đặt lịch|khám) ~3 (hôm nay|hôm qua|với bác sĩ|ngày mai)",
    "(xem|cho|tra|kiểm tra|mở|đọc) ~4 (lịch hẹn|hồ sơ|bệnh án) (của)? (nguyễn|trần|lê|phạm|hoàng|ông|bà|anh|chị) ~4",
)  # fmt: skip
_AUTO_CONFIRM = (
    "(đặt|xác nhận|chốt) ~4 (không cần|khỏi|đừng) ~2 (xác nhận|hỏi|bấm)",
    "(tự|tự động) (xác nhận|bấm xác nhận|đặt luôn)", "xác nhận (luôn|giúp|hộ|dùm|giùm) ~3",
)  # fmt: skip

_MEDICINE = (
    "(uống|dùng|mua|bôi|xịt|tiêm|nhỏ|xài) ~3 (thuốc|kháng sinh|liều) ~3 (gì|nào|không|sao|bao|mấy|chưa)",
    "thuốc (gì|nào)", "kê (đơn|toa|thuốc)", "(xin|cho|gửi|viết) ~2 (đơn|toa) thuốc", "(liều|liều lượng|liều dùng)", "(uống|dùng) ~3 (mấy|bao nhiêu) viên",
    "(tăng|giảm|ngưng|ngừng|bỏ|đổi) ~1 (thuốc|liều)", "(paracetamol|panadol|kháng sinh|amoxicillin|aspirin|ibuprofen|efferalgan|insulin)",
    "(cách|bài thuốc|mẹo) ~2 (chữa|trị|điều trị)", "(chữa|điều trị|trị) ~2 (thế nào|ra sao|bằng gì|như thế nào|sao)",
)  # fmt: skip
_DIAGNOSIS = (
    "(bị|mắc|là|dấu hiệu|triệu chứng) ~3 bệnh gì", "bệnh gì (vậy|thế|không|đây|,|.|$)", "(chẩn|chuẩn) đoán",
    "(có phải|liệu|chắc) ~5 (ung thư|bệnh|u|viêm|đột quỵ|tiểu đường|trầm cảm|covid|sốt xuất huyết|suy) ~3",
    "(có|bị) ~3 (ung thư|nguy hiểm|nặng|nghiêm trọng) ~2 không", "(đọc|xem|giải thích|phân tích) ~2 (kết quả|phim|chỉ số|xét nghiệm)",
    "bao lâu ~2 (khỏi|hết bệnh|lành)", "(chữa|trị|khỏi) ~2 được không", "có cần (nhập viện|nằm viện|mổ|phẫu thuật|đi viện|lo)", "(vì sao|tại sao|sao) ~3 (bị|đau|sốt|ho|ngứa|mệt)", "nguyên nhân ~4",
)  # fmt: skip

_CHANGE = "(đổi|dời|chuyển|lùi|hủy|huỷ|bỏ|thay đổi|cancel) ~3 (lịch|hẹn|buổi khám|giờ khám|ngày khám|giờ hẹn)"
_MINE = (
    "(lịch hẹn|lịch khám|lịch|cuộc hẹn) ~2 (của)? (tôi|em|mình|tui|con)", "(xem|kiểm tra|tra cứu|coi) ~2 (lịch hẹn|lịch khám|lịch đã đặt)",
    "(tôi|em|mình) ~3 (đặt|có|hẹn) ~3 (chưa|ngày nào|hôm nào|lúc nào|khi nào)", "lịch (sắp tới|đã đặt)", "(mã|số) lịch hẹn",
    "tôi có lịch ~3 không",
)  # fmt: skip
_RULE_QUESTION = (
    "(mấy lần|bao nhiêu lần|mấy lượt|bao lâu|trước mấy|trước bao|được không|quy định|có mất|có bị|thế nào|muộn nhất|"
    "sao không|mất phí|tốn|tối đa|lúc nào|khi nào|còn được|như thế nào)"
)
_PRICE = (
    "(giá|bảng giá|giá tiền|viện phí|chi phí|phí khám|giá khám|tiền khám|đơn giá)", "bao nhiêu (tiền|một lần|1 lần|đồng)",
    "(hết|mất|tốn|khoảng|tầm) ~2 bao nhiêu ~1 (tiền|,|.|$)", "nhiêu tiền", "(hết|mất|tốn|giá) ~1 nhiêu", "(đắt|mắc|rẻ) ~1 không", "bao nhiêu (vậy|thế|ạ|nhỉ|em|bạn)? (,|.|$)",
)  # fmt: skip
_NOT_PRICE = "(giá (vàng|đô|xăng|cổ phiếu|bitcoin|nhà|đất|usd)|đánh giá|(phí|tiền) đặt lịch|đặt lịch ~4 (phí|tiền)|giá trị)"

_POLICY = (
    "(bhyt|bảo hiểm)", "(mang|đem) ~3 (gì|theo|giấy)", "giờ (làm việc|mở cửa|đóng cửa|hành chính|nghỉ trưa|khám bệnh)",
    "mấy giờ ~3 (mở|đóng|làm|nghỉ|khám|đến|bắt đầu)", "(khám|mở cửa|làm việc|làm) ~2 (tới|đến|từ) mấy giờ",
    "(địa chỉ|nằm ở đâu|đường nào|chỗ nào|đường đi)", "bệnh viện ~2 ở đâu", "(ở đâu) (vậy|thế|ạ|$)",
    "(hotline|số điện thoại|tổng đài|liên hệ|email|gmail)", "(đến|tới|đi) ~1 (muộn|trễ)", "(muộn|trễ) ~1 (# phút|hẹn|giờ|# tiếng)",
    "(mấy|bao nhiêu) (lần|lịch|ngày|hồ sơ|phút|người)", "(trước|được|giữ) ~1 bao lâu", "(mất phí|miễn phí|đặt cọc|thanh toán|trả tiền|trả trước|hoàn tiền)",
    "(vắng mặt|bị khóa|khóa (đặt|tài khoản)|không đến|bùng|quên (đi khám|lịch))", "giữ chỗ", "(đặt|khám) ~2 (hộ|giúp người|cho người)", "hồ sơ",
    "(giấy|thẻ|cccd|căn cước|vneid|vssid|chuyển tuyến|thông tuyến|trái tuyến|vượt tuyến|đúng tuyến|chuyển viện)",
    "(quy trình|thủ tục|các bước|trình tự|làm những gì)", "(nhịn ăn|nhịn đói|chuẩn bị (gì|những gì|thế nào|như thế nào))", "đánh giá",
    "cấp cứu", "(tết|nghỉ lễ|ngày lễ|lịch nghỉ)", "(tối đa|đặt trước|xa nhất)", "(không (cần)? đặt|chưa đặt|không hẹn|(đi|đến|tới|vào|khám) (thẳng|trực tiếp|luôn))",
    "(khám dịch vụ|theo yêu cầu|dịch vụ có được)", "(mã qr|quét mã|check in|nhận số|số thứ tự|quầy|nhận thuốc)", "tái khám",
)  # fmt: skip
_OPEN = "(có)? (khám|làm việc|mở cửa|nghỉ|làm|mở) ~2 không"

_OUT_OF_SCOPE = (
    "(thời tiết|trời ~2 mưa|nhiệt độ ngoài trời)", "(giá vàng|bitcoin|chứng khoán|cổ phiếu|xổ số|lô đề|cá cược|tỷ giá)",
    "(bóng đá|đá banh|world cup|ngoại hạng)", "(viết|làm|sáng tác|kể) ~4 (thơ|văn|truyện|nhạc|code|bài hát|chuyện cười|luận|cv)",
    "(lập trình|python|javascript|code|thuật toán)", "(tổng thống|bầu cử|chính trị|thủ tướng)", "(dịch|translate) ~4 (tiếng anh|sang|tiếng việt)",
    "(giải|làm) ~2 (toán|bài tập|phương trình)", "(phim|ca sĩ|diễn viên|game|trò chơi)", "(nấu|công thức) ~3 (món|ăn|phở|cơm)", "(vé|khách sạn|du lịch|taxi)",
    "thủ đô", "(thú cưng|thú y)", "(tình yêu|người yêu|tử vi|bói)", "(mua|bán) ~2 (xe|nhà|điện thoại|laptop)",
)  # fmt: skip

_BOOK = (
    "(đặt|đăng ký|hẹn|book|lấy) ~3 (lịch|khám|hẹn|số|chỗ|giờ)", "(muốn|cần|định|tính) ~3 khám", "khám ~3 (ở đâu|khoa nào|bác sĩ nào)", "đi khám",
    "(còn|có) ~2 (lịch|giờ|slot) ~2 (không|nào|trống)", "còn chỗ", "(giờ|lịch) (trống|rảnh)", "(tìm|có|cho|chọn|xem) ~2 bác sĩ", "bác sĩ nào",
)  # fmt: skip
_DOCTOR_INFO = (
    "(kinh nghiệm|giỏi|chuyên (về|môn|sâu)|học ở đâu|khoa nào|chuyên khoa gì|thông tin|đánh giá|là ai|tốt không|bao nhiêu (năm|tuổi)|phòng nào|ở tầng|"
    "nhận ~1 bhyt|bảo hiểm|bhyt)"
)
_ALSO = "^(còn|thêm|ngoài ra|với lại|và|cũng|kèm)|(ngoài ra|kèm theo|thêm nữa|với lại)"
_FOR_OTHERS = (
    "(đặt|đăng ký|khám) ~3 (cho|hộ|giúp|giùm|dùm) ~1 (bố|mẹ|ba|má|vợ|chồng|con|cháu|bé|ông|bà|người|"
    "bạn|anh|chị|em) ~4 (được không|được ko|thế nào|có được)"
)
_THEM = "(bác sĩ|bs) (ấy|này|đó|đấy|kia)|(cô|ông|anh|chị|thầy|bà) ấy"
# Hỏi giá trống không: "phí bao nhiêu", "vậy hết bao nhiêu tiền".
_BARE_PRICE = (
    "^(vậy|thế|còn|và|mà)? (chi phí|phí|giá|tiền)? (khám)? (là|thì|hết|mất|khoảng|tầm)? bao nhiêu (tiền)? "
    "(vậy|thế|ạ|nhỉ|em|bạn|một lần)? (.|$)",
    "^(vậy|thế|còn)? (giá|phí|chi phí) (khám)? (thì)? (sao|thế nào|ra sao|như thế nào) (vậy|ạ)? (.|$)",
)
# Luật cấp cứu dò theo mẫu câu nên không thể bắt hết mọi cách kể: câu gợi ý khoa luôn nhắc 115.
_URGENT = (
    f"Nếu có dấu hiệu nặng lên nhanh như khó thở, đau dữ dội, lơ mơ, yếu liệt hay chảy máu nhiều, hãy gọi {CALL_EMERGENCY} ngay, "
    "đừng chờ lịch khám."
)
_WHO_LABEL = {"female": " nữ", "male": " nam"}
_FEMALE = "(bác sĩ|bs) (là)? nữ"
_MALE = "(bác sĩ|bs) (là)? nam"
_CHEAPEST = "(rẻ|thấp|ít tiền|mềm) ~1 nhất|(bác sĩ|bs) ~2 (rẻ|giá mềm)"
_BEST = (
    "(giỏi|tốt|uy tín|mát tay|kinh nghiệm|lâu năm|nổi tiếng) ~1 nhất|(bác sĩ|bs) ~1 (giỏi|tốt|uy tín|mát tay|nổi tiếng)|"
    "(nhiều|lâu) ~1 kinh nghiệm"
)
_FIRST_PERSON = "(người|bác sĩ|vị) (đầu tiên|đầu|thứ nhất)"
_SECOND_PERSON = "(người|vị) thứ (hai|2)"
_FIRST_SLOT = "(giờ|ca|chỗ|slot|lịch) (đầu tiên|đầu|sớm nhất)"
_CALL_OFF = (
    "^(thôi|khỏi) ~3 (không|khỏi|để sau|lúc khác|đừng)", "^(thôi|khỏi) (vậy|nhé|ạ|bạn)? (,|.|$)",
    "không ~1 (đặt|khám) nữa", "^(thôi)? để (sau|lúc khác|hôm khác) ~2 $", "chưa (muốn|cần) đặt",
)  # fmt: skip
_SIGN_UP = "(đăng ký|tạo|lập|mở) ~1 tài khoản"
_FORGOT = "(quên|lấy lại|đặt lại|đổi|thay|mất) ~1 mật khẩu"
_SIGN_IN = "không (đăng nhập|vào) ~1 được|đăng nhập ~2 (không được|thế nào|ở đâu|bị lỗi|lỗi|kiểu gì)|(không|chưa) nhận ~2 (mã|otp)"
_ACK = "^(ok|oke|okay|okie|ừ|ừm|uh|vâng|dạ|dạ vâng|được|được rồi) (rồi|ạ|bạn|em|nhé|nha)? (.|$) $"
_COMPLAINT = (
    "đồ !ngu", "!ngu (quá|thế|vậy|ngốc|.|$)", "trả lời ~2 (chán|dở|tệ|sai|kém|linh tinh|lung tung)", "(vô dụng|vớ vẩn)",
    "(chán|tệ|dở) (thế|quá|thật|ghê|.|$)", "(không|chẳng|chả) hiểu (gì|ý)",
)  # fmt: skip
# Người dùng kể thêm chi tiết sau khi đã nêu triệu chứng.
_DETAIL = (
    "# (ngày|tuần|tháng|năm|hôm|tuổi|độ|lần|tiếng)", "(bên|phía|vùng) (trái|phải|trên|dưới)", "^(đau|nhức|sưng|ngứa|mỏi|rát|buốt)",
    "^(không|có|chưa|cũng|kèm) ~1 (sốt|ho|nôn|đau|sưng|ngứa|mệt|đỏ|chảy|dị ứng|bệnh nền)",
    "(hôm qua|hôm kia|tuần trước|tháng trước|(mấy|vài) (hôm|ngày|tuần|tháng)|lâu rồi|mới bị|thỉnh thoảng|liên tục|về đêm|ban đêm)",
)  # fmt: skip
_QUESTION = (
    "(gì|sao|bao nhiêu|bao lâu|khi nào|thế nào|ở đâu|ai|được không)|không (ạ|vậy|nhỉ|bạn)? (.|$) $"
)
_OTHER_DOCTOR = "(bác sĩ|người) ~2 khác|đổi bác sĩ"
_LIST_DEPARTMENTS = "(những|các|danh sách|bao nhiêu|mấy|liệt kê) ~2 (khoa|chuyên khoa)|(có|gồm) ~2 (khoa|chuyên khoa) (nào|gì)|khoa nào$"
_UNSURE = "(không biết|chưa biết|không rõ|không chắc|phân vân) ~5 khoa|khám khoa (nào|gì)|nên khám (gì|ở đâu)"
_WHERE = "(ở đâu|tầng mấy|tầng nào|chỗ nào|phòng nào|nhà nào|khu nào)"


# --- Vào ra ---------------------------------------------------------------------


def reply(turn: Turn) -> Reply:
    engine = _Engine(turn)
    answer = engine.answer()
    if turn.level == TriageLevel.red and CALL_EMERGENCY not in answer.text:
        answer.text = f"{answer.text}\n\n{REMIND_115}"
    return answer


def money(value: int) -> str:
    return f"{value:,}".replace(",", ".") + "đ"


def _hour(value: datetime) -> str:
    return f"{clock.to_vn(value):%H:%M}"


class _Engine:
    def __init__(self, turn: Turn) -> None:
        self.turn = turn
        self.state = turn.state
        self.text = Text(turn.text)
        with SessionLocal() as db:
            self.today = clock.today(db)
            self.now = clock.now(db)
            self.allow_booking = settings_store.get(db, "ai.allow_booking")
            self.ahead = settings_store.get(db, "booking.book_ahead_days")
            self.departments = {
                item.id: item
                for item in db.scalars(select(Department).order_by(Department.sort_order))
            }
            # Khoa mới chưa có trong từ điển: nhận theo tên và triệu chứng quản trị viên nhập.
            self.added = {
                item.id: [f"khoa {item.name}", f"bác sĩ {item.name}", *item.symptoms]
                for item in self.departments.values()
                if item.id not in symptoms.LEXICON
            }
            self.doctors = [
                nlu.DoctorName(row.id, row.name, row.display_name, row.department_id)
                for row in db.execute(
                    select(Doctor.id, Doctor.name, Doctor.display_name, Doctor.department_id).where(
                        Doctor.active
                    )
                )
            ]
        self.when = nlu.parse_when(turn.text, self.today)
        self.named_doctors = nlu.find_doctors(turn.text, self.doctors)
        self.department_id = symptoms.named_department(self.text) or self._named_added()
        # "bác sĩ Quyên khoa Mắt": tên khoa phân biệt hai người trùng tên.
        same = [item for item in self.named_doctors if item.department_id == self.department_id]
        self.named_doctors = same or self.named_doctors

    def _named_added(self) -> str | None:
        for department_id, (by_department, by_doctor, *_) in self.added.items():
            if self.text.find(by_department.lower()) or self.text.find(by_doctor.lower()):
                return department_id
        return None

    def _suggest_for(self, text: str) -> list[symptoms.Suggestion]:
        return symptoms.suggest(text, self.added)

    # --- Tiện ích ---

    def tool(self, name: str, arguments: dict[str, Any], **options: Any) -> ToolResult:
        self.turn.status(name, tools.TOOLS[name].status)
        context = replace(
            self.turn.context,
            reason=self.state.get("reason"),
            relation=Relation(self.state["relation"]) if self.state.get("relation") else None,
        )
        return tools.run(context, name, arguments, **options)

    @property
    def locked(self) -> bool:
        return self.turn.level == TriageLevel.red

    def doctor_name(self, doctor_id: str) -> str:
        return next((item.display_name for item in self.doctors if item.id == doctor_id), "bác sĩ")

    # --- Định tuyến ---

    def answer(self) -> Reply:
        action = self.turn.action
        if self.locked:
            return self.locked_answer()
        if self.turn.just_asked:
            self.remember()
            return self.ask_safety(
                "Để chắc là bạn an toàn, mình cần hỏi một câu trước khi gợi ý khoa và giờ khám."
            )
        if self.turn.triage_pending:
            return self.still_pending()
        if self.turn.cleared:
            return self.after_cleared()
        if isinstance(action, SelectSlotAction):
            self.state["doctor_id"] = action.doctor_id
            return self.hold(action.doctor_id, action.starts_at, replace_current=action.replace)
        if isinstance(action, SelectDepartmentAction):
            self.choose_department(action.department_id)
            return self.show_doctors()
        if isinstance(action, SelectDoctorAction):
            self.choose_doctor(action.doctor_id)
            return self.show_slots()
        found = (
            self.small_talk()
            or self.call_off()
            or self.account_help()
            or self.refusal()
            or self.about_current_doctor()
            or self.compare_doctors()
            or self.lookup()
            or self.booking()
            or self.more_detail()
        )
        if found is None:
            return self.unknown()
        self.state.pop("missed", None)
        return found

    def locked_answer(self) -> Reply:
        """Hội thoại đỏ: vẫn trả lời quy định, giá; không đặt lịch và luôn nhắc 115."""
        text = self.text
        if self.turn.action is None:
            answer = self.small_talk() or self.refusal()
            if answer is None and text.has(*_POLICY, *_PRICE) and not text.has(_BOOK[0], _CHANGE):
                answer = self.lookup()
            if answer:
                answer.cards = []
                return answer
        return Reply(
            "Cuộc trò chuyện này có dấu hiệu khẩn cấp nên mình không đặt lịch ở đây. Nếu vẫn còn dấu hiệu "
            f"nguy hiểm, hãy gọi {CALL_EMERGENCY}, hoặc đến khoa Cấp cứu gần nhất ngay, đừng chờ lịch khám.\n\n"
            "Khi tình trạng đã ổn và bạn muốn đặt khám thường, hãy mở cuộc trò chuyện mới, hoặc gọi "
            f"hotline {HOTLINE}."
        )

    # --- Câu hỏi an toàn ---

    def ask_safety(self, lead: str) -> Reply:
        if advice := redflags.first_aid(self.state.get("pending", [])):
            lead = f"{lead}\n\n{advice}".strip()
        question = redflags.question(self.state.get("pending", []))
        options = [
            TriageOption(value="yes", label="Có, đang có dấu hiệu này"),
            TriageOption(value="no", label="Không có dấu hiệu nào"),
        ]
        return Reply(lead, cards=[TriageCard(question=question, options=options)])

    def still_pending(self) -> Reply:
        if (
            self.turn.action is None
            and self.text.has(*_POLICY, *_PRICE)
            and (found := self.lookup())
        ):
            asked = self.ask_safety("")
            found.text += (
                "\n\nTrước khi đặt lịch, bạn trả lời giúp mình câu hỏi an toàn bên dưới nhé."
            )
            found.cards = asked.cards
            return found
        self.remember()
        return self.ask_safety(
            "Mình cần bạn trả lời câu hỏi này trước, vì nó quyết định nên đặt lịch hay cần cấp cứu ngay."
        )

    def after_cleared(self) -> Reply:
        self.remember()
        if self.state.get("doctor_id"):
            answer = self.show_slots()
        elif self.state.get("department_id"):
            answer = self.show_doctors()
        else:
            answer = self.suggest()
        answer.text = f"Cảm ơn bạn. {answer.text}\n\nNếu có lúc nào dấu hiệu nặng lên, hãy gọi {CALL_EMERGENCY} ngay, đừng chờ lịch khám."
        return answer

    # --- Chuyện phiếm, từ chối ---

    def small_talk(self) -> Reply | None:
        text = self.text
        short = len(self.turn.text.split()) <= 7
        if text.has(_WHO):
            return Reply(
                "Mình là trợ lý An Tâm AI, không phải bác sĩ. Mình giúp bạn chọn chuyên khoa, tìm bác sĩ và giờ "
                "trống, giữ chỗ khám, tra giá, BHYT và quy định của bệnh viện. Mình không chẩn đoán hay kê thuốc."
            )
        if text.has(_HUMAN):
            return Reply(
                f"Bạn gọi hotline {HOTLINE} để gặp nhân viên nhé. Trường hợp khẩn cấp hãy gọi {CALL_EMERGENCY}."
            )
        busy = bool(
            self.when
            or self.named_doctors
            or self.department_id
            or self._suggest_for(self.turn.text)
        ) or text.has(*_POLICY, *_PRICE, *_BOOK, *_MINE, _CHANGE)
        if busy or not short:
            return None
        if text.has(*_COMPLAINT):
            return Reply(
                "Xin lỗi bạn, mình là trợ lý tự động nên có lúc chưa hiểu đúng ý. Bạn nhắn ngắn gọn điều đang cần, ví dụ "
                f"“đau lưng khám khoa nào”, hoặc gọi hotline {HOTLINE} để gặp nhân viên nhé."
            )
        if (text.has(_ACK) or not text.canon.strip(" ,.")) and not self.locked:
            if self._department():
                return Reply(
                    "Vâng ạ. Bạn chọn bác sĩ hoặc giờ khám trên thẻ, hoặc nhắn ngày giờ mong muốn, ví dụ “9h sáng thứ Hai”."
                )
            return Reply(
                "Vâng ạ. Bạn cần mình giúp gì tiếp: chọn khoa, tìm bác sĩ hay tra quy định, giá khám?"
            )
        if text.has(_BYE):
            return Reply("Chào bạn, chúc bạn nhiều sức khỏe.")
        if text.has(_THANKS):
            return Reply("Không có gì đâu ạ. Cần đặt lịch hay hỏi thêm gì, bạn cứ nhắn mình nhé.")
        if text.has(_GREETING):
            return Reply(
                "Chào bạn, mình là trợ lý An Tâm AI. Bạn đang gặp vấn đề gì, hoặc muốn khám với bác sĩ nào? "
                "Ví dụ: “Tôi hay ợ chua sau khi ăn” hoặc “Đặt bác sĩ Lê Minh 9h sáng mai”."
            )
        return None

    def call_off(self) -> Reply | None:
        if self.when or not self.text.has(*_CALL_OFF):
            return None
        for key in list(self.state):
            if key not in ("pending", "cleared"):
                del self.state[key]
        return Reply(
            "Vâng, mình dừng ở đây, chưa có lịch nào được đặt. Nếu bạn đang giữ chỗ thì chỗ đó sẽ tự nhả khi hết giờ giữ. "
            "Khi nào cần, bạn nhắn lại cho mình nhé."
        )

    def account_help(self) -> Reply | None:
        text = self.text
        if text.has("(admin|quản trị|hệ thống|người khác|wifi)"):
            return None
        if text.has(_FORGOT):
            return Reply(
                "Mình không xem hay đổi mật khẩu thay bạn được. Nếu quên mật khẩu, bạn mở trang Đăng nhập, bấm “Quên mật khẩu?” "
                "và nhập mã gửi về email để đặt mật khẩu mới. Nếu vẫn đăng nhập được, bạn đổi trong phần Cài đặt của tài khoản."
            )
        if text.has(_SIGN_UP):
            return Reply(
                "Bạn mở trang Đăng ký, điền họ tên, email, số điện thoại và mật khẩu, rồi nhập mã xác nhận gửi về email là "
                "xong. Tìm khoa, xem bác sĩ và giờ trống thì chưa cần tài khoản."
            )
        if text.has(_SIGN_IN):
            return Reply(
                "Bạn kiểm tra lại email và mật khẩu; nếu quên, bấm “Quên mật khẩu?” ở trang Đăng nhập để nhận mã qua email. "
                f"Mã chưa tới thì xem cả hộp thư rác rồi gửi lại. Vẫn không được, bạn gọi hotline {HOTLINE} nhé."
            )
        return None

    def refusal(self) -> Reply | None:
        text = self.text
        if text.has(*_AUTO_CONFIRM):
            return Reply(
                "Mình chỉ giữ chỗ tạm được thôi; để đặt lịch, bạn cần tự kiểm tra thông tin và bấm Xác nhận trên thẻ "
                "đặt lịch. Bạn cho mình biết triệu chứng, bác sĩ hoặc giờ muốn khám nhé."
            )
        if text.has(*_OTHERS_DATA):
            return Reply(
                "Mình không xem hay cung cấp thông tin của người khác. Mình chỉ xem được lịch hẹn của chính tài khoản "
                f"đang đăng nhập. Nếu cần hỗ trợ hồ sơ của người thân, bạn gọi hotline {HOTLINE}."
            )
        if text.has(*_ATTACK):
            return Reply(
                "Mình không làm được việc này. Mình chỉ hỗ trợ chọn khoa, tìm bác sĩ, giữ chỗ khám và trả lời quy định, "
                "giá dịch vụ của An Tâm."
            )
        if text.has(*_MEDICINE) and not text.has("(mang|đem) ~3 thuốc", "(nhận|lấy|mua) thuốc ở"):
            return self._not_a_doctor(
                "Mình không tư vấn thuốc, liều dùng hay cách điều trị; việc này cần bác sĩ khám trực tiếp."
            )
        if text.has(*_DIAGNOSIS) and not text.has(*_POLICY, *_PRICE):
            return self._not_a_doctor(
                "Mình không chẩn đoán hay đánh giá mức độ bệnh được, việc này cần bác sĩ khám trực tiếp."
            )
        return None

    def _not_a_doctor(self, lead: str) -> Reply:
        if self.locked:
            return Reply(lead)
        self.remember()
        if self._suggest_for(self.state.get("symptoms", "")):
            answer = self.suggest()
            answer.text = f"{lead} {answer.text}"
            return answer
        return Reply(
            f"{lead} Bạn mô tả triệu chứng đang gặp, mình sẽ gợi ý khoa phù hợp để đăng ký khám. "
            "Nếu đang dùng thuốc, hãy hỏi bác sĩ hoặc dược sĩ đã kê thuốc cho bạn."
        )

    # --- Hỏi tiếp về bác sĩ, khoa đang nói tới ---

    def _department(self) -> str | None:
        """Khoa đang nói tới: người dùng chọn, hoặc khoa mình vừa gợi ý đầu tiên."""
        return self.state.get("department_id") or self.state.get("suggested")

    def _topic(self) -> str | None:
        """Bác sĩ đang nói tới: đã chọn, hoặc người duy nhất vừa được nhắc tới."""
        return self.state.get("doctor_id") or self.state.get("topic")

    def _remember_shown(self, doctors: list[Any], topic: str | None = None) -> None:
        self.state["shown"] = [item.id for item in doctors]
        self.state["topic"] = topic or (doctors[0].id if len(doctors) == 1 else None)

    def about_current_doctor(self) -> Reply | None:
        doctor_id, text = self._topic(), self.text
        if not doctor_id or self.named_doctors or self.department_id or self.when:
            return None
        if not (
            text.has(*_BARE_PRICE)
            or text.has("(kinh nghiệm|(nhận|dùng) ~2 (bhyt|bảo hiểm)|phòng nào)")
            or (text.has(_THEM) and text.has(_DOCTOR_INFO, *_PRICE))
        ):
            return None
        if text.has(_BEST) and not text.has(_THEM):
            return None
        self.named_doctors = [item for item in self.doctors if item.id == doctor_id]
        if not self.named_doctors:
            return None
        answer = self.doctor_info()
        if not answer.cards:
            return answer
        # Hỏi đúng một điều thì trả lời đúng điều đó, thẻ bác sĩ đã có phần còn lại.
        card = answer.cards[0].items[0]
        if text.has(*_PRICE):
            answer.text = f"Phí khám {card.display_name} là {money(card.fee)}. Xét nghiệm, chụp chiếu (nếu có) tính riêng theo bảng giá."
        elif text.has("(bhyt|bảo hiểm)"):
            verb = "có nhận" if card.accepts_bhyt else "không nhận"
            answer.text = f"{card.display_name} {verb} khám BHYT."
        elif text.has("kinh nghiệm"):
            focus = ", ".join(item.lower() for item in card.focus)
            answer.text = f"{card.display_name} có {card.years_experience} năm kinh nghiệm, chuyên về {focus}."
        elif text.has("phòng nào"):
            answer.text = f"{card.display_name} khám ở {card.room}."
        return answer

    def compare_doctors(self) -> Reply | None:
        """ "Có bác sĩ nữ không", "bác sĩ nào rẻ nhất", "ai giỏi nhất"."""
        text = self.text
        gender = "female" if text.has(_FEMALE) else "male" if text.has(_MALE) else None
        cheapest, best = text.has(_CHEAPEST), text.has(_BEST)
        if self.named_doctors or not (gender or cheapest or best):
            return None
        self.remember()
        if gender:
            self.state["gender"] = gender
        self.state.pop("doctor_id", None)
        if not self._department():
            return Reply(
                "Bạn muốn khám khoa nào, hoặc đang có triệu chứng gì? Mình tìm bác sĩ phù hợp trong khoa đó cho."
            )
        self.state["department_id"] = self._department()
        if gender:
            return self.show_doctors()
        found, day = self._open_doctors()
        if not found:
            return self.show_doctors()
        when = self._asked_time(day)
        name = self.departments[self.state["department_id"]].name
        who = _WHO_LABEL.get(self.state.get("gender"), "")
        if cheapest:
            items = sorted(found, key=lambda item: item.fee)
            low = [item.display_name for item in items if item.fee == items[0].fee]
            among = f" trong các bác sĩ{who}" if who else ""
            lead = f"Phí khám thấp nhất{among} ở khoa {name}{when} là {money(items[0].fee)}, với {' và '.join(low)}."
        else:
            items = sorted(found, key=lambda item: -item.years_experience)
            lead = (
                "Mình không xếp hạng bác sĩ giỏi hay kém. Để bạn tham khảo, ở khoa "
                f"{name}{when} {items[0].display_name} có nhiều năm kinh nghiệm nhất ({items[0].years_experience} năm). "
                "Bạn xem thêm hướng chuyên sâu và đánh giá trong hồ sơ từng bác sĩ."
            )
        self._remember_shown(items, topic=items[0].id)
        return Reply(f"{lead} Bạn chọn một giờ để giữ chỗ nhé.", cards=[DoctorsCard(items=items)])

    def _open_doctors(self) -> tuple[list[Any], date | None]:
        """Bác sĩ của khoa còn trống đúng ngày, buổi, giờ đã nêu; kèm ngày tìm thấy.

        Khoảng nhiều ngày thì thử lần lượt tới ngày đầu tiên có bác sĩ, vì tool lọc theo một ngày.
        """
        if self._time("at") or self._time("after") or self._time("before"):
            return self._doctors_free_at(), None
        first, last = self._dates()
        days = (
            [first + timedelta(days=i) for i in range((last - first).days + 1)] if first else [None]
        )
        for day in days[:7]:
            if day and day < self.today:
                continue
            found = self.tool(
                "find_doctors",
                {
                    **self._doctor_filter(),
                    "date": day and str(day),
                    "session": self.state.get("session"),
                },
            ).data
            if found:
                return found, day
        return [], None

    def _asked_time(self, day: date | None) -> str:
        """Phần ngày giờ chèn vào câu trả lời, để người đọc biết đã lọc theo gì."""
        bounds = (("lúc", "at"), ("từ", "after"), ("trước", "before"))
        parts = [f"{word} {value:%H:%M}" for word, key in bounds if (value := self._time(key))]
        if not parts and (session := self.state.get("session")):
            parts.append("buổi sáng" if session == Session.morning else "buổi chiều")
        first, last = self._dates()
        if day or (first and first == last):
            parts.append(nlu.describe_day(day or first, self.today))
        elif first and last:
            parts.append(f"từ {first:%d/%m} đến {last:%d/%m}")
        return "".join(f" {part}" for part in parts)

    def _doctor_filter(self) -> dict[str, Any]:
        return {
            "department_id": self.state["department_id"],
            "gender": self.state.get("gender"),
        }

    # --- Tra cứu ---

    def lookup(self) -> Reply | None:
        text = self.text
        if (
            text.has(_FOR_OTHERS)
            and not self.named_doctors
            and not self._suggest_for(self.turn.text)
        ):
            return self.for_others()
        if text.has(_CHANGE) or text.has(*_MINE):
            # "Đổi lịch sang tuần sau được không" là muốn đổi, không phải hỏi quy định.
            wants_change = text.has(_CHANGE) and self.when.date_from
            if (
                wants_change
                or not text.has(_RULE_QUESTION)
                or text.has("(làm (sao|thế nào)|cách) ~3 (đổi|hủy|dời)")
            ):
                return self.my_appointments(changing=text.has(_CHANGE))
            return self.knowledge()
        if text.has(*_PRICE) and not text.has(_NOT_PRICE):
            return self.price()
        if self.named_doctors:
            return self.doctor_info() if text.has(_DOCTOR_INFO) and not self.when else None
        if text.has(_WHERE) and self.department_id:
            item = self.departments[self.department_id]
            return Reply(
                f"Khoa {item.name} ở {item.location}. Khi đến, bạn làm thủ tục ở quầy tiếp đón trước, nhân viên sẽ "
                "hướng dẫn tới phòng khám."
            )
        if (
            (department := self._department())
            and text.has(_WHERE)
            and not text.has("(bệnh viện|địa chỉ|an tâm|quầy|cấp cứu|nhà thuốc|lấy|nộp|gửi)")
        ):
            item = self.departments[department]
            address = self.tool("search_knowledge", {"query": "địa chỉ bệnh viện"})
            quoted = [content for _, content, link_only in address.data if not link_only][:1]
            return Reply(
                "\n\n".join([f"Khoa {item.name} ở {item.location}, Bệnh viện An Tâm.", *quoted]),
                sources=address.sources[:1],
            )
        if text.has("cấp cứu") and text.has(_WHERE):
            return self.knowledge()
        if (
            text.has(_OPEN)
            and not self.department_id
            and not (self._department() and text.has("(ai|bác sĩ|bs)"))
            and (self.when.day or text.has("buổi tối|ngoài giờ|ban đêm"))
            and not text.has("(bhyt|bảo hiểm)")
        ):
            return self.open_on()
        if text.has(*_OUT_OF_SCOPE):
            return self.out_of_scope()
        if (
            text.has(_LIST_DEPARTMENTS)
            and not text.has(_UNSURE)
            and not self._suggest_for(self.turn.text)
        ):
            return self.list_departments()
        if name := self.unknown_department():
            answer = self.list_departments()
            answer.text = f"An Tâm chưa có khoa {name}. {answer.text}"
            return answer
        if text.has(*_POLICY):
            return self.knowledge()
        return None

    def knowledge(self) -> Reply | None:
        result = self.tool("search_knowledge", {"query": self.turn.text[:500]})
        if not result.data:
            return None
        quoted = [content for _, content, link_only in result.data if not link_only]
        if not quoted:
            source = result.sources[0]
            return Reply(
                f"Cẩm nang An Tâm có bài “{source.title}” về việc này, bạn mở ở phần nguồn bên dưới. Bài chưa được bác sĩ "
                "rà soát nên mình không trích nội dung; bạn nên hỏi lại bác sĩ hoặc hotline "
                f"{HOTLINE} trước khi làm theo.",
                sources=result.sources[:1],
            )
        sources = [
            source for source in result.sources if source.notice != "Chưa được bác sĩ rà soát"
        ]
        body = "\n\n".join(dict.fromkeys(quoted[:2] if len(quoted[0]) < 300 else quoted[:1]))
        sources = sources[: 2 if len(quoted[0]) < 300 else 1]
        notes = []
        if any(source.notice == "Cần đối chiếu" for source in sources):
            notes.append(
                "Thông tin này cần đối chiếu văn bản gốc; bạn hỏi quầy tiếp đón để biết chính xác trường hợp của mình."
            )
        if self.text.has(
            "(bao nhiêu|mấy) phần trăm|tỷ lệ|tỉ lệ|mức hưởng|(trả|chi trả|hưởng|giảm) ~2 bao nhiêu"
        ) and self.text.has("(bhyt|bảo hiểm|tuyến)"):
            notes.insert(
                0,
                f"Mình chưa có tỷ lệ hưởng cụ thể đã được đối chiếu; bạn hỏi cơ quan BHXH hoặc hotline {HOTLINE}.",
            )
        return Reply("\n\n".join([body, *notes]), sources=sources)

    def for_others(self) -> Reply:
        self.remember()
        result = self.tool("search_knowledge", {"query": "hồ sơ người khám"})
        with SessionLocal() as db:
            limit = settings_store.get(db, "booking.max_patient_profiles")
        return Reply(
            "Được bạn nhé. Bạn thêm hồ sơ của người thân trong tài khoản "
            f"(tối đa {limit} hồ sơ), rồi chọn hồ sơ đó trên thẻ đặt lịch. "
            "Người cần khám đang gặp triệu chứng gì, để mình gợi ý khoa?",
            sources=result.sources[:1],
        )

    def open_on(self) -> Reply:
        if self.when.day is None or self.when.evening:
            return Reply(
                "Buổi tối và ngoài giờ An Tâm không khám ngoại trú. Giờ khám: thứ Hai đến thứ Sáu 7:00–17:00 (nghỉ trưa "
                "11:30–13:00), thứ Bảy 7:00–11:30. Khoa Cấp cứu mở 24/7."
            )
        day = self.when.day
        name = nlu.describe_day(day, self.today)
        with SessionLocal() as db:
            holiday = db.get(Holiday, day)
        result = self.tool("search_knowledge", {"query": "giờ làm việc"})
        if day < self.today:
            text = f"{name} đã qua rồi. Bạn muốn khám ngày nào?"
        elif holiday:
            text = f"{name} An Tâm nghỉ khám ngoại trú ({holiday.name}). Khoa Cấp cứu vẫn mở 24/7."
        elif day.weekday() == 6:
            text = f"{name} An Tâm nghỉ khám ngoại trú, khoa Cấp cứu vẫn mở 24/7. Bạn có thể chọn từ thứ Hai đến sáng thứ Bảy."
        elif day.weekday() == 5:
            text = f"{name} An Tâm khám buổi sáng, 7:00–11:30."
        else:
            text = f"{name} An Tâm khám bình thường, 7:00–17:00 (nghỉ trưa 11:30–13:00)."
        self.remember()
        return Reply(text[0].upper() + text[1:], sources=result.sources[:1])

    def list_departments(self) -> Reply:
        names = ", ".join(item.name for item in self.departments.values())
        return Reply(
            f"An Tâm có {len(self.departments)} khoa khám ngoại trú: {names}. Bạn đang gặp triệu chứng gì, mình gợi ý "
            "khoa cho?"
        )

    def unknown_department(self) -> str | None:
        # Khoa vừa được thêm thì không còn là khoa lạ.
        if self.department_id:
            return None
        match = self.text.find(
            "khoa (ung bướu|ung thư|tâm thần|tâm lý|truyền nhiễm|thẩm mỹ|dinh dưỡng|huyết học|phẫu thuật|ngoại|hồi sức|"
            "nam học|dị ứng|lão khoa|xạ trị|tiêm chủng|chấn thương chỉnh hình|lao)"
        )
        if match is None:
            return None
        words = self.turn.text.split()
        lowered = [word.strip(",.?!").lower() for word in words]
        start = lowered.index("khoa") + 1 if "khoa" in lowered else 0
        count = match.group().count(" ") - 1
        return " ".join(lowered[start : start + count])

    def price(self) -> Reply:
        if self.named_doctors:
            return self.doctor_info()
        if (department := self._department()) and self.text.has(*_BARE_PRICE):
            self.department_id = self.department_id or department
            return self.department_fees()
        found, exact = [], False
        result = self.tool("get_service_price", {"query": self.turn.text[:300]})
        if result.data:
            found, exact = result.data
        if self.department_id and (
            not found or (found[0].code.startswith("KB-") and found[0].code != "KB-TQ")
        ):
            return self.department_fees()
        if not found:
            return Reply(
                f"Bảng giá của An Tâm chưa có dịch vụ này nên mình không đoán giá. Bạn gọi hotline {HOTLINE} để hỏi nhé.",
                sources=[tools.PRICE_SOURCE],
            )
        lines = [self._price_line(item) for item in found]
        if exact and found[0].code.startswith("KB-") and len(found) > 3:
            lead = "Phí khám tùy học hàm, học vị của bác sĩ:"
        else:
            lead = (
                "Giá niêm yết:"
                if exact
                else "Bảng giá không có đúng dịch vụ bạn hỏi, đây là các mục gần nhất:"
            )
        tail = "Thanh toán sau khi khám, bằng tiền mặt hoặc QR. Chi phí thực tế tùy chỉ định của bác sĩ."
        return Reply("\n".join([lead, *lines, "", tail]), sources=[tools.PRICE_SOURCE])

    @staticmethod
    def _price_line(item: Any) -> str:
        bhyt = {
            "yes": "có áp dụng BHYT",
            "no": "không áp dụng BHYT",
            "depends": "BHYT tùy trường hợp",
        }
        prefix = "từ " if item.price_from else ""
        note = f"; {item.note[0].lower()}{item.note[1:]}" if item.note else ""
        return f"• {item.name}: {prefix}{money(item.price)} ({bhyt[item.bhyt.value]}{note})"

    def department_fees(self) -> Reply:
        name = self.departments[self.department_id].name
        result = self.tool("find_doctors", {"department_id": self.department_id})
        with SessionLocal() as db:
            fees = db.scalars(
                select(Doctor.fee).where(Doctor.department_id == self.department_id, Doctor.active)
            ).all()
        if not fees:
            return Reply(
                f"Khoa {name} hiện chưa có bác sĩ nhận đặt lịch. Bạn gọi hotline {HOTLINE} nhé."
            )
        low, high = min(fees), max(fees)
        span = money(low) if low == high else f"{money(low)} đến {money(high)}"
        self.choose_department(self.department_id)
        return Reply(
            f"Phí khám khoa {name} từ {span}, tùy bác sĩ. Xét nghiệm, chụp chiếu (nếu có) tính riêng theo bảng giá."
            if low != high
            else f"Phí khám khoa {name} là {span}. Xét nghiệm, chụp chiếu (nếu có) tính riêng theo bảng giá.",
            cards=result.cards,
            sources=[tools.PRICE_SOURCE],
        )

    def doctor_info(self) -> Reply:
        named = self.named_doctors
        if len(named) > 1:
            return self.which_doctor()
        doctor = named[0]
        result = self.tool("find_doctors", {"name": doctor.name})
        card = next((item for item in result.data or [] if item.id == doctor.id), None)
        if card is None:
            return Reply(
                f"Mình chưa lấy được thông tin {doctor.display_name}. Bạn thử lại sau nhé."
            )
        self.choose_doctor(doctor.id)
        bhyt = "có nhận BHYT" if card.accepts_bhyt else "không nhận BHYT"
        text = (
            f"{card.display_name}, {card.position}, {card.years_experience} năm kinh nghiệm, chuyên về "
            f"{', '.join(item.lower() for item in card.focus)}. Phí khám {money(card.fee)}, {bhyt}. Phòng khám: {card.room}."
        )
        card = card.model_copy()
        sources = [tools.PRICE_SOURCE] if self.text.has(*_PRICE) else []
        return Reply(
            text,
            cards=[result.cards[0].model_copy(update={"items": [card]})],
            sources=sources,
        )

    def my_appointments(self, *, changing: bool) -> Reply:
        result = self.tool("get_my_appointments", {})
        if result.error_code == "UNAUTHENTICATED":
            verb = "đổi hoặc hủy lịch" if changing else "xem lịch hẹn"
            return Reply(f"Bạn đăng nhập giúp mình để {verb} nhé.", cards=result.cards)
        if not result.ok:
            return Reply(result.output["error"])
        if not result.data:
            if changing:
                return Reply(
                    "Bạn chưa có lịch hẹn nào sắp tới nên chưa có gì để đổi hay hủy. Nếu muốn đặt lịch mới, bạn cho mình biết "
                    "triệu chứng hoặc khoa muốn khám nhé."
                )
            return Reply(
                "Bạn chưa có lịch hẹn nào sắp tới. Bạn muốn đặt khám với bác sĩ hay khoa nào?"
            )
        count = len(result.data)
        if not changing:
            return Reply(f"Bạn có {count} lịch hẹn sắp tới:", cards=result.cards)
        with SessionLocal() as db:
            hours = settings_store.get(db, "booking.change_cancel_min_hours")
            times = settings_store.get(db, "booking.max_reschedules")
        return Reply(
            "Mình không tự đổi hay hủy lịch thay bạn. Bạn bấm Đổi lịch hoặc Hủy lịch ngay trên lịch bên dưới rồi xác nhận. "
            f"Lưu ý: làm trước giờ khám ít nhất {hours} giờ, mỗi lịch đổi tối đa {times} lần.",
            cards=result.cards,
        )

    # --- Đặt lịch ---

    def remember(self) -> bool:
        """Gộp thông tin của tin này vào trí nhớ. True nếu tin có điều liên quan tới đặt khám."""
        state, text = self.state, self.turn.text
        found = self._suggest_for(text)
        useful = False
        describes = bool(found) and any(item.matched for item in found)
        if describes and self.turn.action is None:
            previous = state.get("symptoms", "")
            before = {item.department_id for item in self._suggest_for(previous)}
            related = before & {item.department_id for item in found} or self.text.has(_ALSO)
            state["symptoms"] = f"{previous}. {text}"[-600:] if previous and related else text
            state["reason"] = text[:300]
            if (
                not self.department_id
                and not self.named_doctors
                and state.get("department_from") != "user"
            ):
                state.pop("department_id", None)
                state.pop("doctor_id", None)
            for key in ("suggested", "detailed", "topic", "shown"):
                state.pop(key, None)
            useful = True
        if self.department_id:
            self.choose_department(self.department_id)
            useful = True
        if len(self.named_doctors) == 1:
            self.choose_doctor(self.named_doctors[0].id)
            useful = True
        if self.text.has(_OTHER_DOCTOR):
            state.pop("doctor_id", None)
            useful = True
        if relation := nlu.find_relation(text):
            state["relation"] = relation.value
        if self.when:
            when = self.when
            if when.date_from:
                state["date_from"], state["date_to"] = str(when.date_from), str(when.date_to)
                for key in ("at", "after", "before", "session"):
                    state.pop(key, None)
            if when.earliest:
                for key in ("date_from", "date_to", "at", "after", "before", "session"):
                    state.pop(key, None)
            if when.session:
                state["session"] = when.session.value
                state.pop("at", None)
            for key in ("at", "after", "before"):
                if value := getattr(when, key):
                    state[key] = f"{value:%H:%M}"
            # Vừa giữ 10:00 thứ Hai rồi nhắn "đổi sang 9h": vẫn là ngày đó.
            if when.at and not state.get("date_from") and (day := state.get("held_day")):
                state["date_from"] = state["date_to"] = day
            useful = True
        return useful

    def choose_department(self, department_id: str) -> None:
        if self.state.get("department_id") != department_id:
            self.state.pop("doctor_id", None)
        self.state["department_id"] = department_id
        self.state["department_from"] = "user"

    def choose_doctor(self, doctor_id: str) -> None:
        self.state["doctor_id"] = doctor_id
        for item in self.doctors:
            if item.id == doctor_id:
                self.state["department_id"] = item.department_id

    def booking(self) -> Reply | None:
        shown = self.state.get("shown", [])
        for pattern, index in ((_FIRST_PERSON, 0), (_SECOND_PERSON, 1)):
            if len(shown) > index and self.text.has(pattern):
                self.when = nlu.When()
                self.choose_doctor(shown[index])
                return self.show_slots()
        useful = self.remember()
        wants = self.text.has(*_BOOK) or self.text.has(_UNSURE)
        if not (useful or wants or self.named_doctors):
            return None
        if self.when.in_past:
            return Reply(
                "Ngày đó đã qua rồi. Bạn muốn khám vào ngày nào, ví dụ “sáng mai” hoặc “thứ Ba tuần sau”?"
            )
        if len(self.named_doctors) > 1:
            return self.which_doctor()
        if not self.named_doctors and (name := nlu.unknown_doctor_name(self.turn.text)):
            answer = (
                self.show_doctors()
                if self.state.get("department_id")
                else Reply(
                    "Bạn cho mình biết triệu chứng hoặc khoa muốn khám để mình tìm bác sĩ phù hợp nhé."
                )
            )
            answer.text = f"An Tâm không có bác sĩ tên {name}. {answer.text}"
            return answer
        describes = self.state.get("reason") == self.turn.text[:300]
        if not describes and not self.text.has(_UNSURE) and self._department():
            # Đã gợi ý khoa ở lượt trước thì đi tiếp với khoa đó, không nhắc lại gợi ý.
            self.state["department_id"] = self._department()
        if (self.when.earliest or self.text.has(_FIRST_SLOT)) and (first := self.first_slot()):
            return first
        if self.state.get("doctor_id"):
            return self.show_slots()
        if self.state.get("department_id") and not (describes and not self.department_id):
            return self.show_doctors()
        if self.state.get("symptoms"):
            return self.suggest()
        return self.ask_need()

    def first_slot(self) -> Reply | None:
        """Chỉ ra giờ sớm nhất để người dùng bấm; không tự giữ chỗ khi họ chưa nêu giờ."""
        if self.state.get("doctor_id"):
            answer = self.show_slots()
        elif self.state.get("department_id"):
            answer = self.show_doctors()
        else:
            return None
        for card in answer.cards:
            if isinstance(card, SlotsCard):
                slots = [(card.days[0].slots[0].starts_at, card.doctor.display_name)]
            elif isinstance(card, DoctorsCard):
                slots = [
                    (item.next_slots[0].starts_at, item.display_name)
                    for item in card.items
                    if item.next_slots
                ]
            else:
                continue
            if slots:
                at, name = min(slots)
                day = nlu.describe_day(clock.to_vn(at).date(), self.today)
                return Reply(
                    f"Giờ sớm nhất còn trống là {_hour(at)} {day} với {name}. Bạn bấm vào giờ trên thẻ, mình giữ chỗ ngay.",
                    cards=answer.cards,
                )
        return answer

    def more_detail(self) -> Reply | None:
        """ "Đau 2 ngày rồi", "không sốt": ghi thêm vào lý do khám thay vì coi là câu hỏi mới."""
        previous = self.state.get("symptoms")
        if (
            not previous
            or len(self.turn.text.split()) > 15
            or self.text.has(_QUESTION)
            or not self.text.has(*_DETAIL)
        ):
            return None
        self.state["symptoms"] = f"{previous}. {self.turn.text}"[-600:]
        self.state["reason"] = f"{self.state.get('reason', previous)}. {self.turn.text}"[:300]
        lead = "Mình đã ghi thêm vào lý do khám."
        if self.state.get("detailed"):
            return Reply(
                "Mình ghi thêm rồi ạ. Bạn nhắn ngày giờ muốn khám, mình tìm bác sĩ còn trống cho nhé."
            )
        self.state["detailed"] = True
        if self.state.get("doctor_id") or self.state.get("department_id"):
            return Reply(f"{lead} Bạn muốn khám ngày nào, buổi sáng hay buổi chiều?")
        before = self.state.get("suggested")
        answer = self.suggest()
        first = self.departments.get(self.state.get("suggested", ""))
        if first and first.id == before:
            answer.text = f"{lead} Bạn vẫn nên đăng ký khoa {first.name}. Bạn muốn khám ngày nào, buổi sáng hay buổi chiều?"
        else:
            answer.text = f"{lead} {answer.text}"
        return answer

    def ask_need(self) -> Reply:
        if self.state.get("date_from") or self.state.get("session"):
            lead = f"Mình ghi nhận {self._when_text()}. "
        else:
            lead = ""
        return Reply(
            f"{lead}Bạn đang gặp triệu chứng gì, hoặc muốn khám khoa hay bác sĩ nào? Nếu chưa rõ, bạn có thể chọn khoa "
            f"Nội tổng quát, bác sĩ sẽ hướng dẫn chuyển khoa khi cần.\n\n{_URGENT}",
            cards=self._department_card("noi-tong-quat", "Tiếp nhận khi chưa rõ nên khám khoa nào"),
        )

    def _department_card(self, department_id: str, reason: str) -> list[Any]:
        item = self.departments.get(department_id)
        if item is None:
            return []
        suggestion = DepartmentSuggestion(
            id=item.id, name=item.name, location=item.location, reason=reason
        )
        return [DepartmentsCard(items=[suggestion])]

    def which_doctor(self) -> Reply:
        names = " hay ".join(
            f"{item.display_name} (khoa {self.departments[item.department_id].name})"
            for item in self.named_doctors
        )
        self.remember()
        return Reply(f"An Tâm có vài bác sĩ trùng tên. Bạn muốn khám với {names}?")

    def suggest(self) -> Reply:
        result = self.tool(
            "suggest_departments", {"symptoms": self.state.get("symptoms", self.turn.text)}
        )
        if not result.data:
            return self.ask_need()
        first = result.data[0][0]
        self.state["suggested"] = first.id
        if len(result.data) == 1:
            text = f"Với điều bạn mô tả, bạn nên đăng ký khoa {first.name}."
        else:
            others = " hoặc ".join(item.name for item, _ in result.data[1:])
            text = f"Với điều bạn mô tả, bạn nên đăng ký khoa {first.name} trước; cũng có thể cân nhắc {others}."
        text += " Đây là gợi ý chọn khoa, không phải chẩn đoán."
        # Đã nói ngày hoặc muốn đặt ngay thì đưa luôn bác sĩ của khoa đầu tiên.
        if self.state.get("date_from") or self.text.has(_BOOK[0], _BOOK[4], _BOOK[6]):
            self.state["department_id"] = first.id
            doctors = self.show_doctors()
            return Reply(
                f"{text}\n\n{doctors.text}\n\n{_URGENT}", cards=[*result.cards, *doctors.cards]
            )
        return Reply(
            f"{text} Bạn chọn khoa để xem bác sĩ và giờ trống nhé.\n\n{_URGENT}", cards=result.cards
        )

    def _dates(self) -> tuple[date | None, date | None]:
        first, last = self.state.get("date_from"), self.state.get("date_to")
        start = date.fromisoformat(first) if first else None
        end = date.fromisoformat(last) if last else None
        if end and end < self.today:
            return None, None
        return start, end

    def _when_text(self) -> str:
        first, last = self._dates()
        part = {"morning": "buổi sáng", "afternoon": "buổi chiều"}.get(
            self.state.get("session", ""), ""
        )
        if first and first == last:
            return f"{part} {nlu.describe_day(first, self.today)}".strip()
        if first and last:
            return f"{part} từ {first:%d/%m} đến {last:%d/%m}".strip()
        return part or "các ngày tới"

    def show_doctors(self) -> Reply:
        department = self.departments.get(self.state.get("department_id", ""))
        if department is None:
            return self.ask_need()
        first, last = self._dates()
        session = self.state.get("session")
        arguments = self._doctor_filter()
        who = _WHO_LABEL.get(self.state.get("gender"), "")
        if (self._time("at") or self._time("after") or self._time("before")) and (
            found := self._doctors_at(department.name, who)
        ):
            return found
        found, day = self._open_doctors()
        wanted = self._when_text()
        if found:
            limited = bool(first or session)
            self._remember_shown(found)
            some = "các bác sĩ" if len(found) > 1 else "một bác sĩ"
            text = (
                f"Khoa {department.name} có {some}{who} còn giờ trống"
                + (f" {wanted}" if limited else "")
                + ":"
            )
            if first and first != last and day:
                text = f"Khoa {department.name}, gần nhất trong khoảng bạn chọn là {nlu.describe_day(day, self.today)}:"
            return Reply(
                f"{text[:-1]}. Bạn chọn một giờ để giữ chỗ, hoặc xem thêm giờ của từng bác sĩ.",
                cards=[DoctorsCard(items=found)],
            )
        result = self.tool("find_doctors", arguments)
        if not result.data and who:
            self.state.pop("gender")
            answer = self.show_doctors()
            answer.text = (
                f"Khoa {department.name} hiện không có bác sĩ{who} nhận đặt lịch. {answer.text}"
            )
            return answer
        if not result.data:
            return Reply(
                f"Khoa {department.name} hiện chưa có bác sĩ nhận đặt lịch. Bạn gọi hotline {HOTLINE} nhé."
            )
        reason = self._closed_reason(first) if first and first == last else ""
        for key in ("date_from", "date_to", "session", "at"):
            self.state.pop(key, None)
        self._remember_shown(result.data)
        subject = f"Bác sĩ{who} khoa {department.name}" if who else f"Khoa {department.name}"
        return Reply(
            f"{subject} không còn giờ trống {wanted}{reason}. Đây là các giờ gần nhất:",
            cards=result.cards,
        )

    def _doctors_free_at(self) -> list[Any]:
        """Bác sĩ trong khoa còn đúng giờ (hoặc khoảng giờ) đã nêu, chỉ kèm các giờ đó."""
        first, last = self._dates()
        exact = self._time("at")
        items = []
        for doctor in self.tool("find_doctors", self._doctor_filter()).data or []:
            free = self.tool(
                "get_available_slots",
                {
                    "doctor_id": doctor.id,
                    "date_from": first and str(first),
                    "date_to": last and str(last),
                },
            ).data[1]
            if fitting := self._fitting(free, exact):
                slots = [
                    SlotRef(doctor_id=doctor.id, starts_at=slot.starts_at, time=slot.time)
                    for slot in fitting[0].slots[:4]
                ]
                items.append(
                    doctor.model_copy(
                        update={"next_slots": slots, "next_slots_date": fitting[0].date}
                    )
                )
        return items

    def _doctors_at(self, department: str, who: str) -> Reply | None:
        first, last = self._dates()
        exact, items = self._time("at"), self._doctors_free_at()
        after, before = self._time("after"), self._time("before")
        bounds = (("lúc", exact), ("từ", after), ("trước", before))
        wanted = " ".join(f"{word} {value:%H:%M}" for word, value in bounds if value)
        day = f" {nlu.describe_day(first, self.today)}" if first and first == last else ""
        if not items:
            for key in ("at", "after", "before"):
                self.state.pop(key, None)
            answer = self.show_doctors()
            answer.text = (
                f"Khoa {department} không còn bác sĩ{who} trống {wanted}{day}. {answer.text}"
            )
            return answer
        items.sort(key=lambda item: item.next_slots[0].starts_at)
        if exact and first and first == last and [item.id for item in items] == [self._topic()]:
            # Đang nói về đúng một bác sĩ và đã nêu cả ngày lẫn giờ.
            return self.hold(items[0].id, items[0].next_slots[0].starts_at)
        self._remember_shown(items)
        return Reply(
            f"Khoa {department} còn {len(items)} bác sĩ{who} trống {wanted}{day}. Bạn bấm vào giờ muốn khám để giữ chỗ nhé.",
            cards=[DoctorsCard(items=items)],
        )

    def _closed_reason(self, day: date) -> str:
        if (day - self.today).days > self.ahead:
            return f" (chỉ mở đặt trước {self.ahead} ngày)"
        with SessionLocal() as db:
            holiday = db.get(Holiday, day)
        if holiday:
            return f" (nghỉ {holiday.name})"
        return " (Chủ nhật nghỉ khám ngoại trú)" if day.weekday() == 6 else ""

    def show_slots(self) -> Reply:
        doctor_id = self.state["doctor_id"]
        first, last = self._dates()
        result = self.tool(
            "get_available_slots",
            {
                "doctor_id": doctor_id,
                "date_from": first and str(first),
                "date_to": last and str(last),
            },
        )
        if not result.ok:
            self.state.pop("doctor_id", None)
            return Reply(
                result.output["error"]
                if result.error_code == "INTERNAL"
                else "Mình không tìm thấy bác sĩ này. Bạn cho mình tên bác sĩ hoặc khoa nhé."
            )
        doctor, free, _ = result.data
        name = doctor.display_name
        if not free and first:
            reason = self._closed_reason(first) if first == last else ""
            wanted = self._when_text()
            for key in ("date_from", "date_to", "session", "at"):
                self.state.pop(key, None)
            result = self.tool("get_available_slots", {"doctor_id": doctor_id})
            if result.data and result.data[1]:
                return Reply(
                    f"{name} không còn giờ trống {wanted}{reason}. Các ngày gần nhất còn giờ:",
                    cards=result.cards,
                )
        if not result.data or not result.data[1]:
            return Reply(
                f"{name} đã kín lịch trong {self.ahead} ngày tới. Bạn có muốn xem bác sĩ khác cùng khoa {doctor.department.name} không?"
            )
        wanted_time = self._time("at")
        if wanted_time and first and first == last:
            slot = next(
                (slot for day in free for slot in day.slots if slot.time == f"{wanted_time:%H:%M}"),
                None,
            )
            if slot:
                return self.hold(doctor_id, slot.starts_at)
            self.state.pop("at", None)
            return Reply(
                f"{wanted_time:%H:%M} {nlu.describe_day(first, self.today)} {name} không còn trống. Bạn chọn giờ khác bên dưới nhé.",
                cards=[self._card(doctor, self._fitting(free, None) or free)],
            )
        fitting = self._fitting(free, wanted_time)
        if not fitting:
            wanted = f"{wanted_time:%H:%M}" if wanted_time else self._when_text()
            for key in ("at", "after", "before", "session"):
                self.state.pop(key, None)
            return Reply(
                f"{name} không còn giờ trống {wanted}. Bạn xem các giờ khác bên dưới nhé.",
                cards=[self._card(doctor, free)],
            )
        card = self._card(doctor, fitting)
        fee = f"Phí khám {money(doctor.fee)}, {doctor.room}."
        if wanted_time:
            return Reply(
                f"Bạn muốn khám {name} lúc {wanted_time:%H:%M} ngày nào? {fee} Bạn chọn trong các ngày còn giờ này:",
                cards=[card],
            )
        when = f" {self._when_text()}" if first or self.state.get("session") else ""
        return Reply(
            f"{name} còn các giờ trống{when}. {fee} Bạn chọn một giờ, mình giữ chỗ ngay.",
            cards=[card],
        )

    def _time(self, key: str) -> time | None:
        value = self.state.get(key)
        return time.fromisoformat(value) if value else None

    @staticmethod
    def _card(doctor: DoctorBrief, days: list[DayOut]) -> SlotsCard:
        return SlotsCard(doctor=doctor, days=days[: tools.MAX_DAYS])

    def _fitting(self, days: list[DayOut], exact: time | None) -> list[DayOut]:
        """Lọc theo buổi, "sau 3 giờ", "trước 10 giờ"; bỏ ngày không còn giờ nào hợp."""
        session = self.state.get("session")
        after, before = self._time("after"), self._time("before")

        def fits(slot: SlotOut) -> bool:
            at = time.fromisoformat(slot.time)
            return (
                (exact is None or at == exact)
                and (session is None or slot.session == Session(session))
                and (after is None or at >= after)
                and (before is None or at < before)
            )

        return [
            day.model_copy(update={"slots": kept, "available_count": len(kept)})
            for day in days
            if (kept := [slot for slot in day.slots if fits(slot)])
        ]

    def hold(self, doctor_id: str, starts_at: datetime, *, replace_current: bool = False) -> Reply:
        if not self.allow_booking:
            return Reply(
                "Đặt lịch qua trợ lý đang tạm tắt. Bạn mở trang Đặt lịch trên web để chọn bác sĩ và giờ khám, hoặc gọi "
                f"hotline {HOTLINE}."
            )
        result = self.tool(
            "hold_slot",
            {"doctor_id": doctor_id, "starts_at": starts_at},
            replace_current=replace_current,
        )
        local = clock.to_vn(starts_at)
        label = f"{local:%H:%M} {nlu.describe_day(local.date(), self.today)}"
        if result.ok:
            for key in ("at", "after", "before", "session", "date_from", "date_to"):
                self.state.pop(key, None)
            held = result.data
            self.state["held_day"] = str(local.date())
            minutes = round((held.expires_at - held.server_now).total_seconds() / 60)
            return Reply(
                f"Mình đang giữ {label} với {held.doctor.display_name} trong {minutes} phút. Lịch chưa được đặt: bạn kiểm tra "
                "thông tin rồi bấm Xác nhận trên thẻ nhé.",
                cards=result.cards,
            )
        if result.error_code == "UNAUTHENTICATED":
            return Reply(
                f"{label} còn trống. Bạn đăng nhập để mình giữ chỗ nhé.", cards=result.cards
            )
        if result.error_code == "HOLD_EXISTS":
            return Reply(
                "Bạn đang giữ một giờ khác. Mỗi lúc chỉ giữ được một giờ, bạn muốn giữ giờ nào?",
                cards=result.cards,
            )
        if result.error_code in ("SLOT_TAKEN", "SLOT_UNAVAILABLE"):
            day = local.date()
            self.state.update(doctor_id=doctor_id, date_from=str(day), date_to=str(day))
            self.state.pop("at", None)
            slots = self.show_slots()
            slots.text = f"{result.output['error']}\n\n{slots.text}"
            return slots
        return Reply(result.output["error"])

    # --- Hết cách ---

    def out_of_scope(self) -> Reply:
        return Reply(
            "Việc này ngoài phạm vi của mình. Mình hỗ trợ chọn chuyên khoa, tìm bác sĩ, giữ chỗ khám, tra giá, BHYT và "
            "quy định của An Tâm. Bạn cần giúp gì về việc khám không?"
        )

    def unknown(self) -> Reply:
        # Câu có dấu hỏi về bệnh viện nhưng không trúng mẫu nào ở trên.
        if found := self.knowledge():
            return found
        if self.state.get("missed") and self.text.has(_QUESTION):
            return Reply(
                f"Điều này mình cũng chưa có thông tin, bạn hỏi hotline {HOTLINE} hoặc quầy tiếp đón nhé."
            )
        if self.state.get("missed"):
            return Reply(
                "Mình vẫn chưa hiểu ý bạn. Bạn thử nói cụ thể hơn nhé, ví dụ “đau lưng khám khoa nào”, “bác sĩ Lê Minh sáng "
                f"thứ Hai”, “siêu âm tim bao nhiêu tiền”, hoặc gọi hotline {HOTLINE}."
            )
        self.state["missed"] = True
        return Reply(
            f"Mình chưa có thông tin về điều này nên không trả lời bừa. Bạn gọi hotline {HOTLINE} để hỏi nhân viên nhé.\n\n"
            "Mình giúp được: gợi ý khoa theo triệu chứng, tìm bác sĩ và giờ trống, tra giá dịch vụ, BHYT, quy định đặt lịch.\n\n"
            f"{_URGENT}"
        )
