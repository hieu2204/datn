"""Vá bảo mật: giới hạn theo IP, hộp thư demo chỉ cho máy này, đăng xuất, xuất và xóa dữ liệu."""

import json
from collections.abc import Callable, Iterator
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.core.security import GUEST_COOKIE
from app.main import create_app
from app.models import Appointment, AppointmentService, Payment, VisitResult, new_id
from app.services import auth
from tests.conftest import TEST_PASSWORD
from tests.g1.helpers import last_code, wrong
from tests.g2.helpers import NOW, at, book

OUTSIDER, OWNER = "203.0.113.7", "198.51.100.9"


@pytest.fixture
def from_ip(api: Any, clean_db: None) -> Iterator[Callable[..., TestClient]]:
    """Trình duyệt có địa chỉ IP cho trước."""
    clients = []

    def create(ip: str, app: Any = None, host: str = "localhost") -> TestClient:
        client = TestClient(
            app or api,
            base_url=f"http://{host}",
            headers={"Origin": "http://localhost:3100"},
            client=(ip, 50000),
        )
        clients.append(client)
        return client

    yield create
    for client in clients:
        client.close()


def post(client: TestClient, path: str, **body: Any) -> Any:
    return client.post(f"/api/v1{path}", json=body)


def sign_in(client: TestClient, email: str, password: str = TEST_PASSWORD) -> Any:
    return post(client, "/auth/login", email=email, password=password, remember=False)


# --- Giới hạn theo IP ----------------------------------------------------------


def test_outsider_cannot_lock_an_account(from_ip, make_account, rate_limit_on):
    email = make_account("patient").email
    outsider = from_ip(OUTSIDER)
    for _ in range(5):
        assert sign_in(outsider, email, "saimatkhau1").status_code == 401
    for _ in range(40):
        assert sign_in(outsider, email, "saimatkhau1").status_code == 429
    assert sign_in(from_ip(OWNER), email).status_code == 200


def test_email_ceiling_stops_guessing_from_many_addresses(
    from_ip, make_account, rate_limit_on, monkeypatch
):
    monkeypatch.setattr(auth, "LOGIN_EMAIL_LIMIT", 6)
    email = make_account("patient").email
    for index in range(6):
        assert sign_in(from_ip(f"203.0.113.{index}"), email, "saimatkhau1").status_code == 401
    assert sign_in(from_ip(OWNER), email).status_code == 429


def test_outsider_cannot_lock_the_owners_code(from_ip, db, make_account, rate_limit_on):
    email = make_account("patient").email
    owner, outsider = from_ip(OWNER), from_ip(OUTSIDER)
    assert post(owner, "/auth/send-otp", email=email, purpose="login").status_code == 202
    code = last_code(db, email)
    guess = {"email": email, "purpose": "login"}
    for _ in range(5):
        last = post(outsider, "/auth/verify-otp", code=wrong(code), **guess)
    assert last.json()["code"] == "OTP_LOCKED"
    assert post(outsider, "/auth/verify-otp", code=code, **guess).json()["code"] == "OTP_LOCKED"
    assert post(owner, "/auth/verify-otp", code=code, **guess).status_code == 200


def test_sending_codes_is_capped_per_address(from_ip, rate_limit_on, monkeypatch):
    monkeypatch.setattr(settings, "ip_otp_limit", 2)
    outsider = from_ip(OUTSIDER)

    def send(client: TestClient, name: str) -> int:
        body = {"email": f"{name}@antam.example", "purpose": "login"}
        return post(client, "/auth/send-otp", **body).status_code

    assert [send(outsider, name) for name in ("a", "b", "c")] == [202, 202, 429]
    assert send(from_ip(OWNER), "c") == 202


def test_new_guest_cookie_does_not_reset_the_chat_limit(from_ip, rate_limit_on, monkeypatch):
    monkeypatch.setattr(settings, "ip_chat_limit", 2)

    def say(client: TestClient, text: str) -> Any:
        return post(
            client,
            "/chat/messages",
            conversation_id=None,
            text=text,
            client_message_id=str(uuid4()),
        )

    hello = "Giờ làm việc của bệnh viện?"
    assert [say(from_ip(OUTSIDER), hello).status_code for _ in range(3)] == [200, 200, 429]
    assert say(from_ip(OWNER), hello).status_code == 200
    red = say(from_ip(OUTSIDER), "Tôi không thở được")
    assert red.status_code == 200 and "115" in red.text


# --- Hộp thư demo, đăng xuất ---------------------------------------------------


@pytest.mark.parametrize(
    ("ip", "host", "headers", "status"),
    [
        ("127.0.0.1", "localhost:3100", {}, 200),
        ("::1", "127.0.0.1:8010", {"X-Forwarded-Host": "localhost:3100"}, 200),
        (OUTSIDER, "localhost:3100", {}, 404),
        ("127.0.0.1", "demo.example.com", {}, 404),
        ("127.0.0.1", "127.0.0.1:8010", {"X-Forwarded-Host": "192.168.1.5:3100"}, 404),
    ],
)
def test_mailbox_answers_this_machine_only(from_ip, ip, host, headers, status):
    client = from_ip(ip, create_app("dev"), host)
    assert client.get("/api/v1/dev/mailbox", headers=headers).status_code == status


def test_logout_forgets_the_guest(client):
    client.cookies.set(GUEST_COOKIE, "khach-truoc")
    answer = client.post("/api/v1/auth/logout")
    assert answer.status_code == 204
    cleared = [
        value
        for value in answer.headers.get_list("set-cookie")
        if value.startswith(f"{GUEST_COOKIE}=")
    ]
    assert cleared and "max-age=0" in cleared[0].lower()


# --- Xuất và xóa dữ liệu -------------------------------------------------------


@pytest.fixture
def visited(db, login, make_account, make_patient, make_doctor):
    """Người đã khám xong, có kết quả, dịch vụ và phiếu thu đã hủy."""
    account = make_account(full_name="Trần Người Thật", phone="0912345678")
    patient = make_patient(account, full_name="Trần Người Thật")
    item = book(
        db,
        patient,
        make_doctor(),
        at("08:00"),
        status="completed",
        completed_at=NOW,
        doctor_note="Gọi Trần Người Thật số 0912345678",
    )
    db.add(
        VisitResult(
            appointment_id=item.id,
            diagnosis="trần người thật bị viêm họng",
            advice="Nhắn 0912345678 khi sốt",
            prescription=[{"name": "Paracetamol", "instruction": "Đưa Trần Người Thật"}],
            updated_at=NOW,
        )
    )
    db.add(
        AppointmentService(
            id=new_id(),
            appointment_id=item.id,
            service_code="xn-mau",
            name="Xét nghiệm máu",
            price=100_000,
            quantity=1,
            created_at=NOW,
        )
    )
    db.add(
        Payment(
            id=new_id(),
            appointment_id=item.id,
            items=[],
            amount=400_000,
            charge_amount=400_000,
            method="cash",
            status="cancelled",
            note="Hủy phiếu đã thu: Trần Người Thật đưa thiếu",
            created_at=NOW,
        )
    )
    db.commit()
    client = login(account)
    client.item_id = item.id
    return client


def test_export_includes_results_and_receipts(visited):
    body = visited.get("/api/v1/me/export").json()
    (item,) = body["appointments"]
    assert item["result"]["advice"] == "Nhắn 0912345678 khi sốt"
    assert item["services"] == [{"name": "Xét nghiệm máu", "price": 100_000, "quantity": 1}]
    assert [row["amount"] for row in item["payments"]] == [400_000]
    assert "Gọi Trần" not in json.dumps(body, ensure_ascii=False)


def test_removal_scrubs_free_text(db, visited):
    assert post(visited, "/me/delete", password=TEST_PASSWORD).status_code == 204
    db.expire_all()
    result = db.get(VisitResult, visited.item_id)
    note = db.get(Appointment, visited.item_id).doctor_note
    receipt = db.scalar(select(Payment.note))
    kept = f"{result.diagnosis} {result.advice} {result.prescription} {note} {receipt}"
    assert "người thật" not in kept.lower() and "0912345678" not in kept
    assert "viêm họng" in result.diagnosis and "đưa thiếu" in receipt
