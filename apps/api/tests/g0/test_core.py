"""Phiên, CSRF, lỗi, đồng hồ, cài đặt, giới hạn tần suất và các hàm chữ."""

import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.core import audit, clock, heartbeat, rate_limit, security, settings_store
from app.core import text as text_utils
from app.core.config import Settings
from app.core.db import SessionLocal
from app.core.errors import CATALOG, AppError, ErrorCode
from app.core.masking import mask_bhyt, mask_phone
from app.core.security import Actor
from app.models import AuditLog, AuthSession
from app.schemas.account import PatientUpdate, RegisterIn, UpdateMeIn
from app.schemas.admin import SettingsUpdate
from app.schemas.booking import HoldIn

SEVEN_FORTY = datetime(2026, 12, 23, 0, 40, tzinfo=UTC)  # 07:40 giờ Việt Nam


def test_health(client):
    silent = client.get("/api/v1/health")
    assert silent.status_code == 200
    assert silent.json() | {"server_now": ""} == {
        "status": "degraded", "db": True, "worker": False, "server_now": "",
    }  # fmt: skip
    assert silent.json()["server_now"].endswith("+07:00")
    heartbeat.beat()
    body = client.get("/api/v1/health").json()
    assert (body["status"], body["worker"]) == ("ok", True)


def test_health_notices_a_stopped_worker(client, set_clock, monkeypatch):
    set_clock(SEVEN_FORTY)
    heartbeat.beat()
    with SessionLocal() as db:
        assert abs(clock.now(db) - SEVEN_FORTY) < timedelta(seconds=5), "nhịp làm hỏng đồng hồ demo"
    later = clock.real_now() + timedelta(seconds=61)
    monkeypatch.setattr(clock, "real_now", lambda: later)
    assert client.get("/api/v1/health").json()["worker"] is False


def test_health_when_the_database_is_down(client):
    """Kể cả khi trình duyệt có cookie phiên: đọc phiên cũng cần CSDL."""
    from app.core.db import get_db
    from app.main import create_app

    broken = create_engine(
        "postgresql+psycopg://a:b@127.0.0.1:1/c", connect_args={"connect_timeout": 2}
    )
    app = create_app()
    app.dependency_overrides[get_db] = lambda: Session(broken)
    client = TestClient(app, cookies={security.SESSION_COOKIE: "x"})
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(security, "SessionLocal", sessionmaker(broken))
        answer = client.get("/api/v1/health")
    assert answer.status_code == 503
    body = answer.json()
    assert (body["status"], body["db"], body["worker"]) == ("degraded", False, False)


# --- CSRF --------------------------------------------------------------------


@pytest.mark.parametrize("origin", [None, "null", "http://evil.example", "http://localhost:3000"])
def test_wrong_origin_rejected(client, origin):
    client.headers.pop("Origin")
    headers = {"Origin": origin} if origin else {}
    response = client.post("/api/v1/auth/logout", headers=headers)
    assert (response.status_code, response.json()["code"]) == (403, "CSRF_FAILED")


def test_body_must_be_json(client):
    form = client.post("/api/v1/auth/login", data={"email": "a@b.vn"})
    plain = client.post(
        "/api/v1/auth/login", content='{"a": 1}', headers={"Content-Type": "text/plain"}
    )
    assert form.json()["code"] == plain.json()["code"] == "CSRF_FAILED"


def test_no_body_with_right_origin_passes(client):
    assert client.post("/api/v1/auth/logout").status_code == 204


# --- Lỗi ---------------------------------------------------------------------


def test_validation_error_shape(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "A",
            "email": "sai",
            "phone": "123",
            "password": "chicochu",
            "consent": False,
            "health_consent": False,
        },
    )
    body = response.json()
    assert response.status_code == 400 and body["code"] == "VALIDATION_ERROR"
    assert body["details"]["fields"] == {
        "full_name": "Tối thiểu 2 ký tự",
        "email": "Không đúng định dạng",
        "phone": "Số điện thoại phải có 10 chữ số, bắt đầu bằng 0",
        "password": "Mật khẩu cần có cả chữ và số",
        "consent": "Giá trị không nằm trong danh sách cho phép",
        "health_consent": "Giá trị không nằm trong danh sách cho phép",
    }


def test_broken_json_and_huge_body(client):
    headers = {"Content-Type": "application/json"}
    broken = client.post("/api/v1/auth/login", content="{", headers=headers)
    assert (broken.status_code, broken.json()["code"]) == (400, "VALIDATION_ERROR")
    huge = client.post("/api/v1/auth/login", content='"' + "a" * 1_100_000 + '"', headers=headers)
    assert (huge.status_code, huge.json()["code"]) == (400, "VALIDATION_ERROR")


@pytest.mark.parametrize("path", ["/api/v1/khong-co", "/api/v1/doctors/a/b/c"])
def test_unknown_path(client, path):
    response = client.get(path)
    assert (response.status_code, response.json()["code"]) == (404, "NOT_FOUND")


def test_nul_character_is_a_client_error(client):
    for response in (
        client.get("/api/v1/doctors?q=%00"),
        client.get("/api/v1/doctors/a%00b"),
        client.post("/api/v1/auth/login", json={"email": "a\x00", "password": "x"}),
    ):
        assert (response.status_code, response.json()["code"]) == (400, "VALIDATION_ERROR")


def test_unexpected_error_hides_detail(new_client):
    from app.main import create_app

    app = create_app()

    @app.get("/boom")
    def boom():
        raise RuntimeError("chi tiết nội bộ")

    response = new_client(app).get("/boom")
    assert response.status_code == 500
    assert response.json() == {
        "code": "INTERNAL",
        "message": CATALOG[ErrorCode.INTERNAL][1],
        "details": {},
    }


def test_every_code_has_status_and_message():
    assert set(CATALOG) == set(ErrorCode)


def test_error_details_use_vietnam_time():
    error = AppError("ACCOUNT_LOCKED", details={"locked_until": SEVEN_FORTY})
    assert error.body()["details"] == {"locked_until": "2026-12-23T07:40:00+07:00"}


# --- Phiên -------------------------------------------------------------------


def test_session_cookie_flags(client):
    from fastapi import Response

    response = Response()
    security.set_session_cookie(response, "token", remember=True)
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie
    assert f"max-age={30 * 24 * 3600}" in cookie and "secure" not in cookie


def test_token_is_stored_hashed(db, make_account):
    token = security.create_session(db, make_account())
    db.commit()
    assert db.scalar(select(AuthSession.token_hash)) == security.hash_token(token) != token


@pytest.mark.parametrize(
    ("role", "remember", "hours"),
    [("patient", False, 12), ("patient", True, 720), ("doctor", True, 8), ("admin", False, 8)],
)
def test_session_lifetime(db, make_account, role, remember, hours):
    security.create_session(db, make_account(role), remember=remember)
    session = db.scalar(select(AuthSession))
    assert session.expires_at - session.created_at == timedelta(hours=hours)
    assert session.remember is (remember and role == "patient")


def age_session(db, **changes):
    db.execute(update(AuthSession).values(**changes))
    db.commit()


def test_expired_session_reported(db, login):
    client = login("patient")
    age_session(db, expires_at=clock.real_now() - timedelta(seconds=1))
    assert client.get("/api/v1/patients").json()["code"] == "SESSION_EXPIRED"


def test_staff_idle_timeout_does_not_apply_to_patients(db, login):
    staff, patient = login("receptionist"), login("patient")
    age_session(db, last_seen_at=clock.real_now() - timedelta(minutes=31))
    assert staff.get("/api/v1/staff/queue").json()["code"] == "SESSION_EXPIRED"
    assert patient.get("/api/v1/patients").status_code != 401


def test_activity_extends_staff_session(db, login):
    staff = login("receptionist")
    age_session(db, last_seen_at=clock.real_now() - timedelta(minutes=29))
    staff.get("/api/v1/staff/queue")
    last_seen = db.scalar(select(AuthSession.last_seen_at))
    assert clock.real_now() - last_seen < timedelta(minutes=1)


@pytest.mark.parametrize("path", ["/staff/queue", "/me"])
def test_background_requests_do_not_keep_a_staff_session(login, monkeypatch, path):
    """Màn hình quầy tự làm mới mỗi 15 giây; không có ai ở đó thì phiên vẫn phải hết."""
    staff = login("receptionist")
    start = clock.real_now()

    def ask(minute, idle):
        moment = start + timedelta(minutes=minute)
        monkeypatch.setattr(clock, "real_now", lambda: moment)
        headers = {"X-User-Idle": "1"} if idle else {}
        return staff.get(f"/api/v1{path}", headers=headers)

    def signed_in(answer):
        return answer.status_code == 200 and answer.json().get("me", True) is not None

    assert signed_in(ask(10, idle=False))
    for minute in range(11, 40):
        assert signed_in(ask(minute, idle=True)), minute
    assert not signed_in(ask(40, idle=True))


def test_disabled_account_loses_access(db, login):
    client = login("patient")
    client.account.status = "disabled"
    db.commit()
    assert client.get("/api/v1/patients").json()["code"] == "SESSION_EXPIRED"


def test_revoke_other_sessions(db, make_account):
    account = make_account()
    keep, drop = security.create_session(db, account), security.create_session(db, account)
    security.revoke_sessions(db, account.id, keep_hash=security.hash_token(keep))
    db.commit()
    assert security.resolve_session(keep).id == account.id
    assert security.resolve_session(drop) is None


def test_password_and_signature():
    password_hash = security.hash_password("matkhau123")
    assert password_hash.startswith("$argon2id$")
    assert security.verify_password(password_hash, "matkhau123")
    assert not security.verify_password(password_hash, "matkhau124")
    assert not security.verify_password(None, "matkhau123")
    signature = security.sign("otp", "a@b.vn", "123456")
    assert security.signature_matches(signature, "otp", "a@b.vn", "123456")
    # Ghép khác chỗ không được ra cùng chữ ký.
    assert signature != security.sign("otp", "a@b.vn1", "23456")


# --- Đồng hồ, cài đặt, giới hạn, audit ----------------------------------------


def test_clock_offset_and_freeze(db, set_clock, freeze_clock):
    set_clock(SEVEN_FORTY)
    assert abs(clock.now(db) - SEVEN_FORTY) < timedelta(seconds=5)
    assert clock.today(db).isoformat() == "2026-12-23"
    freeze_clock(SEVEN_FORTY)
    assert clock.now(db) == SEVEN_FORTY


def test_settings_defaults_and_override(db, make_account):
    assert settings_store.get(db, "booking.hold_minutes") == 10
    settings_store.set_value(db, "booking.hold_minutes", 5, make_account("admin").id)
    settings_store.set_value(db, "ai.allow_guest", False)
    db.commit()
    with SessionLocal() as other:
        assert settings_store.get(other, "booking.hold_minutes") == 5
        assert settings_store.get(other, "ai.allow_guest") is False
        booking = settings_store.get_group(other, "booking")
    assert (booking["hold_minutes"], booking["max_upcoming"], len(booking)) == (5, 3, 12)
    for key in ("booking.slot_minutes", "booking.khong_co"):
        with pytest.raises(KeyError):
            settings_store.set_value(db, key, 30)


def test_rate_limit_counts_even_when_caller_rolls_back(clean_db, rate_limit_on):
    for _ in range(3):
        rate_limit_hit()
    with pytest.raises(AppError) as error:
        rate_limit_hit()
    assert error.value.code == ErrorCode.RATE_LIMITED
    assert 1 <= error.value.details["retry_after"] <= 600
    with pytest.raises(AppError):
        rate_limit.check("test:a", 3, 600)
    rate_limit.check("test:b", 3, 600)


def rate_limit_hit():
    rate_limit.hit("test:a", 3, 600)


def test_audit_log(db, make_account):
    admin = make_account("admin")
    audit.log(db, Actor.of(admin), "view", "patient", "p-an")
    db.commit()
    row = db.scalar(select(AuditLog))
    assert (row.actor_id, row.actor_role, row.entity_id) == (admin.id, "admin", "p-an")


# --- Chữ và dữ liệu vào --------------------------------------------------------


def test_fold():
    assert text_utils.fold("  Đau   ĐẦU, Tim mạch ") == "dau dau, tim mach"
    # Cùng một chữ ở dạng dựng sẵn và tổ hợp phải ra như nhau.
    assert text_utils.fold("Nguye\u0302\u0303n") == text_utils.fold("Nguyễn") == "nguyen"


def test_masking():
    assert mask_phone("0912345678") == "09xx xxx 678"
    assert mask_bhyt("DN4010123456721") == "DN40xxxxxxxxx21"
    assert mask_phone(None) is None and mask_bhyt("") is None


def test_inputs_normalized():
    body = RegisterIn(
        full_name="  Nguyễn Văn An ",
        email="An.Nguyen@Example.com",
        phone="+84 912 345 678",
        password=" mat khau 1 ",
        consent=True,
        health_consent=True,
    )
    assert body.full_name == "Nguyễn Văn An"
    assert body.email == "an.nguyen@example.com"
    assert body.phone == "0912345678"
    assert body.password == " mat khau 1 "


@pytest.mark.parametrize(
    "starts_at", ["2026-12-23T09:00:00", "2026-12-23", 1766455200, "9999-12-31T00:00:00Z"]
)
def test_bad_datetimes_rejected(starts_at):
    with pytest.raises(ValidationError):
        HoldIn(doctor_id="le-minh", starts_at=starts_at)


def test_patch_null_rules():
    assert PatientUpdate(phone=None).model_dump(exclude_unset=True) == {"phone": None}
    for build in (
        lambda: UpdateMeIn(full_name=None),
        lambda: SettingsUpdate.model_validate({"booking": {"hold_minutes": None}}),
        lambda: SettingsUpdate.model_validate({"booking": {"slot_minutes": 20}}),
        lambda: SettingsUpdate.model_validate({"ai": {"has_api_key": True}}),
    ):
        with pytest.raises(ValidationError):
            build()


def test_production_refuses_placeholder_secrets():
    values = {"app_env": "production", "_env_file": None}
    good = {
        "database_url": "postgresql+psycopg://a:b@c/d",
        "app_secret": "x" * 64,
        "cookie_secure": True,
        "rate_limit_enabled": True,
    }
    Settings(**values, **good)
    for bad in (
        {**good, "app_secret": "CHANGE_ME"},
        {**good, "app_secret": "ngan"},
        {**good, "database_url": "postgresql+psycopg://antam:CHANGE_ME@c/d"},
    ):
        with pytest.raises(ValidationError):
            Settings(**values, **bad)


def test_production_warns_when_mail_is_not_sent(clean_db, monkeypatch, caplog):
    from app.core.config import settings
    from app.main import create_app

    monkeypatch.setattr(settings, "app_env", "production")
    with TestClient(create_app()):
        assert "KHÔNG gửi email thật" in caplog.text
    caplog.clear()
    monkeypatch.setattr(settings, "mail_mode", "smtp")
    with TestClient(create_app()):
        assert "KHÔNG gửi" not in caplog.text


def test_log_lines_have_a_time():
    """Uvicorn thật: gắn handler riêng, không có giờ, trước khi nạp ứng dụng."""
    code = (
        "import logging, uvicorn; uvicorn.Config('app.main:app').load();"
        "logging.getLogger('uvicorn.error').info('mot'); logging.getLogger('antam').error('hai')"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    lines = [line for line in done.stderr.splitlines() if line.endswith(("mot", "hai"))]
    assert len(lines) == 2, done.stderr
    for line in lines:
        assert re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4} ", line), line


def test_production_refuses_demo_accounts(make_account):
    from app.main import reject_demo_accounts

    reject_demo_accounts()
    make_account(is_demo=True)
    with pytest.raises(RuntimeError):
        reject_demo_accounts()


def test_openapi_file_is_current():
    from app import openapi_export

    assert openapi_export.TARGET.read_text(encoding="utf-8") == openapi_export.render()
