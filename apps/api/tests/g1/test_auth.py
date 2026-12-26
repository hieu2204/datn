from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.core import clock
from app.core.db import SessionLocal
from app.core.security import Actor
from app.models import Account, AuthSession, Consent, Otp
from app.services import accounts, auth
from tests.conftest import TEST_PASSWORD
from tests.g1.helpers import last_code, mails, wrong

EMAIL = "moi@antam.example"
SIGN_UP = {
    "full_name": "Nguyễn Thị Mới",
    "email": EMAIL,
    "phone": "0912 345 678",
    "password": "matkhau123",
    "consent": True,
    "health_consent": True,
}


@pytest.fixture
def at(monkeypatch):
    """at(phút) → đồng hồ thật nhảy tới mốc đó kể từ lúc bắt đầu test."""
    start = datetime.now(UTC)

    def jump(minutes: float) -> None:
        moment = start + timedelta(minutes=minutes)
        monkeypatch.setattr(clock, "real_now", lambda: moment)

    jump(0)
    return jump


def post(client, path, **body):
    return client.post(f"/api/v1{path}", json=body)


def verify(client, code, purpose="register", email=EMAIL, **extra):
    return post(client, "/auth/verify-otp", email=email, purpose=purpose, code=code, **extra)


def test_register_then_verify_signs_in(client, db):
    sent = post(client, "/auth/register", **SIGN_UP)
    assert sent.status_code == 202
    assert sent.json() == {"email": EMAIL, "expires_in": 600, "resend_after": 60}
    assert (
        post(client, "/auth/login", email=EMAIL, password="matkhau123", remember=False).json()[
            "code"
        ]
        == "INVALID_CREDENTIALS"
    )
    answer = verify(client, last_code(db, EMAIL))
    me = answer.json()["me"]
    assert answer.status_code == 200
    assert (me["email"], me["role"], me["home_path"]) == (EMAIL, "patient", "/tai-khoan")
    assert me["phone_masked"] == "09xx xxx 678"
    assert client.get("/api/v1/me").json()["me"]["id"] == me["id"]
    account = db.scalar(select(Account).where(Account.email == EMAIL))
    assert account.consent_at and account.consent_version and account.email_verified_at


@pytest.mark.parametrize("field", ["consent", "health_consent"])
@pytest.mark.parametrize("consent", [False, None])
def test_no_consent_no_account(client, db, consent, field):
    body = SIGN_UP | {field: consent}
    if consent is None:
        del body[field]
    answer = post(client, "/auth/register", **body)
    assert answer.status_code == 400
    assert list(answer.json()["details"]["fields"]) == [field]
    assert db.scalar(select(func.count()).select_from(Account)) == 0
    assert mails(db, EMAIL) == []


def test_otp_expires_after_ten_minutes(client, db, at):
    post(client, "/auth/register", **SIGN_UP)
    code = last_code(db, EMAIL)
    at(10)
    assert verify(client, code).json()["code"] == "OTP_EXPIRED"
    at(9.99)
    assert verify(client, code).status_code == 200


def test_otp_works_once(client, new_client, db):
    post(client, "/auth/register", **SIGN_UP)
    code = last_code(db, EMAIL)
    assert verify(client, code).status_code == 200
    assert verify(new_client(), code).json()["code"] == "OTP_EXPIRED"


def test_five_wrong_codes_lock_for_fifteen_minutes(client, db, at):
    post(client, "/auth/register", **SIGN_UP)
    code = last_code(db, EMAIL)
    for left in (4, 3, 2, 1):
        answer = verify(client, wrong(code))
        assert (answer.status_code, answer.json()["code"]) == (400, "OTP_INVALID")
        assert answer.json()["details"] == {"attempts_left": left}
    fifth = verify(client, wrong(code))
    assert (fifth.status_code, fifth.json()["code"]) == (429, "OTP_LOCKED")
    assert fifth.json()["details"] == {"retry_after": 900}
    # Mã đúng cũng không dùng được, và không xin mã mới để thoát khóa.
    assert verify(client, code).json()["code"] == "OTP_LOCKED"
    at(14.9)
    resend = post(client, "/auth/send-otp", email=EMAIL, purpose="register")
    assert resend.json()["code"] == "OTP_LOCKED"
    # Khóa theo email và mục đích: mục đích khác không bị ảnh hưởng.
    assert post(client, "/auth/send-otp", email=EMAIL, purpose="login").status_code == 202
    at(15.1)
    assert verify(client, code).json()["code"] == "OTP_EXPIRED"
    at(16.2)
    assert post(client, "/auth/send-otp", email=EMAIL, purpose="register").status_code == 202
    assert verify(client, last_code(db, EMAIL)).status_code == 200


def test_resend_waits_sixty_seconds_and_replaces_the_code(client, db, at):
    post(client, "/auth/register", **SIGN_UP)
    old = last_code(db, EMAIL)
    at(0.5)
    early = post(client, "/auth/send-otp", email=EMAIL, purpose="register")
    assert (early.status_code, early.json()["code"]) == (429, "RATE_LIMITED")
    assert early.json()["details"] == {"retry_after": 30}
    at(1)
    assert post(client, "/auth/send-otp", email=EMAIL, purpose="register").status_code == 202
    new = last_code(db, EMAIL)
    if new != old:
        assert verify(client, old).json()["code"] == "OTP_INVALID"
    assert verify(client, new).status_code == 200


def test_five_otps_per_hour(client, at, rate_limit_on):
    # Neo vào đầu giờ để cả sáu lần nằm trong một cửa sổ.
    base = 60 - datetime.now(UTC).minute + 1
    for index in range(5):
        at(base + index * 2)
        assert post(client, "/auth/send-otp", email=EMAIL, purpose="login").status_code == 202
    at(base + 10)
    answer = post(client, "/auth/send-otp", email=EMAIL, purpose="login")
    assert (answer.status_code, answer.json()["code"]) == (429, "RATE_LIMITED")


def test_unknown_email_answers_like_a_real_one(client, db, make_account):
    known = make_account("patient", email="co@antam.example")
    staff = make_account("doctor", email="bs@antam.example")
    unknown = "la@antam.example"

    def login(email):
        answer = post(client, "/auth/login", email=email, password="saimatkhau1", remember=False)
        return answer.status_code, answer.json()

    assert login(known.email) == login(unknown) == login(staff.email)
    assert login(unknown)[1]["code"] == "INVALID_CREDENTIALS"

    for purpose in ("login", "reset", "register"):
        shapes = []
        for email in (known.email, unknown, staff.email):
            sent = post(client, "/auth/send-otp", email=email, purpose=purpose)
            again = post(client, "/auth/send-otp", email=email, purpose=purpose)
            guess = verify(client, "000000", purpose, email)
            shapes.append(
                (
                    sent.status_code,
                    sent.json() | {"email": ""},
                    again.status_code,
                    guess.json()["code"],
                    guess.json()["details"],
                )
            )
        assert shapes[0] == shapes[1] == shapes[2]
    assert mails(db, unknown) == mails(db, staff.email) == []
    assert len(mails(db, known.email)) == 2


def test_register_with_existing_email(client, db, make_account):
    account = make_account("patient", email=EMAIL, full_name="Chủ Cũ")
    answer = post(client, "/auth/register", **SIGN_UP)
    assert answer.status_code == 202
    assert answer.json() == {"email": EMAIL, "expires_in": 600, "resend_after": 60}
    assert [mail.kind for mail in mails(db, EMAIL)] == ["account_exists"]
    db.refresh(account)
    assert account.full_name == "Chủ Cũ"


def test_register_again_before_verifying_uses_new_details(client, db, at):
    post(client, "/auth/register", **SIGN_UP)
    at(2)
    post(client, "/auth/register", **SIGN_UP | {"full_name": "Tên Đúng", "password": "khac12345"})
    assert verify(client, last_code(db, EMAIL)).json()["me"]["full_name"] == "Tên Đúng"
    assert db.scalar(select(func.count()).select_from(Account)) == 1
    assert (
        post(client, "/auth/login", email=EMAIL, password="khac12345", remember=False).status_code
        == 200
    )


def test_register_again_replaces_the_consents(client, db, at):
    post(client, "/auth/register", **SIGN_UP)
    first = {row.id for row in db.scalars(select(Consent))}
    db.rollback()
    at(2)
    post(client, "/auth/register", **SIGN_UP)
    rows = db.scalars(select(Consent)).all()
    account = db.scalar(select(Account))
    assert sorted(row.purpose for row in rows) == ["health_data", "terms"]
    assert first.isdisjoint(row.id for row in rows)
    for row in rows:
        assert (row.account_id, row.granted) == (account.id, True)
        assert (row.version, row.created_at) == (account.consent_version, account.consent_at)


def test_existing_account_gets_no_consent_from_a_stranger(client, db, make_account):
    make_account("patient", email=EMAIL)
    post(client, "/auth/register", **SIGN_UP)
    assert db.scalars(select(Consent)).all() == []


@pytest.mark.parametrize("change", ["disable", "reset"])
def test_account_changed_while_the_password_is_checked(
    client, db, make_account, monkeypatch, change
):
    """Khóa tài khoản hay cấp mật khẩu mới chen vào giữa lúc đăng nhập: không được để lại phiên."""
    admin, staff = Actor.of(make_account("admin")), make_account("receptionist")
    verify_password = auth.verify_password

    def slow(password_hash, password):
        valid = verify_password(password_hash, password)
        with SessionLocal.begin() as other:
            act = accounts.disable_account if change == "disable" else accounts.reset_staff_password
            act(other, admin, staff.id)
        return valid

    monkeypatch.setattr(auth, "verify_password", slow)
    answer = post(client, "/auth/staff/login", email=staff.email, password=TEST_PASSWORD)
    assert (answer.status_code, answer.json()["code"]) == (401, "INVALID_CREDENTIALS")
    assert db.scalar(select(func.count()).select_from(AuthSession)) == 0


def test_disabling_waits_for_a_login_in_progress(client, db, make_account, monkeypatch):
    """Lệnh khóa đến khi phiên đang được tạo phải thấy và xóa phiên đó."""
    admin, staff = Actor.of(make_account("admin")), make_account("receptionist")
    create_session = auth.create_session
    pool = ThreadPoolExecutor(1)
    started = []

    def disable():
        with SessionLocal.begin() as other:
            accounts.disable_account(other, admin, staff.id)

    def slow(*args, **options):
        started.append(pool.submit(disable))
        with pytest.raises(TimeoutError):
            started[0].result(timeout=0.5)
        return create_session(*args, **options)

    monkeypatch.setattr(auth, "create_session", slow)
    post(client, "/auth/staff/login", email=staff.email, password=TEST_PASSWORD)
    started[0].result(timeout=10)
    pool.shutdown()
    assert db.scalar(select(func.count()).select_from(AuthSession)) == 0


def test_login_remember_and_logout(client, db, make_account):
    account = make_account("patient")

    def login(remember):
        return post(
            client,
            "/auth/login",
            email=account.email.upper(),
            password=TEST_PASSWORD,
            remember=remember,
        )

    short = login(False)
    assert short.status_code == 200
    cookie = short.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "max-age" not in cookie
    first = client.cookies["antam_session"]
    assert "max-age=2592000" in login(True).headers["set-cookie"].lower()
    assert client.cookies["antam_session"] != first
    # Đăng nhập lại trên cùng trình duyệt không để phiên cũ sống tiếp.
    assert db.scalar(select(func.count()).select_from(AuthSession)) == 1
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/me").json()["me"] is None
    db.rollback()
    assert db.scalar(select(func.count()).select_from(AuthSession)) == 0


@pytest.mark.parametrize(
    ("role", "home"), [("receptionist", "/le-tan"), ("doctor", "/bs"), ("admin", "/quan-tri")]
)
def test_staff_session_is_short(client, db, make_account, role, home):
    account = make_account(role)
    answer = post(client, "/auth/staff/login", email=account.email, password=TEST_PASSWORD)
    assert answer.json()["me"]["home_path"] == home
    assert "max-age" not in answer.headers["set-cookie"].lower()
    session = db.scalar(select(AuthSession))
    assert session.expires_at - session.created_at == timedelta(hours=8)


def test_disabled_account_cannot_login(client, make_account):
    account = make_account("patient", status="disabled")
    answer = post(
        client, "/auth/login", email=account.email, password=TEST_PASSWORD, remember=False
    )
    assert answer.json()["code"] == "INVALID_CREDENTIALS"


def test_five_wrong_passwords_block_login(client, make_account, at, rate_limit_on):
    account = make_account("patient")
    at(15 - datetime.now(UTC).minute % 15 + 1)

    def login(password):
        return post(client, "/auth/login", email=account.email, password=password, remember=False)

    for _ in range(5):
        assert login("saimatkhau1").status_code == 401
    blocked = login(TEST_PASSWORD)
    assert (blocked.status_code, blocked.json()["code"]) == (429, "RATE_LIMITED")
    assert 0 < blocked.json()["details"]["retry_after"] <= 900


def test_login_by_otp(client, db, make_account):
    account = make_account("patient")
    post(client, "/auth/send-otp", email=account.email, purpose="login")
    answer = verify(client, last_code(db, account.email), "login", account.email, remember=True)
    assert answer.json()["me"]["id"] == account.id
    assert "max-age=2592000" in answer.headers["set-cookie"].lower()


def test_reset_password_flow(client, login, db, make_account, at):
    account = make_account("patient")
    signed_in = login(account)
    post(client, "/auth/send-otp", email=account.email, purpose="reset")
    answer = verify(client, last_code(db, account.email), "reset", account.email)
    token = answer.json()["reset_token"]
    assert answer.json()["me"] is None and token
    assert "set-cookie" not in answer.headers

    def reset(value, password="matkhaumoi1"):
        return post(client, "/auth/reset-password", reset_token=value, new_password=password)

    other = make_account("patient")
    forged = token.replace(account.id, other.id)
    for bad in ("abc", "a.b.c", token[:-1] + ("0" if token[-1] != "0" else "1"), forged, "a.1.é"):
        assert reset(bad).json()["code"] == "RESET_TOKEN_INVALID"
    at(10.1)
    assert reset(token).json()["code"] == "RESET_TOKEN_INVALID"
    at(9.9)
    assert reset(token).status_code == 204
    assert reset(token, "lanhai1234").json()["code"] == "RESET_TOKEN_INVALID"
    assert signed_in.get("/api/v1/patients").json()["code"] == "SESSION_EXPIRED"
    fresh = post(client, "/auth/login", email=account.email, password="matkhaumoi1", remember=False)
    assert fresh.status_code == 200


def test_otp_is_stored_hashed_and_marked_secret(client, db):
    post(client, "/auth/register", **SIGN_UP)
    code = last_code(db, EMAIL)
    assert code not in db.scalar(select(Otp)).code_hash
    assert mails(db, EMAIL)[0].is_secret


def test_change_password_keeps_only_this_session(login, client, make_account):
    account = make_account("patient")
    here, elsewhere = login(account), login(account)

    def change(current, new="matkhaumoi1"):
        return post(here, "/me/change-password", current_password=current, new_password=new)

    assert change("saimatkhau1").json()["code"] == "INVALID_CREDENTIALS"
    assert "new_password" in change(TEST_PASSWORD, "ngan1").json()["details"]["fields"]
    assert change(TEST_PASSWORD).status_code == 204
    assert here.get("/api/v1/me").json()["me"]["id"] == account.id
    assert elsewhere.get("/api/v1/me").json()["me"] is None


def test_simultaneous_requests(new_client, db):
    """Gửi mã cùng lúc chỉ ra một thư; dùng một mã cùng lúc chỉ một nơi đăng nhập được."""
    clients = [new_client() for _ in range(8)]
    with ThreadPoolExecutor(8) as pool:
        sent = list(pool.map(lambda one: post(one, "/auth/register", **SIGN_UP), clients))
        assert sorted(answer.status_code for answer in sent) == [202] + [429] * 7
        assert len(mails(db, EMAIL)) == 1
        code = last_code(db, EMAIL)
        proof = next(
            one.cookies["antam_signup"] for one in clients if "antam_signup" in one.cookies
        )
        for one in clients:
            one.cookies.set("antam_signup", proof)
        used = list(pool.map(lambda one: verify(one, code), clients))
    assert sorted(answer.status_code for answer in used) == [200] + [400] * 7


def test_stranger_cannot_plant_a_password(new_client, db, at):
    """Chủ email nhập mã mới nhất cũng không mở nhầm tài khoản mang mật khẩu người lạ."""
    owner, stranger = new_client(), new_client()
    post(owner, "/auth/register", **SIGN_UP)
    at(1.1)
    planted = SIGN_UP | {"password": "nguoila123"}
    assert post(stranger, "/auth/register", **planted).status_code == 202
    answer = verify(owner, last_code(db, EMAIL))
    assert (answer.status_code, answer.json()["code"]) == (400, "OTP_EXPIRED")
    at(2.2)
    assert post(owner, "/auth/register", **SIGN_UP).status_code == 202
    assert verify(owner, last_code(db, EMAIL)).status_code == 200
    login = {"email": EMAIL, "remember": False}
    assert post(stranger, "/auth/login", password="nguoila123", **login).status_code != 200
    assert post(owner, "/auth/login", password=SIGN_UP["password"], **login).status_code == 200


@pytest.mark.parametrize("role", ["patient", "receptionist", "doctor", "admin"])
def test_patients_and_staff_have_separate_doors(client, new_client, make_account, role):
    account = make_account(role)
    body = {"email": account.email, "password": TEST_PASSWORD}
    doors = {"/auth/login": body | {"remember": True}, "/auth/staff/login": body}
    right = "/auth/login" if role == "patient" else "/auth/staff/login"
    for path, fields in doors.items():
        browser = new_client()
        answer = post(browser, path, **fields)
        if path == right:
            assert answer.json()["me"]["role"] == role
        else:
            # Giống hệt câu trả lời khi sai mật khẩu, không lộ đây là tài khoản loại nào.
            wrong_password = post(client, path, **fields | {"password": "saimatkhau1"})
            assert (answer.status_code, answer.json()) == (401, wrong_password.json())
            assert browser.get("/api/v1/me").json()["me"] is None


def test_staff_door_shares_the_attempt_limit(client, make_account, rate_limit_on):
    email = make_account("admin").email
    for turn in range(5):
        path = "/auth/login" if turn % 2 else "/auth/staff/login"
        extra = {"remember": False} if turn % 2 else {}
        assert post(client, path, email=email, password="saimatkhau1", **extra).status_code == 401
    answer = post(client, "/auth/staff/login", email=email, password=TEST_PASSWORD)
    assert answer.json()["code"] == "RATE_LIMITED"
