"""Gửi thư thật qua một máy chủ SMTP giả nằm trong tiến trình test, không gửi gì ra ngoài."""

import smtplib
import socketserver
import ssl
import threading
from datetime import timedelta
from email import message_from_bytes, policy

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app import mail
from app.core import clock, settings_store
from app.core.config import Settings, settings
from app.core.db import SessionLocal
from app.enums import MailKind
from app.mail import outbox
from app.models import Outbox

TO = "nguoinhan@antam.example"


class FakeSmtp(socketserver.ThreadingTCPServer):
    """Nói vừa đủ SMTP. `replies` đổi câu trả lời của một lệnh, ví dụ {"RCPT": "550 khong co"}."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.replies, self.received, self.commands = {}, [], []
        self.on_message = lambda: None


class _Handler(socketserver.StreamRequestHandler):
    def say(self, text):
        self.wfile.write(f"{text}\r\n".encode())

    def handle(self):
        self.say("220 gia")
        for line in self.rfile:
            command = line.decode().strip()
            name = command.split(" ")[0].upper()
            self.server.commands.append(command)
            if name in self.server.replies:
                self.say(self.server.replies[name])
            elif name == "DATA":
                self.say("354 gui di")
                body = b""
                while (part := self.rfile.readline()) != b".\r\n":
                    body += part
                self.server.received.append(message_from_bytes(body, policy=policy.default))
                self.server.on_message()
                self.say("250 da nhan")
            elif name == "QUIT":
                self.say("221 chao")
                return
            else:
                self.say("250 duoc")


@pytest.fixture
def smtp(monkeypatch):
    with FakeSmtp() as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        for name, value in {
            "mail_mode": "smtp",
            "smtp_host": "127.0.0.1",
            "smtp_port": server.server_address[1],
            "smtp_from": "khongtraloi@antam.example",
            "smtp_security": "none",
        }.items():
            monkeypatch.setattr(settings, name, value)
        yield server
        server.shutdown()


def queue(db, key="a", kind=MailKind.account_exists, **options):
    context = {"full_name": "Người Nhận"}
    if kind == MailKind.otp:
        context = {"code": "482913", "purpose": "login", "expires_minutes": 10}
    mail.enqueue(db, kind, TO, context, key, **options)
    db.commit()


def rows(db):
    db.expire_all()
    found = db.scalars(select(Outbox).order_by(Outbox.dedupe_key)).all()
    db.commit()
    return found


def later(monkeypatch, moment):
    monkeypatch.setattr(clock, "real_now", lambda: moment)


def test_sends_a_complete_letter(db, smtp):
    queue(db)
    assert outbox.send_due() == 1
    assert outbox.send_due() == 0
    (letter,) = smtp.received
    (row,) = rows(db)
    assert (row.status, row.attempts) == ("sent", 1)
    assert row.sent_at
    assert (letter["To"], letter["Subject"]) == (TO, row.subject)
    assert letter["From"] == "Bệnh viện An Tâm <khongtraloi@antam.example>"
    assert letter["Reply-To"] == "hotro@antam.example"
    assert letter["Message-ID"] == f"<{row.id}@antam.example>"
    parts = {part.get_content_type(): part.get_content() for part in letter.iter_parts()}
    assert parts["text/plain"].split() == row.text.split()
    assert "Người Nhận" in parts["text/html"]
    assert not any(command.upper().startswith(("AUTH", "STARTTLS")) for command in smtp.commands)


def test_headers_cannot_be_injected(db, smtp):
    settings_store.set_value(db, "email.sender_name", "An Tâm\r\nBcc: la@antam.example")
    queue(db)
    rows(db)[0].subject = "Chào\r\nBcc: la@antam.example\r\n\r\nNội dung giả"
    db.commit()
    assert outbox.send_due() == 1
    (letter,) = smtp.received
    assert letter["Bcc"] is None
    assert letter["Subject"] == "Chào Bcc: la@antam.example Nội dung giả"
    assert [item.upper() for item in smtp.commands if item.upper().startswith("RCPT")] == [
        f"RCPT TO:<{TO}>".upper()
    ]


def test_no_database_lock_while_sending(db, smtp):
    """Máy chủ thư chậm không được giữ khóa dòng thư hay để worker khác gửi lần hai."""
    queue(db)
    seen = []

    def look():
        with SessionLocal.begin() as other:
            seen.append(other.scalars(select(Outbox).with_for_update(nowait=True)).one().status)
        seen.append(outbox.send_due())

    smtp.on_message = look
    assert outbox.send_due() == 1
    assert seen == ["pending", 0]
    assert len(smtp.received) == 1


def test_worker_killed_while_sending(db, smtp, monkeypatch):
    """Không gửi lại ngay; hết hạn nhận thư mới gửi lại, cùng Message-ID để nhận ra bản trùng."""
    queue(db)
    start = clock.real_now()
    with monkeypatch.context() as patch:
        patch.setattr(outbox, "_finish", lambda *_: (_ for _ in ()).throw(KeyboardInterrupt))
        with pytest.raises(KeyboardInterrupt):
            outbox.send_due()
    assert outbox.send_due() == 0
    later(monkeypatch, start + outbox.LEASE + timedelta(seconds=5))
    assert outbox.send_due() == 1
    assert len({letter["Message-ID"] for letter in smtp.received}) == 1
    assert (rows(db)[0].status, rows(db)[0].attempts) == ("sent", 2)


def test_server_down_for_hours_then_back(db, smtp, monkeypatch):
    queue(db, "a")
    queue(db, "b")
    start = clock.real_now()
    smtp.replies["MAIL"] = "451 thu lai sau"
    assert outbox.send_due() == 0
    # Hỏng cả máy chủ thì dừng lượt, không đốt lượt thử của thư kế tiếp.
    assert sorted(row.attempts for row in rows(db)) == [0, 1]
    moment = start
    for _ in range(100):
        moment += timedelta(minutes=2)
        later(monkeypatch, moment)
        outbox.send_due()
    assert moment - start > timedelta(hours=3)
    assert {row.status for row in rows(db)} == {"pending"}
    smtp.replies.clear()
    later(monkeypatch, moment + timedelta(hours=2, minutes=10))
    assert outbox.send_due() == 2


def test_unknown_recipient_is_not_retried_and_does_not_block_others(db, smtp):
    queue(db, "a")
    queue(db, "b")
    smtp.replies["RCPT"] = "550 khong co hop thu"
    assert outbox.send_due() == 0
    assert [(row.status, row.attempts) for row in rows(db)] == [("failed", 1)] * 2


def test_old_code_is_not_sent(db, smtp, monkeypatch):
    queue(db, kind=MailKind.otp, is_secret=True)
    later(monkeypatch, clock.real_now() + timedelta(minutes=11))
    assert outbox.send_due() == 0
    assert (smtp.received, rows(db)[0].status) == ([], "failed")


@pytest.mark.parametrize(("status", "sent"), [("confirmed", 1), ("cancelled", 0)])
def test_reminder_of_a_cancelled_visit_is_not_sent(
    db, smtp, make_account, make_patient, make_doctor, status, sent
):
    from app.services import booking
    from tests.g1.helpers import add_appointment

    account, doctor = make_account(), make_doctor()
    now = clock.now(db)
    visit_at = (now + timedelta(days=1)).replace(minute=0, second=0, microsecond=0)
    visit = add_appointment(db, make_patient(account), doctor, visit_at)
    context = {"appointment": booking.to_appointment_out(db, visit, now)}
    mail.enqueue(db, MailKind.remind_24h, TO, context, "nhac", appointment_id=visit.id)
    visit.status = status
    db.commit()
    assert outbox.send_due() == len(smtp.received) == sent


def test_no_fallback_to_plain_text(db, smtp, monkeypatch):
    """Máy chủ không có STARTTLS thì không gửi, và mật khẩu không được đi ra."""
    monkeypatch.setattr(settings, "smtp_security", "starttls")
    monkeypatch.setattr(settings, "smtp_user", "nguoigui")
    queue(db)
    assert outbox.send_due() == 0
    assert smtp.received == []
    assert not any(command.upper().startswith("AUTH") for command in smtp.commands)


@pytest.mark.parametrize("security", ["starttls", "ssl"])
def test_encryption_comes_before_the_password(db, smtp, monkeypatch, security):
    calls = []

    class Recorder:
        def __init__(self, host, port, *, timeout, context=None):
            assert timeout == outbox.SMTP_TIMEOUT_SECONDS
            calls.append("ssl" if checks(context) else "plain")

        def starttls(self, *, context):
            assert checks(context)
            calls.append("starttls")

        def login(self, user, password):
            calls.append((user, password))

        def send_message(self, *_):
            calls.append("send")

        def quit(self):
            raise smtplib.SMTPServerDisconnected("đứt lúc chào")

        def close(self): ...

    def checks(context):
        return (
            context is not None
            and context.check_hostname
            and context.verify_mode == ssl.CERT_REQUIRED
        )

    monkeypatch.setattr(smtplib, "SMTP", Recorder)
    monkeypatch.setattr(smtplib, "SMTP_SSL", Recorder)
    monkeypatch.setattr(settings, "smtp_security", security)
    monkeypatch.setattr(settings, "smtp_user", "nguoigui")
    monkeypatch.setattr(settings, "smtp_password", type(settings.smtp_password)("matkhau-thu"))
    queue(db)
    assert outbox.send_due() == 1
    first = ["ssl"] if security == "ssl" else ["plain", "starttls"]
    assert calls == [*first, ("nguoigui", "matkhau-thu"), "send"]


def test_errors_in_log_have_no_address(db, smtp, caplog):
    queue(db)
    smtp.replies["RCPT"] = f"550 {TO} khong ton tai"
    outbox.send_due()
    assert "SMTPRecipientsRefused" in caplog.text
    assert TO not in caplog.text


def test_smtp_settings_must_be_complete():
    good = {
        "_env_file": None,
        "database_url": "postgresql+psycopg://a:b@c/d",
        "app_secret": "x" * 64,
        "mail_mode": "smtp",
        "smtp_host": "smtp.antam.example",
        "smtp_from": "a@antam.example",
    }
    assert Settings(**good).smtp_security == "starttls"
    for bad in (
        {"smtp_host": ""},
        {"smtp_from": ""},
        {"smtp_from": "An Tâm <a@antam.example>"},
        {"smtp_from": "a@antam.example\nBcc: b@antam.example"},
        {"smtp_security": "none", "smtp_user": "a"},
    ):
        with pytest.raises(ValidationError):
            Settings(**good | bad)
