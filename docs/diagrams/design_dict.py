"""Từ điển dữ liệu lấy từ app.models, chú thích hình, quy tắc và yêu cầu mới; ghi design.json."""

import json
import sys
from functools import lru_cache
from pathlib import Path

from sqlalchemy import UniqueConstraint
from sqlalchemy.dialects import postgresql

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "apps" / "api"))

from app.models import Base  # noqa: E402

# tên bảng -> (nhóm, công dụng, {cột: ghi chú})
TABLES: dict[str, tuple[str, str, dict[str, str]]] = {}


def t(name, group, purpose, notes):
    TABLES[name] = (group, purpose, dict(line.split("|", 1) for line in notes.strip().split("\n")))


A, D, B, K, AI, H = (
    "Tài khoản và hồ sơ", "Danh mục", "Đặt lịch", "Khám, thu phí, đánh giá", "Trợ lý AI",
    "Thông báo và hệ thống",
)

t("accounts", A, "Tài khoản của cả bốn vai trò", """
id|Mã tài khoản
email|Email đăng nhập, luôn chữ thường
password_hash|Mật khẩu băm Argon2id
google_sub|Định danh Google, không đổi khi đổi địa chỉ Gmail
full_name|Họ tên
phone|Số điện thoại
role|patient, receptionist, doctor, admin
doctor_id|Hồ sơ bác sĩ gắn với tài khoản bác sĩ
status|pending, active, disabled
email_verified_at|Lúc xác thực email
booking_locked_until|Khóa đặt lịch do vắng mặt tới lúc này
consent_at|Lúc đồng ý điều khoản
consent_version|Phiên bản điều khoản đã đồng ý
ai_consent_at|Lúc đồng ý dùng Claude; trống là chưa đồng ý
is_demo|Tài khoản mẫu
must_change_password|Đang dùng mật khẩu tạm, phải đổi trước
last_login_at|Lần đăng nhập gần nhất
temporary_password_expires_at|Hạn mật khẩu tạm (72 giờ)
created_at|Lúc tạo
""")
t("consents", A, "Lịch sử đồng ý và rút đồng ý, chỉ thêm dòng", """
id|Mã dòng
account_id|Tài khoản
purpose|terms, health_data, ai_claude
granted|Đúng là đồng ý, sai là rút
version|Phiên bản văn bản
created_at|Lúc ghi
""")
t("sessions", A, "Phiên đăng nhập", """
token_hash|SHA-256 của token trong cookie
account_id|Tài khoản
remember|Ghi nhớ đăng nhập (chỉ bệnh nhân)
created_at|Lúc tạo
last_seen_at|Lần dùng gần nhất, để hết phiên khi nghỉ
expires_at|Hạn phiên
""")
t("otps", A, "Mã xác thực gửi qua email", """
id|Mã dòng
email|Email nhận mã
purpose|register, login, reset
code_hash|HMAC của mã 6 số
attempts|Số lần nhập sai
expires_at|Hạn 10 phút
used_at|Lúc đã dùng
locked_until|Khóa mã tới lúc này
created_at|Lúc tạo
""")
t("rate_limits", A, "Bộ đếm tần suất theo cửa sổ thời gian", """
key|Khóa đếm: email, email kèm IP, IP hoặc tài khoản
window_start|Đầu cửa sổ
count|Số lần trong cửa sổ
""")
t("patients", A, "Hồ sơ người khám: bản thân, người thân, hoặc lập tại quầy", """
id|Mã hồ sơ
account_id|Tài khoản sở hữu; trống với hồ sơ lập tại quầy
full_name|Họ tên người khám
relation|self, father, mother, child, spouse, other
dob|Ngày sinh
gender|male, female, other
phone|Số điện thoại; API chỉ trả dạng che
bhyt_masked|Thẻ BHYT đã che (4 ký tự đầu, 2 cuối)
created_by|Người lập hồ sơ
deleted_at|Xóa mềm
created_at|Lúc tạo
""")
t("link_requests", A, "Yêu cầu nối hồ sơ quầy vào tài khoản, chờ quản trị viên duyệt", """
id|Mã yêu cầu
patient_id|Hồ sơ cần nối; mỗi hồ sơ một yêu cầu đang chờ
account_id|Tài khoản đích
status|pending, approved, rejected
requested_by|Lễ tân gửi
requested_at|Lúc gửi
decided_by|Quản trị viên quyết định
decided_at|Lúc quyết định
reject_reason|Lý do từ chối
""")
t("departments", D, "Chuyên khoa", """
id|Mã khoa (slug)
name|Tên khoa
short_name|Tên ngắn
group_name|Nhóm khoa
location|Vị trí trong bệnh viện
description|Giới thiệu
symptoms|Triệu chứng liên quan, dùng để gợi ý khoa
sort_order|Thứ tự hiển thị
search_text|Chuỗi không dấu để tìm
""")
t("doctors", D, "Bác sĩ", """
id|Mã bác sĩ (slug)
name|Họ tên
title|Học hàm, học vị
display_name|Tên hiển thị
gender|Giới tính
department_id|Khoa
years_experience|Số năm kinh nghiệm
position|Chức vụ
focus|Lĩnh vực chuyên sâu
fee|Phí khám (đồng)
accepts_bhyt|Có khám BHYT
photo_url|Ảnh
bio|Giới thiệu
career|Quá trình công tác
education|Quá trình đào tạo
room|Phòng khám
rating|Điểm trung bình 0 đến 5
rating_sum|Tổng điểm đã duyệt
review_count|Số đánh giá đã duyệt
rating_distribution|Số đánh giá theo từng mức sao
active|Còn nhận khám
search_text|Chuỗi không dấu để tìm
""")
t("doctor_shifts", D, "Ca khám lặp hằng tuần", """
id|Mã dòng
doctor_id|Bác sĩ
weekday|1 là thứ Hai, 7 là Chủ nhật
session|morning, afternoon
""")
t("doctor_leaves", D, "Ngày nghỉ của bác sĩ", """
id|Mã dòng
doctor_id|Bác sĩ
date|Ngày nghỉ
session|morning, afternoon, full
reason|Lý do
created_by|Người thêm
created_at|Lúc thêm
""")
t("holidays", D, "Ngày lễ toàn viện", """
date|Ngày lễ
name|Tên ngày lễ
""")
t("services", D, "Bảng giá dịch vụ", """
code|Mã dịch vụ
group_name|Nhóm
name|Tên dịch vụ
price|Giá (đồng)
price_from|Là giá “từ”, lúc thu được nhập cao hơn
note|Ghi chú
bhyt|yes, no, depends
sort_order|Thứ tự hiển thị
""")
t("settings", D, "Cài đặt nghiệp vụ, AI, email", """
key|Tên cài đặt
value|Giá trị
updated_by|Người sửa
updated_at|Lúc sửa
""")
t("app_clock", H, "Độ lệch đồng hồ demo và dấu sống của tiến trình nền", """
id|Luôn là 1
offset_seconds|Số giây lệch so với giờ thật
worker_seen_at|Vòng quét gần nhất của tiến trình nền
""")
t("appointments", B, "Lịch hẹn", """
id|Mã nội bộ
code|Mã lịch BK-YYYYMMDD-NNNN
hold_id|Giữ chỗ đã tạo ra lịch, chống tạo hai lần
patient_id|Người khám
account_id|Tài khoản đặt; trống với khách tại quầy
doctor_id|Bác sĩ
department_id|Khoa
starts_at|Giờ bắt đầu
ends_at|Giờ kết thúc
status|confirmed, checked_in, in_progress, completed, cancelled, no_show
channel|web, ai_chat, counter
reason|Lý do khám
use_bhyt|Khám BHYT
fee|Phí khám chụp lúc đặt
reschedule_count|Số lần đổi đã tính
remind_email|Nhắc qua email
notify_earlier|Báo khi có giờ sớm hơn
qr_token|Nội dung mã QR check-in
conversation_id|Hội thoại đã đặt lịch này
doctor_note|Ghi chú nội bộ của bác sĩ
cancel_reason|Lý do hủy
created_by|Người tạo
created_at|Lúc tạo
updated_at|Lúc sửa gần nhất
scheduled_at|Lúc đặt hoặc đổi gần nhất, để tính nhắc hẹn
checked_in_at|Lúc check-in
started_at|Lúc bắt đầu khám
completed_at|Lúc khám xong
cancelled_at|Lúc hủy
needs_action_reason|doctor_leave, holiday, shift_removed, doctor_inactive
needs_action_at|Lúc đánh dấu cần xử lý
no_show_excused_at|Lúc bỏ tính lần vắng này
""")
t("slot_claims", B, "Ai đang chiếm một ô giờ; khóa chính chống trùng lịch", """
doctor_id|Bác sĩ
starts_at|Ô giờ, bội số 15 phút
hold_id|Mã giữ chỗ
account_id|Tài khoản giữ; tối đa một giữ chỗ còn hạn
appointment_id|Lịch đã đặt vào ô này
for_appointment_id|Giữ để đổi lịch này
expires_at|Trống là đã đặt, có giá trị là đang giữ
created_at|Lúc tạo
""")
t("appointment_events", B, "Lịch sử đổi trạng thái của lịch", """
id|Mã sự kiện
appointment_id|Lịch hẹn
type|created, rescheduled, cancelled, checked_in, started, completed, no_show
from_status|Trạng thái trước
to_status|Trạng thái sau
actor_id|Người thực hiện
actor_role|Vai trò người thực hiện
hold_id|Giữ chỗ dùng khi đổi lịch, chống đổi hai lần
data|Dữ liệu kèm: giờ cũ, giờ mới, lý do
at|Thời điểm
""")
t("booking_counters", B, "Số thứ tự sinh mã lịch theo ngày", """
date|Ngày khám
last_no|Số cuối đã cấp
""")
t("appointment_services", K, "Dịch vụ bác sĩ ghi đã làm, chụp tên và giá", """
id|Mã dòng
appointment_id|Lịch hẹn
service_code|Mã dịch vụ lúc ghi (không khóa ngoại)
name|Tên lúc ghi
price|Giá lúc ghi
quantity|Số lượng, lớn hơn 0
created_by|Bác sĩ ghi
created_at|Lúc ghi
""")
t("visit_results", K, "Kết quả khám và đơn thuốc người bệnh xem được", """
appointment_id|Lịch hẹn, mỗi lịch một kết quả
diagnosis|Chẩn đoán
advice|Lời dặn
prescription|Đơn thuốc: tên, liều, số lượng, cách dùng
updated_by|Bác sĩ sửa gần nhất
updated_at|Lúc sửa
""")
t("payments", K, "Phiếu thu; mỗi lịch tối đa một phiếu chờ hoặc đã thu", """
id|Mã phiếu
appointment_id|Lịch hẹn
items|Các dòng phí chụp lúc lập
amount|Số tiền trên phiếu
charge_amount|Số tiền mã QR thu thật
method|cash, qr
status|pending, paid, cancelled, expired
note|Ghi chú, lý do hủy
order_code|Mã đơn gửi payOS
payment_link_id|Mã liên kết payOS
qr_code|Chuỗi mã QR
bin|Mã ngân hàng nhận
account_number|Số tài khoản nhận
account_name|Tên tài khoản nhận
description|Nội dung chuyển khoản
expires_at|Hạn mã QR, theo giờ thật
checked_at|Lần hỏi payOS gần nhất
paid_at|Lúc thu
created_by|Lễ tân lập
created_at|Lúc lập
""")
t("reviews", K, "Đánh giá bác sĩ, phải duyệt mới hiện", """
id|Mã đánh giá
doctor_id|Bác sĩ
appointment_id|Lịch được đánh giá, mỗi lịch một lần
account_id|Người đánh giá
rating|1 đến 5 sao
criteria|Bốn tiêu chí
comment|Nhận xét
author_label|Tên hiển thị đã rút gọn
visit_date|Ngày khám
status|pending, approved, hidden
moderated_by|Người duyệt
moderated_at|Lúc duyệt
created_at|Lúc gửi
""")
t("outbox", H, "Thư chờ gửi và đã gửi", """
id|Mã thư
kind|Loại thư
to_email|Người nhận
subject|Tiêu đề
html|Nội dung HTML
text|Nội dung chữ
dedupe_key|Khóa chống gửi trùng
status|pending, sent, failed
attempts|Số lần đã thử
next_attempt_at|Lần thử tiếp
sent_at|Lúc gửi
is_secret|Thư chứa mã bí mật (OTP)
account_id|Tài khoản liên quan
appointment_id|Lịch liên quan
created_at|Lúc tạo
""")
t("notifications", H, "Thông báo trong ứng dụng", """
id|Mã thông báo
account_id|Người nhận
kind|Loại
title|Tiêu đề
body|Nội dung
link|Đường dẫn mở kèm
dedupe_key|Khóa chống báo trùng
read_at|Lúc đọc
created_at|Lúc tạo
""")
t("audit_logs", H, "Nhật ký thao tác và xem dữ liệu nhạy cảm", """
id|Mã dòng
actor_id|Người làm; không khóa ngoại để giữ nhật ký khi xóa tài khoản
actor_role|Vai trò
action|Hành động
entity|Loại đối tượng
entity_id|Mã đối tượng
detail|Giá trị cũ, mới, lý do; không ghi thông tin cá nhân
created_at|Thời điểm
""")
t("kb_documents", AI, "Tài liệu tri thức và bài cẩm nang", """
id|Mã tài liệu
title|Tiêu đề
kind|policy, regulation, process, guide, article
status|approved, needs_check, unreviewed
ai_use|cite, cite_with_notice, link_only, none
source_label|Nhãn nguồn
sources|Danh sách nguồn
summary|Tóm tắt
body_md|Nội dung Markdown
slug|Đường dẫn bài cẩm nang
department_id|Khoa liên quan
read_minutes|Số phút đọc
image_url|Ảnh bài
updated_at|Lúc sửa
updated_by|Người sửa
""")
t("kb_chunks", AI, "Đoạn cắt từ tài liệu để tìm kiếm", """
id|Mã đoạn
document_id|Tài liệu
position|Thứ tự
heading|Tiêu đề mục
content|Nội dung đoạn
search_text|Chuỗi không dấu cho BM25
ai_use|Mức AI được dùng
embedding|Vector ngữ nghĩa; trống khi không có mô hình
""")
t("conversations", AI, "Cuộc trò chuyện với trợ lý", """
id|Mã hội thoại
account_id|Tài khoản chủ
guest_id|Định danh khách (cookie)
title|Tiêu đề
triage_level|normal, yellow, red
triage_pending|Đang chờ trả lời câu hỏi an toàn
state|Trạng thái hội thoại
engine|basic, claude
model|Mô hình Claude đã ghim
prompt_version|Phiên bản lời nhắc
created_at|Lúc tạo
updated_at|Lúc có tin mới
""")
t("messages", AI, "Tin nhắn, đã che dữ liệu cá nhân", """
id|Mã tin
conversation_id|Hội thoại
seq|Thứ tự trong hội thoại
role|user, assistant
content|Nội dung đã che
payload|Thẻ, nguồn, cảnh báo kèm tin
raw_content|Khối trả lời gốc của Claude
client_message_id|Mã do web sinh, chống gửi trùng
engine|Chế độ đã trả lời
stop_reason|Lý do dừng
created_at|Lúc tạo
""")
t("tool_logs", AI, "Nhật ký gọi công cụ của trợ lý", """
id|Mã dòng
conversation_id|Hội thoại
message_id|Tin trả lời liên quan (không khóa ngoại)
name|Tên công cụ
input|Đầu vào
output|Đầu ra
ok|Thành công
error_code|Mã lỗi
latency_ms|Thời gian chạy
created_at|Lúc gọi
""")
t("ai_usage", AI, "Token và chi phí Claude, giữ lại khi xóa hội thoại", """
id|Mã dòng
conversation_id|Hội thoại
account_id|Tài khoản
model|Mô hình
input_tokens|Token vào
output_tokens|Token ra
cache_read_tokens|Token đọc từ bộ đệm
cache_write_tokens|Token ghi bộ đệm
cost_usd|Chi phí USD
status|reserved, settled, failed
created_at|Lúc ghi
""")


def _type(column) -> str:
    kind = type(column.type).__name__
    if kind == "Enum":
        return "enum"
    if kind == "Vector":
        return "vector(384)"
    if kind == "DateTime":
        return "timestamptz"
    text = column.type.compile(dialect=postgresql.dialect()).lower()
    return text.replace(" ", "") if text.startswith("numeric(") else text


@lru_cache
def columns(name: str) -> list[dict]:
    table = Base.metadata.tables[name]
    notes = TABLES[name][2]
    assert set(notes) == {c.name for c in table.columns}, (name, set(notes) ^ set(table.columns.keys()))
    single = {
        list(item.columns)[0].name
        for item in list(table.constraints) + list(table.indexes)
        if (isinstance(item, UniqueConstraint) or getattr(item, "unique", False))
        and len(item.columns) == 1
        and not item.dialect_options["postgresql"].get("where", None) is not None
    }
    result = []
    for column in table.columns:
        keys = []
        if column.primary_key:
            keys.append("PK")
        keys += [f"FK → {fk.column.table.name}" for fk in column.foreign_keys]
        if column.name in single and not column.primary_key:
            keys.append("U")
        result.append({
            "name": column.name, "type": _type(column), "null": bool(column.nullable),
            "key": ", ".join(keys), "note": notes[column.name],
        })
    return result


# (tệp, chương, mục, chú thích, mô tả)
CAPTIONS = [
    ("hd-dang-nhap", 4, "Đăng nhập", "Hoạt động: đăng nhập",
     "Lượt thử được đếm theo email kèm địa chỉ IP và theo email trước khi so mật khẩu. Sai mật khẩu, sai cửa đăng nhập, tài khoản bị khóa hay mật khẩu tạm quá hạn đều báo cùng một câu."),
    ("hd-tiep-nhan-kham", 4, "Tiếp nhận và khám bệnh", "Hoạt động: tiếp nhận và khám bệnh",
     "Lễ tân check-in, sau đó lễ tân hoặc bác sĩ mời vào khám; mỗi bác sĩ chỉ khám một người một lúc. Bác sĩ ghi ghi chú nội bộ, kết quả, đơn thuốc, dịch vụ rồi bấm Hoàn thành; phiếu thu được lập sau đó."),
    ("hd-bac-si-nghi", 4, "Xử lý khi bác sĩ nghỉ", "Hoạt động: xử lý khi lịch làm việc thay đổi",
     "Lịch bị ảnh hưởng được đánh dấu cần xử lý và người có tài khoản nhận thư, thông báo. Người bệnh đổi hoặc hủy không vướng hạn giờ; lễ tân xử lý hộ phần còn lại. Bác sĩ ngừng nhận khám thì không đổi giờ được, chỉ hủy và đặt bác sĩ khác."),
    ("hd-thu-phi", 4, "Khám xong và thu phí", "Hoạt động: thu phí bằng tiền mặt hoặc QR payOS",
     "Máy chủ tự tính tiền từ phí khám và dịch vụ bác sĩ đã ghi; lịch BHYT nhập tay số người bệnh trả. Tiền mặt ghi đã thu ngay. QR chỉ ghi đã thu khi payOS báo đã trả đủ."),
    ("hd-huy-phieu", 4, "Hủy phiếu thu nhầm", "Hoạt động: hủy phiếu thu tiền mặt",
     "Chỉ hủy được phiếu tiền mặt thu trong ngày và bắt buộc ghi lý do. Phiếu đã hủy không tính vào doanh thu nhưng được liệt kê riêng."),
    ("hd-noi-ho-so", 4, "Nối hồ sơ quầy vào tài khoản", "Hoạt động: nối hồ sơ có quản trị viên duyệt",
     "Lễ tân chỉ gửi yêu cầu; hồ sơ, lịch cũ, kết quả và phiếu thu chỉ hiện trong tài khoản sau khi quản trị viên duyệt. Điều kiện nối được kiểm lại lúc duyệt."),
    ("hd-danh-vang-nham", 4, "Đánh vắng nhầm", "Hoạt động: xử lý lịch bị tính vắng nhầm",
     "Người bệnh có mặt đúng ngày thì đưa lịch về Đã đến; nếu không thì bỏ tính lần vắng khỏi khóa đặt lịch. Cả hai đều bắt buộc ghi lý do và có thể mở lại đặt lịch."),
    ("hd-ket-qua-kham", 4, "Ghi kết quả khám", "Hoạt động: ghi và xem kết quả khám",
     "Bác sĩ của lịch ghi kết quả khi đang khám hoặc trong 24 giờ sau khi hoàn thành. Người bệnh chỉ thấy khi lịch đã khám xong."),
    ("tt-dang-ky", 5, "Đăng ký tài khoản", "Trình tự: đăng ký tài khoản",
     "Đăng ký có hai ô đồng ý riêng. Email đã có tài khoản nhận phản hồi giống hệt, chỉ khác nội dung thư."),
    ("tt-dang-nhap-nhan-vien", 5, "Đăng nhập nhân viên và đổi mật khẩu tạm", "Trình tự: đăng nhập nhân viên và đổi mật khẩu tạm",
     "Lượt thử được đếm trước khi so mật khẩu. Mật khẩu tạm quá 72 giờ không đăng nhập được."),
    ("tt-le-tan-huy", 5, "Lễ tân hủy lịch hộ", "Trình tự: lễ tân hủy lịch hộ",
     "Lễ tân hủy được lịch Đã xác nhận hoặc Đã đến, không xét hạn 4 giờ. Hủy lần hai trả lại đúng kết quả cũ."),
    ("tt-thanh-toan-qr", 5, "Thanh toán QR payOS", "Trình tự: lập phiếu và thanh toán bằng QR",
     "Phiếu được lưu và giao dịch đóng lại trước khi gọi payOS, nên không giữ khóa CSDL khi chờ mạng. Web hỏi lại trạng thái định kỳ."),
    ("tt-doi-soat-qr", 5, "Đối soát QR ở tiến trình nền", "Trình tự: tiến trình nền hỏi trạng thái payOS",
     "Hệ thống không dùng webhook. Phiếu đã hủy hoặc hết hạn vẫn được hỏi thêm một giờ để không bỏ sót tiền về muộn."),
    ("tt-phieu-tien-mat", 5, "Lập phiếu thu tiền mặt", "Trình tự: lập và hủy phiếu thu tiền mặt",
     "Chỉ lịch đã khám xong mới lập phiếu được và mỗi lịch chỉ có một phiếu đang hiệu lực. Phiếu bấm nhầm hủy được trong ngày."),
    ("tt-ket-qua-kham", 5, "Ghi và xem kết quả khám", "Trình tự: ghi và xem kết quả khám",
     "Bác sĩ khác không thấy lịch này (NOT_FOUND). Người bệnh chỉ đọc được kết quả của lịch thuộc tài khoản mình."),
    ("tt-noi-ho-so", 5, "Yêu cầu và duyệt nối hồ sơ", "Trình tự: yêu cầu và duyệt nối hồ sơ",
     "Lễ tân đối chiếu tên chủ tài khoản trước khi gửi. Quản trị viên duyệt thì hồ sơ và lịch mới gắn vào tài khoản và người bệnh được báo."),
    ("tg-lich-hen", 6, "Trạng thái của lịch hẹn", "Vòng đời của lịch hẹn",
     "Mọi chuyển trạng thái ngoài hình đều bị từ chối. Lịch Vắng mặt có thể về Đã đến nếu người bệnh có mặt trong ngày. Lịch đang cần xử lý không bị tính vắng."),
    ("tg-phieu-thu", 6, "Trạng thái của phiếu thu", "Vòng đời của phiếu thu",
     "Phiếu tiền mặt vào thẳng Đã thu; phiếu QR đi qua Chờ trả. Sau khi hủy hoặc hết hạn có thể lập phiếu mới."),
    ("tg-yeu-cau-noi", 6, "Trạng thái của yêu cầu nối hồ sơ", "Vòng đời của yêu cầu nối hồ sơ",
     "Mỗi hồ sơ chỉ có một yêu cầu đang chờ. Yêu cầu đã xử lý không đổi lại được; muốn thử lại phải gửi yêu cầu mới."),
    ("tg-tai-khoan", 6, "Trạng thái của tài khoản", "Vòng đời của tài khoản",
     "Dùng mật khẩu tạm là tài khoản đang hoạt động có cờ must_change_password. Tài khoản do chủ tự xóa bị ẩn danh, chuyển disabled và không mở lại được."),
    ("lop-tong-quan", 6, "Biểu đồ lớp tổng quan", "Biểu đồ lớp tổng quan",
     "Các lớp chính và quan hệ giữa chúng. Chi tiết thuộc tính, thao tác nằm ở các hình theo nhóm."),
    ("lop-tai-khoan", 6, "Lớp nhóm tài khoản và hồ sơ", "Biểu đồ lớp: tài khoản và hồ sơ",
     "Tài khoản sở hữu hồ sơ người khám. Yêu cầu nối hồ sơ là cầu nối giữa hồ sơ lập tại quầy và tài khoản."),
    ("lop-danh-muc", 6, "Lớp nhóm danh mục", "Biểu đồ lớp: danh mục",
     "Dữ liệu do quản trị viên quản lý. Ca tuần, ngày nghỉ và ngày lễ quyết định ô giờ nào đặt được."),
    ("lop-dat-lich", 6, "Lớp nhóm đặt lịch", "Biểu đồ lớp: đặt lịch",
     "Ô giờ là nơi chống trùng lịch. Mỗi lần đổi trạng thái của lịch sinh một sự kiện."),
    ("lop-kham-thu-phi", 6, "Lớp nhóm khám, thu phí, đánh giá", "Biểu đồ lớp: khám, thu phí và đánh giá",
     "Dịch vụ đã làm chụp tên và giá lúc ghi, nên sửa bảng giá không làm đổi phiếu cũ."),
    ("lop-tro-ly", 6, "Lớp nhóm trợ lý AI", "Biểu đồ lớp: trợ lý AI",
     "Lượt dùng AI được giữ lại khi xóa hội thoại để ngân sách vẫn đúng."),
    ("lop-he-thong", 6, "Lớp nhóm thông báo và nhật ký", "Biểu đồ lớp: thư, thông báo và nhật ký",
     "Thư và thông báo có khóa chống trùng. Nhật ký không có khóa ngoại để còn lại khi tài khoản bị xóa."),
    ("erd-tong-quan", 7, "Mô hình quan hệ tổng quan", "Sơ đồ tổng quan 32 bảng theo nhóm",
     "CSDL có 32 bảng, chia sáu nhóm. Mũi tên chỉ hướng tham chiếu chính giữa các nhóm."),
    ("erd-tai-khoan", 7, "Quan hệ nhóm tài khoản và hồ sơ", "Quan hệ các bảng tài khoản và hồ sơ",
     "Dấu ? sau kiểu là cột được để trống, ts là timestamptz. otps liên hệ với tài khoản qua email, rate_limits đứng riêng."),
    ("erd-danh-muc", 7, "Quan hệ nhóm danh mục", "Quan hệ các bảng danh mục",
     "holidays, services, settings, app_clock đứng riêng. Các cột created_by, updated_by tham chiếu accounts."),
    ("erd-dat-lich", 7, "Quan hệ nhóm đặt lịch", "Quan hệ các bảng đặt lịch",
     "Khóa chính (doctor_id, starts_at) của slot_claims bảo đảm một ô giờ chỉ có một người. slot_claims.doctor_id tham chiếu doctors; các cột người thao tác tham chiếu accounts."),
    ("erd-kham-thu-phi", 7, "Quan hệ nhóm khám, thu phí, đánh giá", "Quan hệ các bảng khám, thu phí và đánh giá",
     "Mỗi lịch có tối đa một kết quả khám, một đánh giá và một phiếu đang hiệu lực. appointment_services chỉ lưu mã dịch vụ, không khóa ngoại tới services."),
    ("erd-tro-ly", 7, "Quan hệ nhóm trợ lý AI", "Quan hệ các bảng trợ lý AI và tri thức",
     "Xóa hội thoại thì tin nhắn và nhật ký công cụ bị xóa theo, còn ai_usage được giữ lại."),
    ("erd-thong-bao-he-thong", 7, "Quan hệ nhóm thông báo và hệ thống", "Quan hệ các bảng thư, thông báo và nhật ký",
     "Nhật ký thao tác chỉ liên kết logic với tài khoản qua actor_id."),
    ("kt-thanh-phan", 8, "Các thành phần", "Biểu đồ thành phần",
     "Web chỉ gọi API qua một lớp chung. Router kiểm quyền rồi giao cho services; payOS được gọi qua một mô-đun riêng."),
    ("kt-trien-khai", 8, "Triển khai trên máy phát triển", "Biểu đồ triển khai trên máy phát triển",
     "Trình duyệt chỉ biết địa chỉ của Next.js. Dịch vụ ngoài đều tùy chọn."),
    ("kt-trien-khai-may-chu", 8, "Triển khai trên máy chủ", "Biểu đồ triển khai trên máy chủ bằng Docker Compose",
     "Caddy lo HTTPS, chuyển /api tới FastAPI và phần còn lại tới Next.js. CSDL chỉ nằm trong mạng nội bộ."),
]

# Mã từ BR-50 là mới; mã nhỏ hơn là viết lại quy tắc đã có vì code đã đổi.
RULES = [
    ("BR-04", "Sửa: chống dò mật khẩu", "Trong 15 phút: 5 lần sai theo email kèm IP, 30 lần theo email"),
    ("BR-02", "Sửa: giới hạn OTP", "6 số, hạn 10 phút, gửi lại sau 60 giây; 5 mã mỗi giờ theo email kèm IP, 15 theo email; sai 5 lần (email kèm IP) hoặc tổng 15 lần thì khóa 15 phút"),
    ("BR-08", "Sửa: đồng ý khi đăng ký", "Hai ô riêng (điều khoản, dữ liệu sức khỏe), phiên bản 2026-12-31, mỗi lần đồng ý hay rút ghi một dòng"),
    ("BR-20", "Sửa: hạn đổi, hủy", "Trước ít nhất 4 giờ (CĐ); lịch đang cần xử lý thì không xét hạn và số lần đổi"),
    ("BR-47", "Sửa: lễ tân hủy hộ", "Lịch Đã xác nhận hoặc Đã đến; bắt buộc ghi lý do"),
    ("BR-50", "Thời điểm thu phí", "Chỉ lịch Đã khám; không có hoàn tiền; trợ lý AI không có công cụ thanh toán"),
    ("BR-51", "Dịch vụ bác sĩ ghi", "Khi đang khám, hoặc đã khám mà chưa có phiếu chờ hay đã thu; không chọn nhóm Khám bệnh; số lượng 1 đến 20"),
    ("BR-52", "Tính tiền phiếu thu", "Máy chủ tính: phí khám lúc đặt cộng dịch vụ; dịch vụ giá “từ” chỉ được nhập cao hơn"),
    ("BR-53", "Thu phí lịch BHYT", "Nhập số tiền người bệnh trả, không lớn hơn tổng phiếu, kèm ghi chú"),
    ("BR-54", "Một phiếu hiệu lực", "Mỗi lịch tối đa một phiếu chờ hoặc đã thu"),
    ("BR-55", "Mã QR", "Hạn 15 phút theo giờ thật; chỉ ghi đã thu khi payOS báo PAID và đủ tiền; không webhook"),
    ("BR-56", "Trả thiếu hoặc tiền về muộn", "Ghi số đã nhận để đối soát; không hủy được mã khi khách đã trả một phần"),
    ("BR-57", "Hủy phiếu đã thu", "Chỉ phiếu tiền mặt thu trong ngày, lý do 3 đến 300 ký tự"),
    ("BR-58", "Doanh thu", "Tính theo ngày thu, 1 đến 90 ngày; phiếu đã hủy không tính vào tổng"),
    ("BR-59", "Sửa kết quả khám", "Bác sĩ của lịch; khi đang khám hoặc trong 24 giờ sau khi hoàn thành; bỏ trống hết thì xóa"),
    ("BR-60", "Người bệnh xem kết quả", "Chỉ lịch của tài khoản mình, đã khám xong; ghi chú nội bộ của bác sĩ không hiển thị"),
    ("BR-61", "Lịch sử khám cho bác sĩ", "Tối đa 10 lần khám xong trước đó với chính bác sĩ đang xem; có ghi nhật ký"),
    ("BR-62", "Nối hồ sơ", "Lễ tân gửi, quản trị viên duyệt; mỗi hồ sơ một yêu cầu chờ; tài khoản chưa quá số hồ sơ tối đa"),
    ("BR-63", "Gỡ hồ sơ nối nhầm", "Lễ tân chỉ gỡ được hồ sơ do quầy nối"),
    ("BR-64", "Sửa hồ sơ tại quầy", "Lễ tân chỉ sửa hồ sơ chưa thuộc tài khoản"),
    ("BR-65", "Đánh vắng nhầm", "Đưa về Đã đến chỉ trong ngày hẹn; bỏ tính vắng thì lần đó không tính vào khóa; bắt buộc lý do 3 đến 500 ký tự"),
    ("BR-66", "Lịch cần xử lý", "Đánh dấu khi ngày nghỉ, ngày lễ, bỏ ca, ngừng khám; không tính vắng, không nhắc; hoàn tác thì gỡ dấu và báo"),
    ("BR-67", "Báo giờ khám sớm", "Chỉ lịch Đã xác nhận đã bật; tối đa một thông báo mỗi lịch mỗi ngày; giờ trống cách ít nhất 24 giờ; không tự đổi lịch"),
    ("BR-68", "Giới hạn theo IP", "Gửi mã, đăng ký 60 lần mỗi giờ; chat của khách 100 lần mỗi giờ (cấu hình được)"),
    ("BR-69", "Hạn mật khẩu tạm", "72 giờ; quá hạn phải cấp lại"),
    ("BR-70", "Người bệnh tự xóa tài khoản", "Phải không còn lịch chưa khám và không bị khóa đặt lịch; ẩn danh dữ liệu, giữ lịch đã khám và phiếu thu"),
]

FUNCTIONAL = [
    ("F-01", "Ghi dịch vụ đã làm", "Bác sĩ", "/bs"),
    ("F-02", "Ghi kết quả khám và đơn thuốc", "Bác sĩ", "/bs"),
    ("F-03", "Xem các lần khám trước của người bệnh", "Bác sĩ", "/bs"),
    ("F-04", "Lập phiếu thu tiền mặt hoặc QR, hủy mã QR", "Lễ tân", "/le-tan/thu-phi"),
    ("F-05", "Hủy phiếu tiền mặt thu nhầm", "Lễ tân", "/le-tan/thu-phi"),
    ("F-06", "Đối soát trạng thái QR", "Tiến trình nền", "Chạy tự động"),
    ("F-07", "Xem doanh thu và phiếu đã hủy", "Quản trị viên", "/quan-tri"),
    ("F-08", "Xem phiếu thu của lịch", "Bệnh nhân", "/tai-khoan/lich-hen/[ma]"),
    ("F-09", "Xem kết quả khám và đơn thuốc", "Bệnh nhân", "/tai-khoan/lich-hen/[ma]"),
    ("F-10", "Gửi yêu cầu nối, gỡ hồ sơ", "Lễ tân", "/le-tan/tra-cuu"),
    ("F-11", "Duyệt, từ chối yêu cầu nối hồ sơ", "Quản trị viên", "/quan-tri/noi-ho-so"),
    ("F-12", "Sửa hồ sơ lập tại quầy, xem số điện thoại đầy đủ", "Lễ tân", "/le-tan/tra-cuu"),
    ("F-13", "Xử lý đánh vắng nhầm", "Lễ tân", "/le-tan"),
    ("F-14", "Xử lý lịch bị ảnh hưởng, đổi hộ", "Lễ tân", "/le-tan/can-xu-ly"),
    ("F-15", "Bật báo giờ khám sớm", "Bệnh nhân", "/tai-khoan/lich-hen/[ma]"),
    ("F-16", "Thêm lịch vào lịch điện thoại (tệp .ics)", "Bệnh nhân", "/tai-khoan/lich-hen/[ma]"),
    ("F-17", "Xem lượt chờ khám của mình", "Bệnh nhân", "/tai-khoan/lich-hen/[ma]"),
    ("F-18", "Tự xóa tài khoản", "Bệnh nhân", "/tai-khoan/cai-dat"),
]

NON_FUNCTIONAL = [
    ("Toàn vẹn thu phí", "Không thu trùng, không mất tiền về muộn", "Chỉ mục duy nhất cho phiếu hiệu lực; khóa dòng khi ghi; hỏi lại payOS và ghi số đã nhận"),
    ("Hiệu năng, độ tin cậy", "Dịch vụ ngoài chậm không làm nghẽn CSDL", "Không gọi payOS khi đang giữ khóa; lỗi mạng trả PAYMENT_UNAVAILABLE hoặc để vòng sau"),
    ("Bảo mật", "Chặn dò mật khẩu, spam mã mà không để người ngoài khóa chủ tài khoản", "Đếm theo email kèm IP, theo email và theo IP"),
    ("Riêng tư", "Theo dõi được ai đã xem dữ liệu khám", "Ghi nhật ký khi xem kết quả, lịch sử khám, phiếu thu, số điện thoại đầy đủ"),
    ("Riêng tư", "Người bệnh lấy và xóa được dữ liệu của mình", "Tải dữ liệu JSON; tự xóa tài khoản thì ẩn danh và lọc chữ tự do"),
    ("Triển khai", "Chạy được trên máy chủ thật an toàn", "Docker Compose, HTTPS qua Caddy, CSDL ở mạng nội bộ, từ chối khóa mặc định và tài khoản mẫu"),
]


def write_json():
    assert set(TABLES) == set(Base.metadata.tables), set(TABLES) ^ set(Base.metadata.tables)
    for file, *_ in CAPTIONS:
        assert (HERE / "svg" / f"{file}.svg").exists(), file
    data = {
        "captions": [
            {"file": f"{f}.png", "chapter": c, "section_title": s, "caption": cap, "description": d}
            for f, c, s, cap, d in CAPTIONS
        ],
        "tables": [
            {"name": n, "group": g, "purpose": p, "columns": columns(n)}
            for n, (g, p, _) in TABLES.items()
        ],
        "rules": [{"code": c, "rule": r, "value": v} for c, r, v in sorted(RULES)],
        "requirements": {
            "functional": [
                {"code": c, "name": n, "actor": a, "page": p} for c, n, a, p in FUNCTIONAL
            ],
            "non_functional": [
                {"group": g, "requirement": r, "solution": s} for g, r, s in NON_FUNCTIONAL
            ],
        },
    }
    (HERE / "design.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(len(data["captions"]), "hình,", len(data["tables"]), "bảng")
