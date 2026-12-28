"""Mẫu thư theo docs/thiet-ke/man-hinh/email-xac-nhan.png.

Mỗi loại thư chỉ khai nội dung (`Letter`); hai hàm cuối tệp dựng ra HTML và văn bản thuần.
Ứng dụng email không đọc biến CSS và SVG nên màu viết thẳng, không có icon.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from html import escape
from typing import Any
from urllib.parse import urlsplit

from app.core.clock import to_vn
from app.core.config import ROOT_DIR
from app.enums import ActionReason, MailKind, OtpPurpose
from app.schemas.booking import AppointmentOut

WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật")
OTP_PURPOSES = {
    OtpPurpose.register: "xác thực email khi đăng ký tài khoản",
    OtpPurpose.login: "đăng nhập",
    OtpPurpose.reset: "đặt lại mật khẩu",
}
# Không nêu lý do riêng của bác sĩ.
AFFECTED_CAUSES = {
    ActionReason.doctor_leave: "bác sĩ nghỉ vào giờ này",
    ActionReason.holiday: "bệnh viện nghỉ lễ vào ngày này",
    ActionReason.shift_removed: "bác sĩ đã đổi ca làm việc",
    ActionReason.doctor_inactive: "bác sĩ đã ngừng nhận khám",
}
# Màu chữ, màu nền của nhãn đầu thư.
TONES = {
    "success": ("#197b49", "#e5f5ec"),
    "info": ("#0957a6", "#eaf3fd"),
    "danger": ("#c2362b", "#fdecea"),
}


@dataclass(frozen=True, slots=True)
class Brand:
    name: str
    reply_to: str
    web_origin: str
    change_hours: int


@dataclass(slots=True)
class Letter:
    subject: str
    preheader: str
    badge: str
    greeting: str
    intro: str
    tone: str = "success"
    code: str | None = None
    rows: list[tuple[str, str]] = field(default_factory=list)
    # (nhãn, địa chỉ); nút đầu là nút chính.
    buttons: list[tuple[str, str]] = field(default_factory=list)
    note: str | None = None


@lru_cache
def _hospital() -> dict[str, Any]:
    path = ROOT_DIR / "an-tam-data" / "seed" / "hospital.json"
    return json.loads(path.read_text(encoding="utf-8"))


def render(kind: MailKind, context: dict[str, Any], brand: Brand) -> tuple[str, str, str]:
    """Trả (tiêu đề, HTML, văn bản thuần)."""
    if kind == MailKind.otp:
        letter = _otp(context)
    elif kind == MailKind.account_exists:
        letter = _account_exists(context, brand)
    else:
        letter = _appointment(kind, context, brand)
    return letter.subject, _to_html(letter, brand), _to_text(letter, brand)


# --- Nội dung ----------------------------------------------------------------


def _otp(context: dict[str, Any]) -> Letter:
    purpose = OTP_PURPOSES[OtpPurpose(context["purpose"])]
    minutes = context["expires_minutes"]
    # Mã không nằm ở tiêu đề: admin xem được danh sách tiêu đề.
    return Letter(
        subject="[An Tâm] Mã xác thực của bạn",
        preheader=f"Mã dùng để {purpose}, có hiệu lực {minutes} phút",
        badge="Mã xác thực",
        tone="info",
        greeting="Xin chào,",
        intro=f"Đây là mã để {purpose}. Mã có hiệu lực trong {minutes} phút và chỉ dùng một lần.",
        code=context["code"],
        note="Không gửi mã này cho bất kỳ ai, kể cả nhân viên bệnh viện. "
        "Nếu bạn không yêu cầu mã, hãy bỏ qua email này.",
    )


def _account_exists(context: dict[str, Any], brand: Brand) -> Letter:
    return Letter(
        subject="[An Tâm] Email này đã có tài khoản",
        preheader="Bạn có thể đăng nhập hoặc đặt lại mật khẩu",
        badge="Tài khoản đã tồn tại",
        tone="info",
        greeting=f"Xin chào {context['full_name']},",
        intro="Vừa có yêu cầu đăng ký bằng email này, nhưng email đã có tài khoản. "
        "Nếu đó là bạn, hãy đăng nhập hoặc đặt lại mật khẩu.",
        buttons=[
            ("Đăng nhập", f"{brand.web_origin}/dang-nhap"),
            ("Quên mật khẩu", f"{brand.web_origin}/quen-mat-khau"),
        ],
        note="Nếu bạn không thực hiện yêu cầu này, hãy bỏ qua email. "
        "Tài khoản của bạn không thay đổi.",
    )


def _appointment(kind: MailKind, context: dict[str, Any], brand: Brand) -> Letter:
    item: AppointmentOut = context["appointment"]
    starts_at = to_vn(item.starts_at)
    short_time = f"{starts_at:%H:%M %d/%m}"
    doctor = f"{item.doctor.display_name} · {item.doctor.department.name}"
    page = f"{brand.web_origin}/tai-khoan/lich-hen/{item.code}"
    rows = [
        ("Mã lịch hẹn", item.code),
        ("Người khám", item.patient.full_name),
        ("Bác sĩ", doctor),
        ("Thời gian", _long_time(item.starts_at)),
        ("Địa điểm", item.doctor.room),
        ("Phí khám", f"{_money(item.fee)} · thanh toán tại quầy"),
    ]
    view, change = ("Xem lịch hẹn", page), ("Đổi lịch", f"{page}/doi-lich")
    arrive = (
        "Vui lòng đến quầy tiếp đón tầng 1 trước giờ khám 15 phút "
        "và mang theo CCCD, thẻ BHYT (nếu có)."
    )
    change_rule = (
        f"Cần đổi hoặc hủy? Thực hiện trước giờ khám ít nhất {brand.change_hours} tiếng. "
        f"Mỗi lịch được đổi tối đa {item.max_reschedules} lần."
    )
    greeting = f"Xin chào {context.get('full_name') or item.patient.full_name},"

    if kind == MailKind.booking_confirmed:
        return Letter(
            subject=f"[An Tâm] Xác nhận lịch khám {item.code} – {short_time}",
            preheader=f"Lịch khám {item.doctor.department.name} với {item.doctor.display_name} "
            "đã được xác nhận",
            badge="✓ Đã xác nhận",
            greeting=greeting,
            intro=f"Lịch khám đã được đặt thành công. {arrive}",
            rows=rows,
            buttons=[view],
            note=change_rule,
        )
    if kind == MailKind.booking_rescheduled:
        rows[3:4] = [
            ("Thời gian mới", _long_time(item.starts_at)),
            ("Thời gian cũ", _long_time(context["old_starts_at"])),
        ]
        left = item.max_reschedules - item.reschedule_count
        return Letter(
            subject=f"[An Tâm] Đã đổi lịch khám {item.code} sang {short_time}",
            preheader=f"Giờ khám mới với {item.doctor.display_name}: {_long_time(item.starts_at)}",
            badge="Đã đổi lịch",
            greeting=greeting,
            intro=f"Lịch khám đã chuyển sang giờ mới, mã lịch hẹn giữ nguyên. {arrive}",
            rows=rows,
            buttons=[view],
            note=f"Lịch này còn đổi được {left} lần, trước giờ khám ít nhất "
            f"{brand.change_hours} tiếng."
            if left > 0
            else "Lịch này đã đổi đủ số lần cho phép. Bạn vẫn hủy được trước giờ khám ít nhất "
            f"{brand.change_hours} tiếng.",
        )
    if kind == MailKind.booking_cancelled:
        return Letter(
            subject=f"[An Tâm] Đã hủy lịch khám {item.code} – {short_time}",
            preheader=f"Lịch khám với {item.doctor.display_name} đã được hủy",
            badge="Đã hủy",
            tone="danger",
            greeting=greeting,
            intro="Lịch khám dưới đây đã được hủy. Bạn không phải trả khoản phí nào.",
            rows=rows[:4],
            buttons=[
                ("Đặt lịch mới", f"{brand.web_origin}/dat-lich?buoc=2&bac-si={item.doctor.id}")
            ],
        )
    if kind == MailKind.booking_affected:
        return _affected(item, rows[:5], greeting, brand)
    if kind == MailKind.remind_24h:
        return Letter(
            subject=f"[An Tâm] Nhắc lịch khám {item.code} – {short_time}",
            preheader=f"Bạn có lịch khám với {item.doctor.display_name} trong 24 giờ tới",
            badge="Nhắc lịch khám",
            tone="info",
            greeting=greeting,
            intro=f"Lịch khám của {item.patient.full_name} sẽ diễn ra trong 24 giờ tới. {arrive}",
            rows=rows,
            buttons=[view, change] if item.can_reschedule else [view],
            note=change_rule,
        )
    # remind_2h: đã quá hạn đổi, hủy nên không có nút và không nhắc tới việc đó.
    return Letter(
        subject=f"[An Tâm] Sắp tới giờ khám {item.code} – {short_time}",
        preheader=f"Còn chưa tới 2 giờ nữa là tới giờ khám với {item.doctor.display_name}",
        badge="Sắp tới giờ khám",
        tone="info",
        greeting=greeting,
        intro=f"Lịch khám của {item.patient.full_name} sẽ bắt đầu lúc {starts_at:%H:%M}. {arrive}",
        rows=rows,
        buttons=[view],
        note=f"Nếu không thể đến, vui lòng gọi hotline {_hospital()['hotline']}.",
    )


def _affected(
    item: AppointmentOut, rows: list[tuple[str, str]], greeting: str, brand: Brand
) -> Letter:
    page = f"{brand.web_origin}/tai-khoan/lich-hen/{item.code}"
    short_time = f"{to_vn(item.starts_at):%H:%M %d/%m}"
    cause = AFFECTED_CAUSES[item.needs_action_reason]
    view = ("Xem lịch hẹn", page)
    if item.needs_action_reason == ActionReason.doctor_inactive:
        # Đổi lịch phải giữ nguyên bác sĩ nên không mời chọn giờ khác.
        todo = "Mời bạn đặt lịch với bác sĩ khác, có sẵn nút trong trang lịch hẹn."
        note = "Bạn hủy lịch cũ lúc nào cũng được, không mất phí."
        buttons = [view]
    else:
        todo = "Vui lòng chọn giờ khác, bệnh viện không phục vụ được giờ đã hẹn."
        buttons = [("Chọn giờ khác", f"{page}/doi-lich"), view]
        note = "Bạn đổi hoặc hủy lịch này lúc nào cũng được, không tính vào số lần đổi."
    return Letter(
        subject=f"[An Tâm] Lịch khám {item.code} cần thay đổi – {short_time}",
        preheader=f"Lịch khám với {item.doctor.display_name} không thực hiện được như đã hẹn",
        badge="Cần thay đổi lịch",
        tone="danger",
        greeting=greeting,
        intro=f"Rất xin lỗi, lịch khám dưới đây không thực hiện được vì {cause}. {todo}",
        rows=rows,
        buttons=buttons,
        note=f"{note} Lịch này không bị tính vắng mặt. "
        f"Cần hỗ trợ, vui lòng gọi hotline {_hospital()['hotline']}.",
    )


def _long_time(value: datetime) -> str:
    local = to_vn(value)
    return f"{local:%H:%M} · {WEEKDAYS[local.weekday()]} {local:%d/%m/%Y}"


def _money(amount: int) -> str:
    return f"{amount:,}đ".replace(",", ".")


# --- Dựng HTML và văn bản ----------------------------------------------------

FONT = "'Be Vietnam Pro','Segoe UI',Roboto,Arial,sans-serif"


def _to_html(letter: Letter, brand: Brand) -> str:
    color, background = TONES[letter.tone]
    parts = [
        f'<span style="display:inline-block;padding:8px 14px;border-radius:999px;'
        f"background:{background};color:{color};font-size:14px;font-weight:600;"
        f'line-height:20px">{escape(letter.badge)}</span>',
        f'<h1 style="margin:16px 0 12px;font-size:19px;line-height:28px;font-weight:700;'
        f'color:#0f1b2d">{escape(letter.greeting)}</h1>',
        f'<p style="margin:0 0 16px;font-size:15px;line-height:23px;color:#0f1b2d">'
        f"{escape(letter.intro)}</p>",
    ]
    if letter.code:
        parts.append(
            f'<p style="margin:0 0 16px;padding:18px;border-radius:12px;background:#eaf3fd;'
            f"text-align:center;font-size:32px;line-height:40px;font-weight:700;"
            f'letter-spacing:8px;color:#0957a6">{escape(letter.code)}</p>'
        )
    if letter.rows:
        parts.append(_rows_html(letter.rows))
    if letter.buttons:
        parts.append(
            '<div style="margin:0 0 8px">'
            + "".join(
                _button_html(label, url, primary=index == 0)
                for index, (label, url) in enumerate(letter.buttons)
            )
            + "</div>"
        )
    if letter.note:
        parts.append(
            f'<p style="margin:8px 0 0;font-size:14px;line-height:21px;color:#536173">'
            f"{escape(letter.note)}</p>"
        )
    footer = "<br>".join(escape(line) for line in _footer(letter, brand))
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>{escape(letter.subject)}</title>
</head>
<body style="margin:0;padding:0;background:#e2f2ef;font-family:{FONT}">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{escape(letter.preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#e2f2ef">
<tr><td align="center" style="padding:32px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" \
style="max-width:600px;background:#ffffff;border-radius:12px;overflow:hidden">
<tr><td style="padding:20px 32px;background:#102f3d;color:#ffffff">
<span style="display:inline-block;width:28px;height:28px;border-radius:10px;background:#ffffff;\
color:#102f3d;font-size:20px;line-height:28px;font-weight:700;text-align:center;\
vertical-align:middle">+</span>
<span style="margin-left:8px;font-size:18px;font-weight:600;vertical-align:middle">\
{escape(brand.name)}</span>
</td></tr>
<tr><td style="padding:28px 32px">
{"".join(parts)}
</td></tr>
<tr><td style="padding:20px 32px;background:#f7f9f8;font-size:13px;line-height:22px;color:#536173">
{footer}
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>
"""


def _rows_html(rows: list[tuple[str, str]]) -> str:
    body = "".join(
        f'<tr><td style="padding:5px 12px 5px 0;color:#536173;vertical-align:top">'
        f'{escape(label)}</td><td align="right" style="padding:5px 0;font-weight:600;'
        f'color:{"#0957a6" if index == 0 else "#0f1b2d"}">{escape(value)}</td></tr>'
        for index, (label, value) in enumerate(rows)
    )
    return (
        '<div style="margin:0 0 16px;padding:10px 20px;border-radius:12px;background:#eaf3fd">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'style="font-size:15px;line-height:20px">{body}</table></div>'
    )


def _button_html(label: str, url: str, *, primary: bool) -> str:
    look = "background:#125eb4;color:#ffffff" if primary else "background:#ffffff;color:#0957a6"
    return (
        f'<a href="{escape(url)}" style="display:inline-block;margin:0 10px 8px 0;'
        f"padding:11px 23px;border:1px solid #125eb4;border-radius:12px;{look};"
        f'font-size:15px;line-height:20px;font-weight:600;text-decoration:none">'
        f"{escape(label)}</a>"
    )


def _footer(letter: Letter, brand: Brand) -> list[str]:
    hospital = _hospital()
    lines = [
        f"{hospital['address']} · Hotline {hospital['hotline']} · Cấp cứu {hospital['emergency']}",
        f"Email tự động, vui lòng không trả lời. Cần hỗ trợ, gửi thư tới {brand.reply_to}.",
    ]
    # Thư chứa mã không cần link đổi lịch.
    # Link localhost người nhận không mở được, lại dễ bị coi là thư rác.
    if not letter.code and urlsplit(brand.web_origin).hostname not in ("localhost", "127.0.0.1"):
        lines.append(f"Đổi lịch, hủy lịch tại {brand.web_origin}/tai-khoan/lich-hen")
    return [*lines, "Đồ án tốt nghiệp, dữ liệu minh họa."]


def _to_text(letter: Letter, brand: Brand) -> str:
    blocks = [letter.greeting, letter.intro]
    if letter.code:
        blocks.append(f"Mã xác thực: {letter.code}")
    if letter.rows:
        blocks.append("\n".join(f"{label}: {value}" for label, value in letter.rows))
    if letter.buttons:
        blocks.append("\n".join(f"{label}: {url}" for label, url in letter.buttons))
    if letter.note:
        blocks.append(letter.note)
    blocks.append("\n".join(["--", brand.name, *_footer(letter, brand)]))
    return "\n\n".join(blocks) + "\n"
