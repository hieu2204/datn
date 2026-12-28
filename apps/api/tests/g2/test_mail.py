"""Mẫu thư, hộp thư đi và thông báo."""

import pytest
from sqlalchemy import select

from app import mail
from app.core import settings_store
from app.core.config import settings
from app.enums import MailKind
from app.mail import templates
from app.models import Outbox
from app.services import notifications
from tests.g2.helpers import at


def only_mail(db):
    return db.scalars(select(Outbox)).one()


def test_confirmation_matches_design(an, booked, db):
    code = booked(an, at("09:00", 1))["code"]
    letter = only_mail(db)
    assert letter.subject == f"[An Tâm] Xác nhận lịch khám {code} – 09:00 25/12"
    assert letter.to_email == an.account.email
    for part in (letter.html, letter.text):
        assert "Xin chào Người Thử," in part
        assert "Nguyễn Văn An" in part
        assert "ThS.BS Lê Minh · Tim mạch" in part
        assert "09:00 · Thứ Sáu 25/12/2026" in part
        assert "300.000đ · thanh toán tại quầy" in part
        assert "ít nhất 4 tiếng" in part
        assert f"{settings.web_origin}/tai-khoan/lich-hen/{code}" in part
    assert "Đã xác nhận" in letter.html


def test_user_text_is_escaped(an, booked, db):
    an.patient.full_name = "<img src=x onerror=alert(1)>"
    db.commit()
    booked(an, at("09:00", 1), reason="Đau bụng kín")
    letter = only_mail(db)
    assert "<img" not in letter.html
    assert "&lt;img" in letter.html
    assert "Đau bụng kín" not in letter.html + letter.text


def test_otp_code_is_not_in_subject_and_is_secret(db):
    context = {"code": "482913", "purpose": "register", "expires_minutes": 10}
    for _ in range(2):
        mail.enqueue(db, MailKind.otp, "a@antam.example", context, "otp:1", is_secret=True)
    db.commit()
    letter = only_mail(db)
    assert letter.is_secret
    assert "482913" not in letter.subject
    assert "482913" in letter.html
    assert "482913" in letter.text


def test_account_exists(db):
    mail.enqueue(db, MailKind.account_exists, "a@antam.example", {"full_name": "An"}, "exists:1")
    db.commit()
    assert "/quen-mat-khau" in only_mail(db).html


@pytest.mark.parametrize("kind", [MailKind.remind_24h, MailKind.remind_2h])
def test_only_24h_reminder_offers_a_change(an, booked, db, kind):
    booked(an, at("09:00", 1))
    from app.core import clock
    from app.models import Appointment
    from app.services import booking

    appointment = db.scalars(select(Appointment)).one()
    out = booking.to_appointment_out(db, appointment, clock.now(db))
    mail.enqueue(db, kind, "a@antam.example", {"appointment": out}, "remind:x")
    db.commit()
    letter = db.scalars(select(Outbox).where(Outbox.dedupe_key == "remind:x")).one()
    assert ("/doi-lich" in letter.html) == (kind == MailKind.remind_24h)


def test_sender_settings_are_used(db):
    settings_store.set_value(db, "email.sender_name", "Phòng khám Thử")
    settings_store.set_value(db, "email.reply_to", "moi@antam.example")
    mail.enqueue(db, MailKind.account_exists, "a@antam.example", {"full_name": "An"}, "exists:1")
    db.commit()
    assert "Phòng khám Thử" in only_mail(db).html
    assert "moi@antam.example" in only_mail(db).text


def test_notifications_api(an, binh, db):
    for index in range(3):
        for _ in range(2):  # trùng khóa thì bỏ qua
            notifications.notify(
                db, an.account.id, "test", f"Tin {index}", "Nội dung", None, f"n:{index}"
            )
    notifications.notify(db, binh.account.id, "test", "Tin của Bình", "Nội dung", None, "n:b")
    db.commit()
    page = an.get("/api/v1/notifications", params={"page_size": 2}).json()
    assert (page["total"], page["unread"], len(page["items"])) == (3, 3, 2)
    foreign = binh.get("/api/v1/notifications").json()["items"][0]["id"]
    ids = [page["items"][0]["id"], foreign]
    assert an.post("/api/v1/notifications/read", json={"ids": ids}).json() == {"unread": 2}
    assert binh.get("/api/v1/notifications").json()["unread"] == 1
    assert an.post("/api/v1/notifications/read", json={}).json() == {"unread": 0}


def test_footer_has_no_link_on_code_mail_or_localhost():
    def footer(origin: str, kind: MailKind, context: dict) -> str:
        brand = templates.Brand(
            name="An Tâm", reply_to="hotro@antam.example", web_origin=origin, change_hours=4
        )
        return templates.render(kind, context, brand)[2]

    code = {"code": "123456", "purpose": "register", "expires_minutes": 10}
    assert "http" not in footer("https://antam.example", MailKind.otp, code)
    assert "http" not in footer("http://localhost:3100", MailKind.otp, code)
