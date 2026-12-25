"""Đăng nhập bằng Google theo OpenID Connect, luồng mã ủy quyền có PKCE (hợp đồng mục 5).

Trình duyệt chỉ cầm hai cookie ký HMAC: lượt đăng nhập đang dở và danh tính chờ đồng ý điều khoản.
"""

import base64
import hashlib
import json
import logging
import re
import secrets
from datetime import timedelta
from hmac import compare_digest
from typing import Any, NamedTuple
from urllib.parse import urlencode

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.errors import AppError, ErrorCode
from app.core.security import hash_password, sign, signature_matches
from app.enums import AccountStatus, Role
from app.models import Account
from app.schemas.account import GoogleCompleteIn
from app.services import auth

logger = logging.getLogger("antam")

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
ISSUERS = {"https://accounts.google.com", "accounts.google.com"}
CALLBACK_PATH = "/api/v1/auth/google/callback"
TIMEOUT_SECONDS = 8
CLOCK_SKEW = 300

FLOW_TTL = timedelta(minutes=10)
SIGNUP_TTL = timedelta(minutes=15)

# Đường dẫn trong trang: không ra máy chủ khác, không có ký tự điều khiển.
SAFE_NEXT = re.compile(r"/(?![/\\]|api/)[^\x00-\x20\\]{0,500}")


class GoogleRefused(Exception):
    """Không đăng nhập được; `reason` là giá trị `?google=` trang đăng nhập dùng để chọn câu báo."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class Identity(NamedTuple):
    sub: str
    email: str
    full_name: str


def enabled() -> bool:
    return bool(settings.google_client_id and settings.google_client_secret.get_secret_value())


def safe_next(value: str | None) -> str | None:
    return value if value and SAFE_NEXT.fullmatch(value) else None


# --- Cookie ký ---------------------------------------------------------------


def _seal(kind: str, data: dict[str, Any], ttl: timedelta) -> str:
    expires = int((clock.real_now() + ttl).timestamp())
    body = base64.urlsafe_b64encode(
        json.dumps(data | {"exp": expires}, ensure_ascii=False).encode()
    ).decode()
    return f"{body}.{sign(kind, body)}"


def _unseal(kind: str, value: str | None) -> dict[str, Any] | None:
    body, _, signature = (value or "").partition(".")
    if not signature.isascii() or not signature_matches(signature, kind, body):
        return None
    data = json.loads(base64.urlsafe_b64decode(body))
    return data if clock.real_now().timestamp() < data["exp"] else None


# --- Sang Google và trở về ----------------------------------------------------


def _redirect_uri() -> str:
    return settings.web_origin + CALLBACK_PATH


def begin(next_path: str | None) -> tuple[str, str]:
    """Trả (địa chỉ Google, cookie của lượt đăng nhập này)."""
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
    query = {
        "client_id": settings.google_client_id,
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge.decode().rstrip("="),
        "code_challenge_method": "S256",
        # Máy dùng chung: luôn cho chọn tài khoản thay vì vào thẳng tài khoản Google đang mở.
        "prompt": "select_account",
    }
    flow = {"state": state, "nonce": nonce, "verifier": verifier, "next": safe_next(next_path)}
    return f"{AUTHORIZE_URL}?{urlencode(query)}", _seal("google_flow", flow, FLOW_TTL)


def next_of(cookie: str | None) -> str | None:
    flow = _unseal("google_flow", cookie)
    return flow["next"] if flow else None


def identify(
    cookie: str | None, state: str | None, code: str | None, error: str | None
) -> Identity:
    """Kiểm lượt đăng nhập rồi đổi mã lấy danh tính. Gọi mạng, không giữ kết nối CSDL ở đây."""
    flow = _unseal("google_flow", cookie)
    if not flow or not compare_digest(flow["state"].encode(), (state or "").encode()):
        raise GoogleRefused("het-han")
    if error:
        raise GoogleRefused("da-huy" if error == "access_denied" else "loi")
    if not code:
        raise GoogleRefused("loi")
    return _read_identity(_exchange(code, flow["verifier"]), flow["nonce"])


def _exchange(code: str, verifier: str) -> str:
    form = {
        "grant_type": "authorization_code",
        "code": code,
        "code_verifier": verifier,
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret.get_secret_value(),
        "redirect_uri": _redirect_uri(),
    }
    try:
        response = httpx.post(TOKEN_URL, data=form, timeout=TIMEOUT_SECONDS)
        body = response.json()
        token = body.get("id_token")
    except (httpx.HTTPError, ValueError, AttributeError) as error:
        logger.warning("Không gọi được Google: %s", type(error).__name__)
        raise GoogleRefused("loi") from None
    if response.status_code != 200 or not isinstance(token, str):
        # Mã lỗi ngắn của OAuth như invalid_client: đủ để biết cấu hình sai, không chứa bí mật.
        reason = re.sub(r"[^a-z_]", "", str(body.get("error", "")))[:40]
        logger.warning("Google từ chối đổi mã: HTTP %s %s", response.status_code, reason)
        raise GoogleRefused("loi")
    return token


def _read_identity(id_token: str, nonce: str) -> Identity:
    """Đọc ID token. Token đến thẳng từ Google qua TLS nên không cần kiểm chữ ký (OIDC 3.1.3.7)."""
    try:
        payload = id_token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        valid = (
            claims["iss"] in ISSUERS
            and claims["aud"] == settings.google_client_id
            and claims["exp"] + CLOCK_SKEW > clock.real_now().timestamp()
            and compare_digest(str(claims["nonce"]).encode(), nonce.encode())
        )
        sub, email = str(claims["sub"]), str(claims.get("email", "")).lower()
    except (IndexError, KeyError, TypeError, ValueError):
        valid = False
    if not valid:
        logger.warning("ID token của Google không hợp lệ")
        raise GoogleRefused("loi")
    # Google chỉ làm chủ địa chỉ Gmail và tên miền Workspace. Với email khác, người từng giữ hộp thư
    # vẫn còn tài khoản Google mang địa chỉ đó, nên tin theo sẽ mở nhầm tài khoản của người khác.
    owned = email.endswith("@gmail.com") or bool(claims.get("hd"))
    if claims.get("email_verified") is not True or not owned:
        raise GoogleRefused("khong-ho-tro")
    return Identity(sub, email, str(claims.get("name") or "").strip()[:100])


# --- Tài khoản ----------------------------------------------------------------


def _lock_email(db: Session, email: str) -> None:
    """Chung khóa với đăng ký bằng email, để hai đường không cùng tạo một tài khoản."""
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"otp:{email}", 0))))


def find_account(db: Session, identity: Identity) -> Account | None:
    """Tài khoản của danh tính này, gắn Google nếu email đã có. None: người mới, cần đồng ý."""
    _lock_email(db, identity.email)
    account = db.scalar(
        select(Account).where(Account.google_sub == identity.sub).with_for_update()
    ) or db.scalar(select(Account).where(Account.email == identity.email).with_for_update())
    if account is None or account.status == AccountStatus.pending:
        # Đang chờ xác thực thì có thể là người lạ đăng ký hộ, coi như chưa có.
        return None
    if (
        account.status != AccountStatus.active
        or account.role != Role.patient
        or account.google_sub not in (None, identity.sub)
    ):
        raise GoogleRefused("khong-dung-duoc")
    account.google_sub = identity.sub
    return account


def seal_signup(identity: Identity) -> str:
    return _seal("google_signup", identity._asdict(), SIGNUP_TTL)


def read_signup(cookie: str | None) -> Identity | None:
    data = _unseal("google_signup", cookie)
    return Identity(data["sub"], data["email"], data["full_name"]) if data else None


def complete(db: Session, cookie: str | None, body: GoogleCompleteIn) -> Account:
    """Tạo tài khoản sau khi người dùng đồng ý điều khoản. Bấm hai lần vẫn chỉ có một tài khoản."""
    identity = read_signup(cookie)
    if identity is None:
        raise AppError(ErrorCode.GOOGLE_EXPIRED)
    try:
        existing = find_account(db, identity)
    except GoogleRefused:
        raise AppError(ErrorCode.GOOGLE_EXPIRED) from None
    if existing:
        return existing
    account = auth.fill_patient_account(
        db,
        email=identity.email,
        full_name=body.full_name,
        phone=body.phone,
        # Không ai biết mật khẩu này; muốn có mật khẩu thì dùng "Quên mật khẩu".
        password_hash=hash_password(secrets.token_urlsafe(32)),
    )
    account.google_sub = identity.sub
    account.status = AccountStatus.active
    account.email_verified_at = clock.real_now()
    db.flush()
    return account
