"""Mật khẩu, mã băm, phiên đăng nhập và cookie (hợp đồng mục 5)."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Request, Response
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.db import SessionLocal
from app.enums import AccountStatus, Role
from app.models import Account, AuthSession

SESSION_COOKIE = "antam_session"
GUEST_COOKIE = "antam_guest"

PATIENT_TTL = timedelta(hours=12)
REMEMBER_TTL = timedelta(days=30)
STAFF_TTL = timedelta(hours=8)
STAFF_IDLE = timedelta(minutes=30)
GUEST_TTL = timedelta(days=30)
# Không ghi CSDL ở mọi yêu cầu; sai số nghỉ của nhân viên tối đa bằng khoảng này.
TOUCH_EVERY = timedelta(seconds=30)

# Argon2id theo mức OWASP 19 MiB: máy chủ ít RAM, mặc định 64 MiB dễ hết bộ nhớ khi nhiều người vào.
_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
_DUMMY_HASH = _hasher.hash(secrets.token_hex(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Không có tài khoản thì truyền None: vẫn băm để thời gian trả lời như nhau."""
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and bool(password_hash)
    except (VerificationError, InvalidHashError):
        return False


SIGNUP_COOKIE = "antam_signup"
GOOGLE_FLOW_COOKIE = "antam_google_flow"
GOOGLE_SIGNUP_COOKIE = "antam_google_signup"


def sign(*parts: str) -> str:
    """HMAC-SHA256 theo APP_SECRET, dùng cho mã OTP và token đặt lại mật khẩu."""
    message = "\x1f".join(parts).encode()
    return hmac.new(settings.app_secret.get_secret_value().encode(), message, "sha256").hexdigest()


def signature_matches(expected: str, *parts: str) -> bool:
    return hmac.compare_digest(expected, sign(*parts))


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Actor:
    """Người đang gọi, tách khỏi session CSDL. Khóa đặt lịch phải đọc lại từ accounts."""

    id: str
    email: str
    full_name: str
    role: Role
    doctor_id: str | None = None
    session_hash: str | None = None
    must_change_password: bool = False

    @classmethod
    def of(cls, account: Account, session_hash: str | None = None) -> "Actor":
        return cls(
            id=account.id,
            email=account.email,
            full_name=account.full_name,
            role=account.role,
            doctor_id=account.doctor_id,
            session_hash=session_hash,
            must_change_password=account.must_change_password,
        )


def create_session(db: Session, account: Account, *, remember: bool = False) -> str:
    """Tạo phiên mới, trả token để đặt cookie. Nhân viên bị bỏ qua `remember`."""
    now = clock.real_now()
    remember = remember and account.role == Role.patient
    ttl = REMEMBER_TTL if remember else PATIENT_TTL
    if account.role != Role.patient:
        ttl = STAFF_TTL
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            token_hash=hash_token(token),
            account_id=account.id,
            remember=remember,
            created_at=now,
            last_seen_at=now,
            expires_at=now + ttl,
        )
    )
    db.flush()
    return token


def resolve_session(token: str, *, touch: bool = True) -> Actor | None:
    """Đọc phiên bằng kết nối riêng để route còn tự mở `with db.begin():`.

    `touch=False`: yêu cầu do trang tự gửi khi không có ai thao tác, không gia hạn phiên.
    """
    now = clock.real_now()
    token_hash = hash_token(token)
    with SessionLocal.begin() as db:
        row = db.execute(
            select(AuthSession, Account)
            .join(Account, Account.id == AuthSession.account_id)
            .where(AuthSession.token_hash == token_hash)
        ).one_or_none()
        if row is None:
            return None
        session, account = row
        if not _is_alive(session, account, now):
            return None
        if touch and now - session.last_seen_at >= TOUCH_EVERY:
            db.execute(
                update(AuthSession)
                .where(AuthSession.token_hash == token_hash)
                .values(last_seen_at=now)
            )
        return Actor.of(account, token_hash)


def _is_alive(session: AuthSession, account: Account, now: datetime) -> bool:
    if account.status != AccountStatus.active or now >= session.expires_at:
        return False
    return account.role == Role.patient or now - session.last_seen_at < STAFF_IDLE


def revoke_session(db: Session, token: str) -> None:
    db.execute(delete(AuthSession).where(AuthSession.token_hash == hash_token(token)))


def revoke_sessions(db: Session, account_id: str, *, keep_hash: str | None = None) -> None:
    """Hủy mọi phiên của tài khoản, trừ phiên `keep_hash` (thường là actor.session_hash)."""
    statement = delete(AuthSession).where(AuthSession.account_id == account_id)
    if keep_hash:
        statement = statement.where(AuthSession.token_hash != keep_hash)
    db.execute(statement)


def _set_cookie(response: Response, name: str, value: str, max_age: int | None) -> None:
    response.set_cookie(
        name,
        value,
        max_age=max_age,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )


def set_session_cookie(response: Response, token: str, *, remember: bool = False) -> None:
    """Không nhớ đăng nhập thì cookie mất khi đóng trình duyệt; máy chủ vẫn giữ hạn riêng."""
    max_age = int(REMEMBER_TTL.total_seconds()) if remember else None
    _set_cookie(response, SESSION_COOKIE, token, max_age)


def clear_session_cookie(response: Response) -> None:
    _set_cookie(response, SESSION_COOKIE, "", 0)


def set_signup_cookie(response: Response, proof: str) -> None:
    _set_cookie(response, SIGNUP_COOKIE, proof, 24 * 3600)


def set_google_cookie(response: Response, name: str, value: str) -> None:
    """Hạn thật nằm trong giá trị đã ký; cookie mất khi đóng trình duyệt. Rỗng là xóa."""
    _set_cookie(response, name, value, None if value else 0)


def guest_id_of(request: Request) -> str | None:
    """Mã khách để lưu CSDL (đã băm, lộ CSDL cũng không giả được cookie)."""
    token = request.cookies.get(GUEST_COOKIE)
    return hash_token(token) if token else None


def ensure_guest(request: Request, response: Response) -> str:
    """Trả mã khách, chưa có thì tạo và đặt cookie vào `response`."""
    existing = guest_id_of(request)
    if existing:
        return existing
    token = secrets.token_urlsafe(32)
    _set_cookie(response, GUEST_COOKIE, token, int(GUEST_TTL.total_seconds()))
    return hash_token(token)
