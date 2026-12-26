"""Đăng nhập Google với máy chủ Google giả: không test nào gọi ra ngoài."""

import base64
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import func, select

from app.core import clock
from app.core.config import settings
from app.models import Account, AuthSession, Consent
from app.services import google
from tests.g1.helpers import last_code

WEB = "http://localhost:3100"
EMAIL = "nguoi.moi@gmail.com"
CLIENT_ID = "ma-ung-dung.apps.googleusercontent.com"
PROFILE = {
    "full_name": "Nguyễn Mới",
    "phone": "0912345678",
    "consent": True,
    "health_consent": True,
}


class FakeGoogle:
    """Giữ thông tin đăng nhập sẽ trả và kiểm lại yêu cầu đổi mã như Google thật."""

    def __init__(self):
        self.claims = {}
        self.response = None
        self.calls = 0
        self.challenge = ""

    def post(self, url, *, data, timeout):
        self.calls += 1
        assert url == "https://oauth2.googleapis.com/token"
        assert data["client_secret"] == "bi-mat"
        assert data["redirect_uri"] == f"{WEB}/api/v1/auth/google/callback"
        digest = hashlib.sha256(data["code_verifier"].encode()).digest()
        assert base64.urlsafe_b64encode(digest).decode().rstrip("=") == self.challenge
        if isinstance(self.response, Exception):
            raise self.response
        if self.response:
            return self.response
        payload = base64.urlsafe_b64encode(json.dumps(self.claims).encode()).decode().rstrip("=")
        return httpx.Response(200, json={"id_token": f"e30.{payload}.chu-ky"})


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", CLIENT_ID)
    monkeypatch.setattr(settings, "google_client_secret", SecretStr("bi-mat"))
    server = FakeGoogle()
    monkeypatch.setattr(google.httpx, "post", server.post)
    return server


def get(client, path, **params):
    return client.get(f"/api/v1/auth/google{path}", params=params, follow_redirects=False)


def start(client, fake, next_path=None):
    answer = get(client, "/start", **({"next": next_path} if next_path else {}))
    assert answer.status_code == 302
    query = {
        name: value[0]
        for name, value in parse_qs(urlsplit(answer.headers["location"]).query).items()
    }
    fake.challenge = query["code_challenge"]
    return query


def sign_in(client, fake, next_path=None, **claims):
    """Đi hết vòng sang Google và trở về, trả phản hồi của callback."""
    query = start(client, fake, next_path)
    fake.claims = {
        "iss": "https://accounts.google.com",
        "aud": CLIENT_ID,
        "sub": "1001",
        "email": EMAIL,
        "email_verified": True,
        "name": "Người Mới",
        "nonce": query["nonce"],
        "exp": datetime.now(UTC).timestamp() + 3600,
    } | claims
    return get(client, "/callback", code="ma-google", state=query["state"])


def complete(client, **changes):
    return client.post("/api/v1/auth/google/complete", json=PROFILE | changes)


def me(client):
    return client.get("/api/v1/me").json()["me"]


def count(db, model=Account):
    db.rollback()
    return db.scalar(select(func.count()).select_from(model))


def account_of(db, email=EMAIL):
    db.rollback()
    return db.scalar(select(Account).where(Account.email == email))


# --- Người mới ---------------------------------------------------------------


def test_new_user_consents_then_signs_in(client, fake, db):
    answer = sign_in(client, fake, "/dat-lich?buoc=2")
    assert answer.headers["location"] == f"{WEB}/dang-ky/google?next=%2Fdat-lich%3Fbuoc%3D2"
    assert count(db) == 0 and me(client) is None, "chưa đồng ý thì chưa có tài khoản"
    state = get(client, "").json()
    assert state == {"enabled": True, "signup": {"email": EMAIL, "full_name": "Người Mới"}}

    created = complete(client)
    assert created.status_code == 200
    assert created.json()["me"]["google_linked"] is True
    assert me(client)["email"] == EMAIL
    account = account_of(db)
    assert (account.google_sub, account.status, account.role) == ("1001", "active", "patient")
    assert account.full_name == PROFILE["full_name"]
    assert account.consent_at and account.consent_version and account.email_verified_at
    assert get(client, "").json()["signup"] is None
    rows = db.scalars(select(Consent)).all()
    assert sorted((row.purpose, row.granted) for row in rows) == [
        ("health_data", True),
        ("terms", True),
    ]


def test_consent_is_required(client, fake, db):
    sign_in(client, fake)
    for field in ("consent", "health_consent"):
        assert complete(client, **{field: False}).status_code == 400
    assert count(db) == 0


def test_second_visit_goes_straight_in(client, new_client, fake):
    sign_in(client, fake)
    complete(client)
    other = new_client()
    # Đổi địa chỉ Gmail vẫn là người đó, vì khớp theo sub.
    answer = sign_in(other, fake, "/tai-khoan/lich-hen", email="ten.moi@gmail.com")
    assert answer.headers["location"] == f"{WEB}/tai-khoan/lich-hen"
    assert me(other)["email"] == EMAIL


def test_double_click_makes_one_account(client, new_client, fake, db):
    sign_in(client, fake)
    clients = [new_client() for _ in range(6)]
    for other in clients:
        other.cookies.update(client.cookies)
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(complete, clients))
    assert {answer.status_code for answer in answers} == {200}
    assert count(db) == 1


def test_google_user_can_set_a_password(client, fake, db):
    sign_in(client, fake)
    complete(client)
    client.post("/api/v1/auth/send-otp", json={"email": EMAIL, "purpose": "reset"})
    body = {"email": EMAIL, "purpose": "reset", "code": last_code(db, EMAIL)}
    token = client.post("/api/v1/auth/verify-otp", json=body).json()["reset_token"]
    reset = {"reset_token": token, "new_password": "matkhau456"}
    assert client.post("/api/v1/auth/reset-password", json=reset).status_code == 204
    login = {"email": EMAIL, "password": "matkhau456", "remember": False}
    assert client.post("/api/v1/auth/login", json=login).status_code == 200


# --- Tài khoản đã có ----------------------------------------------------------


def test_existing_account_is_linked(client, fake, db, make_account):
    account = make_account(email=EMAIL)
    answer = sign_in(client, fake, email=EMAIL.upper())
    assert answer.headers["location"] == f"{WEB}/tai-khoan"
    assert me(client)["id"] == account.id
    assert account_of(db).google_sub == "1001"
    assert count(db) == 1


def test_stranger_pending_signup_is_overwritten(client, new_client, fake, db):
    """Người lạ đăng ký trước bằng email của nạn nhân không giữ được mật khẩu của mình."""
    stranger = new_client()
    trap = {"full_name": "Kẻ Lạ", "email": EMAIL, "phone": "0900000000", "password": "cuakela123"}
    stranger.post("/api/v1/auth/register", json=trap | {"consent": True, "health_consent": True})
    code = last_code(db, EMAIL)

    assert "/dang-ky/google" in sign_in(client, fake).headers["location"]
    assert complete(client).status_code == 200
    account = account_of(db)
    assert (account.full_name, account.phone) == (PROFILE["full_name"], PROFILE["phone"])
    assert count(db, Consent) == 2, "còn lời đồng ý của người lạ"
    login = {"email": EMAIL, "password": trap["password"], "remember": False}
    assert stranger.post("/api/v1/auth/login", json=login).status_code == 401
    body = {"email": EMAIL, "purpose": "register", "code": code}
    assert stranger.post("/api/v1/auth/verify-otp", json=body).json()["code"] == "OTP_EXPIRED"


@pytest.mark.parametrize(
    ("role", "fields"),
    [
        ("admin", {}),
        ("doctor", {}),
        ("receptionist", {}),
        ("patient", {"status": "disabled"}),
        ("patient", {"google_sub": "nguoi-khac"}),
    ],
)
def test_accounts_google_cannot_open(client, fake, db, make_account, role, fields):
    make_account(role, email=EMAIL, **fields)
    before = account_of(db).google_sub
    answer = sign_in(client, fake, "/tai-khoan")
    assert answer.headers["location"] == f"{WEB}/dang-nhap?google=khong-dung-duoc&next=%2Ftai-khoan"
    assert me(client) is None
    assert account_of(db).google_sub == before


@pytest.mark.parametrize(
    ("claims", "allowed"),
    [
        ({"email": "a@congty.vn"}, False),
        ({"email": "a@congty.vn", "hd": "congty.vn"}, True),
        ({"email": "a@gmail.com.evil.vn"}, False),
        ({"email_verified": False}, False),
        ({"email_verified": "true"}, False),
        ({"email": None}, False),
    ],
)
def test_only_emails_google_controls(client, fake, make_account, claims, allowed):
    make_account(email="a@congty.vn")
    answer = sign_in(client, fake, **claims)
    assert ("google=khong-ho-tro" in answer.headers["location"]) is not allowed
    assert (me(client) is not None) is allowed


# --- Yêu cầu giả, hỏng, hết hạn -------------------------------------------------


def test_state_belongs_to_this_browser(client, new_client, fake, db):
    """Kẻ xấu gửi đường dẫn callback của mình cho nạn nhân thì nạn nhân không bị đăng nhập hộ."""
    query = start(client, fake)
    for victim, state in ((new_client(), query["state"]), (client, "sai"), (client, None)):
        params = {"code": "x"} | ({"state": state} if state else {})
        answer = get(victim, "/callback", **params)
        assert answer.headers["location"] == f"{WEB}/dang-nhap?google=het-han"
    assert fake.calls == 0
    assert count(db, AuthSession) == 0


def test_flow_and_signup_expire(client, fake, db, monkeypatch):
    query = start(client, fake)
    late = datetime.now(UTC) + timedelta(minutes=11)
    monkeypatch.setattr(clock, "real_now", lambda: late)
    answer = get(client, "/callback", code="x", state=query["state"])
    assert "google=het-han" in answer.headers["location"]

    sign_in(client, fake, exp=late.timestamp() + 3600)
    monkeypatch.setattr(clock, "real_now", lambda: late + timedelta(minutes=16))
    assert get(client, "").json()["signup"] is None
    assert complete(client).json()["code"] == "GOOGLE_EXPIRED"
    assert count(db) == 0


def test_forged_signup_cookie(client, new_client, fake, db):
    sign_in(client, fake)
    real = client.cookies["antam_google_signup"]
    body, signature = real.split(".")
    data = json.loads(base64.urlsafe_b64decode(body)) | {"email": "nan-nhan@gmail.com"}
    forged = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
    flow = _flow_cookie(new_client(), fake)
    for value in (f"{forged}.{signature}", body, "", "a.b.c", flow):
        attacker = new_client()
        attacker.cookies.set("antam_google_signup", value)
        assert complete(attacker).json()["code"] == "GOOGLE_EXPIRED"
    assert count(db) == 0


def _flow_cookie(client, fake):
    start(client, fake)
    return client.cookies["antam_google_flow"]


@pytest.mark.parametrize(
    "claims",
    [
        {"iss": "https://evil.example"},
        {"aud": "ung-dung-khac"},
        {"nonce": "cu"},
        {"exp": 1},
        {"exp": "mai"},
        {"sub": None, "aud": None},
    ],
)
def test_bad_id_token(client, fake, claims):
    assert sign_in(client, fake, **claims).headers["location"].endswith("google=loi")
    assert me(client) is None


@pytest.mark.parametrize(
    "response",
    [
        httpx.ConnectTimeout("chậm"),
        httpx.Response(400, json={"error": "invalid_grant"}),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json=["la"]),
        httpx.Response(200, json={"id_token": "a.%%%.b"}),
        httpx.Response(200, json={"id_token": "khong-co-dau-cham"}),
    ],
)
def test_google_unreachable_or_broken(client, fake, response):
    fake.response = response
    assert sign_in(client, fake).headers["location"] == f"{WEB}/dang-nhap?google=loi"


def test_user_cancels(client, fake):
    query = start(client, fake, "/dat-lich")
    answer = get(client, "/callback", error="access_denied", state=query["state"])
    assert answer.headers["location"] == f"{WEB}/dang-nhap?google=da-huy&next=%2Fdat-lich"


@pytest.mark.parametrize(
    "target",
    ["//evil.example", "/\\evil.example", "https://evil.example", "/\t/evil.example", "/api/v1/me"],
)
def test_next_stays_on_site(client, fake, make_account, target):
    make_account(email=EMAIL)
    assert sign_in(client, fake, target).headers["location"] == f"{WEB}/tai-khoan"


def test_long_unicode_next_keeps_cookie_small(client, fake):
    start(client, fake, "/" + "ệ" * 500)
    assert len(client.cookies["antam_google_flow"]) < 3500


def test_cookies_are_locked_down(client, fake):
    header = get(client, "/start").headers["set-cookie"].lower()
    assert "httponly" in header and "samesite=lax" in header


def test_switching_account_drops_old_session(client, fake, db, make_account, login):
    browser = login(make_account())
    make_account(email=EMAIL)
    sign_in(browser, fake)
    assert me(browser)["email"] == EMAIL
    assert count(db, AuthSession) == 1


def test_disabled_without_configuration(client):
    assert get(client, "").json() == {"enabled": False, "signup": None}
    assert get(client, "/start").headers["location"] == f"{WEB}/dang-nhap?google=loi"
