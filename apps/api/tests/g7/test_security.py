"""Bảo mật: dữ liệu lạ, dò tài khoản, dồn dập, tiêm mã, log, header, chế độ production."""

import json
import logging
import statistics
import time
from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import Settings, settings
from app.core.security import hash_token
from app.main import create_app
from app.models import Account, Appointment, AuthSession, Otp, Outbox, RateLimit
from tests.contract import api_routes
from tests.g2.helpers import NOW, at, book

XSS = "<img src=x onerror=alert(1)>"
SQLI = ["' OR '1'='1", "'; DROP TABLE accounts;--", "%", "_", "\\", "%' ESCAPE ''--"]


# --- Dữ liệu lạ không được thành lỗi 500 --------------------------------------


def _schema(spec, node):
    while "$ref" in node:
        node = spec["components"]["schemas"][node["$ref"].rsplit("/", 1)[1]]
    return node


def _sample(spec, node):
    """Một giá trị hợp lệ về kiểu theo lược đồ OpenAPI."""
    node = _schema(spec, node)
    if "const" in node:
        return node["const"]
    if "enum" in node:
        return node["enum"][0]
    for key in ("anyOf", "oneOf"):
        if key in node:
            return _sample(spec, node[key][0])
    kind = node.get("type")
    if kind == "object":
        return {name: _sample(spec, item) for name, item in node.get("properties", {}).items()}
    if kind == "array":
        return [_sample(spec, node["items"])]
    if kind == "string":
        formats = {"email": "a@antam.example", "date": "2026-12-28"}
        formats["date-time"] = "2026-12-28T09:00:00+07:00"
        return formats.get(node.get("format"), "matkhau123")
    return {"integer": 1, "number": 1, "boolean": True}.get(kind)


HOSTILE = [
    "\ud800",
    "a\x00b",
    "x" * 5000,
    "'; DROP TABLE accounts;--",
    "9999-12-31",
    "0001-01-01",
    "9999-12-31T23:59:59-14:00",
    "0001-01-01T00:00:00+14:00",
    10**30,
    -1,
    1e308,
    None,
    [],
    {},
    ["\ud800"],
    [{"a": "\x00"}],
    True,
]


def test_hostile_values_never_crash(login, new_client, make_doctor, db):
    """Thay từng trường của từng thân yêu cầu, từng tham số URL bằng giá trị xấu."""
    app = create_app("dev")
    make_doctor()
    spec = app.openapi()
    clients = {
        role: login(role, app=app) for role in ("patient", "receptionist", "doctor", "admin")
    }
    crashed, sent = [], 0

    def send(client, method, path, **kwargs):
        nonlocal sent
        sent += 1
        response = client.request(method, path, **kwargs)
        if response.status_code >= 500:
            crashed.append((method, path, str(kwargs)[:150]))

    for method, path, _ in api_routes(app):
        operation = spec["paths"][path][method.lower()]
        content = operation.get("requestBody", {}).get("content", {}).get("application/json")
        for role, client in clients.items():
            if role != "patient" and not any(
                part in path for part in ("/staff", "/admin", "/me", "/triage")
            ):
                continue
            url = path.replace("{date}", "2026-12-28")
            url = url.replace("{guide_id}", "bhyt-2025").replace("{doctor_id}", "le-minh")
            url = "/".join("khong-co" if part.startswith("{") else part for part in url.split("/"))
            if content:
                base = _sample(spec, content["schema"])
                for name in base:
                    for value in HOSTILE:
                        body = json.dumps(base | {name: value})
                        send(
                            client,
                            method,
                            url,
                            content=body,
                            headers={"Content-Type": "application/json"},
                        )
                        if isinstance(base[name], dict):
                            for inner in base[name]:
                                nested = base | {name: base[name] | {inner: value}}
                                send(
                                    client,
                                    method,
                                    url,
                                    content=json.dumps(nested),
                                    headers={"Content-Type": "application/json"},
                                )
            for parameter in operation.get("parameters", []):
                if parameter["in"] == "query":
                    for value in ("%ED%A0%80", "%FF", "%00", "9" * 30, "9999-12-31", "1900-01-01"):
                        send(client, method, f"{url}?{parameter['name']}={value}")
            if "{" in path:
                for value in ("%ED%A0%80", "%FF", "%2500", "x" * 3000, "%27%3B--", "2100-12-31"):
                    head, _, tail = path.partition("{")
                    rest = tail.partition("}")[2]
                    rest = "/".join("x" if p.startswith("{") else p for p in rest.split("/"))
                    body = _sample(spec, content["schema"]) if content else None
                    send(client, method, f"{head}{value}{rest}", json=body)
    assert sent > 2000
    assert crashed == []


def test_sql_metacharacters_are_plain_text(login, make_patient, make_doctor, db):
    patient, desk = login("patient"), login("receptionist")
    make_patient(patient.account)
    make_doctor()
    for value in SQLI:
        for path, key in (
            ("/doctors", "items"),
            ("/departments", "items"),
            ("/services", "groups"),
        ):
            response = desk.get(f"/api/v1{path}", params={"q": value})
            assert (response.status_code, response.json()[key]) == (200, []), (path, value)
        for path in ("/staff/patients/search", "/staff/appointments/search"):
            response = desk.post(f"/api/v1{path}", json={"q": value})
            assert (response.status_code, response.json()["items"]) == (200, []), (path, value)
    assert db.query(Account).count() == 2


# --- Kịch bản lưu trữ ---------------------------------------------------------


def test_stored_markup_is_escaped_in_mail_and_served_as_json(
    login, make_patient, make_doctor, freeze_clock, client, db
):
    freeze_clock(NOW)
    an = login("patient")
    an.patch("/api/v1/me", json={"full_name": XSS})
    doctor, patient = make_doctor(), make_patient(an.account, full_name=XSS)
    item = book(db, patient, doctor, at("14:00", 1), reason=XSS)
    path = f"/api/v1/appointments/{item.code}"
    cancelled = an.post(f"{path}/cancel", json={"reason": XSS})
    assert cancelled.status_code == 200
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": XSS,
            "email": an.account.email,
            "phone": "0912345678",
            "password": "matkhau123",
            "consent": True,
            "health_consent": True,
        },
    )
    letters = db.query(Outbox).all()
    assert {letter.kind for letter in letters} == {"booking_cancelled", "account_exists"}
    for letter in letters:
        assert "<img" not in letter.html and "&lt;img" in letter.html
        # Lý do khám và lý do hủy là dữ liệu sức khỏe, không gửi qua email.
        assert "\n" not in letter.subject
    for response in (cancelled, an.get(path)):
        assert response.headers["content-type"] == "application/json"
        assert response.headers["x-content-type-options"] == "nosniff"


# --- Header -------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/me", "/patients", "/me/export", "/khong-co", "/doctors"])
def test_responses_are_not_cached_or_sniffed(login, path):
    headers = login("patient").get(f"/api/v1{path}").headers
    assert headers["cache-control"] == "no-store"
    assert headers["x-content-type-options"] == "nosniff"


def test_rejections_carry_the_same_headers(client):
    response = client.post("/api/v1/auth/logout", headers={"Origin": "https://evil.example"})
    assert response.json()["code"] == "CSRF_FAILED"
    assert response.headers["x-content-type-options"] == "nosniff"


# --- CSRF ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("headers", "content"),
    [
        ({"Origin": "null"}, b"{}"),
        ({"Origin": "http://localhost:3100.evil.example"}, b"{}"),
        ({"Origin": "https://localhost:3100"}, b"{}"),
        ({"Origin": "", "Referer": "http://localhost:3100/"}, b"{}"),
        ({"Content-Type": "text/plain"}, b"{}"),
        ({"Content-Type": "application/x-www-form-urlencoded"}, b"a=1"),
        ({"Content-Type": "multipart/form-data; boundary=application/json"}, b"--"),
        ({"Content-Type": ""}, b"{}"),
    ],
)
def test_forged_requests_rejected_on_every_write(login, headers, content):
    app = create_app("dev")
    clients = [login(role, app=app) for role in ("patient", "admin")]
    writes = [(m, p) for m, p, _ in api_routes(app) if m != "GET"]
    assert len(writes) > 40
    for method, path in writes:
        for client in clients:
            merged = {"Content-Type": "application/json"} | headers
            response = client.request(method, path, content=content, headers=merged)
            assert response.json()["code"] == "CSRF_FAILED", (method, path)


# --- Dò tài khoản, dồn dập ----------------------------------------------------


def _median_ms(action, rounds=15):
    samples = []
    for index in range(rounds):
        started = time.perf_counter()
        action(index)
        samples.append((time.perf_counter() - started) * 1000)
    return statistics.median(samples)


def test_login_time_does_not_reveal_accounts(client, make_account):
    known = make_account().email

    def attempt(email):
        body = {"email": email, "password": "saimatkhau1", "remember": False}
        assert client.post("/api/v1/auth/login", json=body).status_code == 401

    attempt(known)
    real, unknown = (
        _median_ms(lambda _: attempt(known)),
        _median_ms(lambda _: attempt("la@b.example")),
    )
    assert 0.5 < real / unknown < 2, (real, unknown)


def test_otp_does_the_same_work_for_unknown_emails(client, make_account, db):
    """Đo giờ dễ nhiễu nên đếm câu lệnh SQL: hai bên phải như nhau."""
    from sqlalchemy import event

    from app.core.db import engine

    known, counts = make_account().email, []

    def count(*_):
        counts[-1] += 1

    event.listen(engine, "before_cursor_execute", count)
    try:
        for email in (known, "la@antam.example"):
            counts.append(0)
            body = {"email": email, "purpose": "login"}
            assert client.post("/api/v1/auth/send-otp", json=body).status_code == 202
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert counts[0] == counts[1] > 5
    assert [letter.to_email for letter in db.query(Outbox)] == [known]


def test_storm_of_wrong_logins_does_not_exhaust_connections(fire, make_account, token, clean_db):
    """60 người cùng nhập sai mật khẩu; người khác vẫn dùng được hệ thống."""
    cookie = token(make_account())
    jobs = [
        (
            None,
            "POST",
            "/auth/login",
            {"email": f"a{n}@x.example", "password": "sai1", "remember": False},
        )
        for n in range(60)
    ]
    started = time.perf_counter()
    *storm, me = fire([*jobs, (cookie, "GET", "/me")])
    elapsed = time.perf_counter() - started
    assert {item.status_code for item in storm} == {401}
    assert me.status_code == 200
    assert elapsed < 20


def test_storm_of_otp_requests_does_not_exhaust_connections(fire, clean_db):
    jobs = [
        (None, "POST", "/auth/send-otp", {"email": f"a{n}@x.example", "purpose": "login"})
        for n in range(60)
    ]
    started = time.perf_counter()
    assert {item.status_code for item in fire(jobs)} == {202}
    assert time.perf_counter() - started < 20


@pytest.mark.parametrize("path", ["/doctors", "/doctors/le-minh/slots", "/me", "/appointments"])
def test_hundred_reads_at_once(fire, make_account, make_doctor, token, path):
    make_doctor()
    cookie = token(make_account())
    started = time.perf_counter()
    assert {item.status_code for item in fire([(cookie, "GET", path)] * 100)} == {200}
    assert time.perf_counter() - started < 20


def test_every_route_releases_its_connection():
    from app.core.db import DbRoute

    app = create_app("dev")
    routes = [route for _, _, route in api_routes(app)]
    assert [r.path for r in routes if not isinstance(r.original_route, DbRoute)] == []


def test_parallel_guesses_cannot_pass_the_login_limit(fire, make_account, db):
    """Gửi 40 lần đoán cùng lúc: không quá 5 lần được đem so mật khẩu."""
    email = make_account().email
    body = {"email": email, "password": "saimatkhau1", "remember": False}
    responses = fire([(None, "POST", "/auth/login", body)] * 40)
    counts = [item.status_code for item in responses]
    assert (counts.count(401), counts.count(429)) == (5, 35)


def test_right_passwords_do_not_use_up_the_limit(fire, make_account):
    body = {"email": make_account().email, "password": "matkhau123", "remember": False}
    for _ in range(8):
        assert fire([(None, "POST", "/auth/login", body)])[0].status_code == 200


def test_parallel_otp_guesses_stop_at_five(fire, db, make_account):
    email = make_account().email
    assert fire([(None, "POST", "/auth/send-otp", {"email": email, "purpose": "login"})])
    body = {"email": email, "purpose": "login", "code": "000000"}
    responses = fire([(None, "POST", "/auth/verify-otp", body)] * 30)
    codes = [item.json()["code"] for item in responses]
    assert codes.count("OTP_INVALID") == 4 and codes.count("OTP_LOCKED") == 26
    assert db.query(Otp).one().attempts == 5


def test_worker_drops_stale_codes_and_counters(db, make_account, token):
    from app import worker

    now = datetime.now(UTC)
    fresh = token(make_account())
    old = now - timedelta(days=2)
    account_id = db.query(Account).one().id
    db.add(
        AuthSession(
            token_hash="cu",
            account_id=account_id,
            remember=False,
            created_at=old,
            last_seen_at=old,
            expires_at=old,
        )
    )
    for moment in (old, now):
        key = str(moment)
        db.add(RateLimit(key=key, window_start=moment, count=1))
        db.add(Otp(email=key, purpose="login", code_hash="x", expires_at=moment, created_at=moment))
    db.commit()
    assert worker.purge_expired_access() == 3
    assert (db.query(RateLimit).one().key, db.query(Otp).one().email) == (str(now), str(now))
    assert db.query(AuthSession).one().token_hash == hash_token(fresh)


# --- Log ----------------------------------------------------------------------


def test_log_has_no_personal_data_when_a_write_fails(login, make_patient, make_doctor, db, caplog):
    """PostgreSQL và Pydantic đều chép cả dòng dữ liệu vào câu báo lỗi."""
    from app.core.db import Db
    from app.core.permissions import PatientActor
    from app.schemas.common import ReviewOut

    # Ghép lúc chạy: vết lỗi có in dòng mã nguồn.
    secret = "-".join(("BÍ", "MẬT"))
    app = create_app("test")
    an = login("patient", app=app)
    item = book(db, make_patient(an.account), make_doctor(), at("14:00", 1), reason=secret)

    @app.get("/loi-csdl")
    def database_error(actor: PatientActor, db: Db):
        row = db.get_one(Appointment, item.id)
        row.fee = -1
        db.commit()

    @app.get("/loi-kieu")
    def model_error(actor: PatientActor):
        ReviewOut.model_validate({"id": secret, "comment": secret})

    with caplog.at_level(logging.DEBUG):
        for path in ("/loi-csdl", "/loi-kieu"):
            assert an.get(path).status_code == 500
    assert secret not in caplog.text
    # Vẫn phải tìm được chỗ hỏng.
    assert "CheckViolation" in caplog.text and "ValidationError" in caplog.text
    assert "database_error" in caplog.text and "model_error" in caplog.text


# --- Production ---------------------------------------------------------------


def test_production_hides_docs_and_dev_tools(new_client):
    client = new_client(create_app("production"))
    for path in ("/docs", "/openapi.json", "/redoc", "/dev/mailbox", "/dev/clock"):
        assert client.get(f"/api/v1{path}").status_code == 404, path
    for path in ("/docs", "/openapi.json", "/redoc"):
        assert client.get(path).status_code == 404, path


@pytest.mark.parametrize(
    "weak", [{"cookie_secure": False}, {"rate_limit_enabled": False}, {"app_env": "prod"}]
)
def test_production_refuses_weak_settings(weak):
    values = {
        "app_env": "production",
        "database_url": settings.database_url,
        "app_secret": "x" * 40,
        "cookie_secure": True,
        "_env_file": None,
    }
    assert Settings(**values | {"rate_limit_enabled": True}).app_env == "production"
    with pytest.raises(ValueError):
        Settings(**values | {"rate_limit_enabled": True} | weak)
