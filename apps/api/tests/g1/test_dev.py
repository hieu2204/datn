from datetime import timedelta

from app.core.config import settings
from app.main import create_app
from tests.contract import api_routes
from tests.g1.helpers import last_code, vn

SIGN_UP = {
    "full_name": "Người Mới",
    "email": "moi@antam.example",
    "phone": "0912345678",
    "password": "matkhau123",
    "consent": True,
    "health_consent": True,
}


def test_dev_routes_only_exist_in_dev(client):
    for app_env in ("test", "production"):
        paths = {path for _, path, _ in api_routes(create_app(app_env))}
        assert paths and not any("/dev/" in path for path in paths)
    for path in ("mailbox", "mailbox/x", "clock"):
        assert client.get(f"/api/v1/dev/{path}").status_code == 404


def test_mailbox(dev_client, db):
    dev_client.post("/api/v1/auth/register", json=SIGN_UP)
    page = dev_client.get("/api/v1/dev/mailbox", params={"email": "MOI@antam.example"}).json()
    assert page["total"] == 1
    letter = dev_client.get(f"/api/v1/dev/mailbox/{page['items'][0]['id']}").json()
    assert last_code(db, SIGN_UP["email"]) in letter["text"]
    assert dev_client.get("/api/v1/dev/mailbox", params={"email": "la@a.vn"}).json()["total"] == 0
    assert dev_client.get("/api/v1/dev/mailbox/x").status_code == 404


def test_mailbox_closed_when_sending_real_mail(dev_client, monkeypatch):
    dev_client.post("/api/v1/auth/register", json=SIGN_UP)
    monkeypatch.setattr(settings, "mail_mode", "smtp")
    for path in ("mailbox", "mailbox/x"):
        assert dev_client.get(f"/api/v1/dev/{path}").status_code == 404


def test_clock(dev_client, set_clock):
    set_clock(vn("2030-01-01 07:40") + timedelta(seconds=30))
    body = dev_client.get("/api/v1/dev/clock").json()
    assert body["now"].startswith("2030-01-01T07:40")
    assert body["offset_seconds"] > 0 and body["real_now"] < body["now"]
