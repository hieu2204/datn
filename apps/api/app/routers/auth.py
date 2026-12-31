"""Đăng ký, OTP, đăng nhập (gói 1)."""

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.core.db import Db, DbRoute
from app.core.permissions import MaybeActor
from app.core.rate_limit import client_ip
from app.core.security import (
    GOOGLE_FLOW_COOKIE,
    GOOGLE_SIGNUP_COOKIE,
    GUEST_COOKIE,
    SESSION_COOKIE,
    SIGNUP_COOKIE,
    clear_session_cookie,
    revoke_session,
    set_google_cookie,
    set_session_cookie,
    set_signup_cookie,
)
from app.schemas.account import (
    GoogleCompleteIn,
    GoogleSignup,
    GoogleState,
    LoginIn,
    MeEnvelope,
    OtpSent,
    RegisterIn,
    ResetPasswordIn,
    SendOtpIn,
    StaffLoginIn,
    VerifyOtpIn,
    VerifyOtpOut,
)
from app.services import auth, google

router = APIRouter(prefix="/auth", tags=["auth"], route_class=DbRoute)


def clear_guest_cookie(response: Response) -> None:
    response.delete_cookie(
        GUEST_COOKIE, path="/", httponly=True, samesite="lax", secure=settings.cookie_secure
    )


@router.post("/register", status_code=202)
def register(
    actor: MaybeActor, db: Db, body: RegisterIn, request: Request, response: Response
) -> OtpSent:
    with db.begin():
        sent, proof = auth.register(db, body, client_ip(request))
    set_signup_cookie(response, proof)
    return sent


@router.post("/send-otp", status_code=202)
def send_otp(actor: MaybeActor, db: Db, body: SendOtpIn, request: Request) -> OtpSent:
    with db.begin():
        return auth.send_otp(db, body.email, body.purpose, client_ip(request))


@router.post("/verify-otp")
def verify_otp(
    actor: MaybeActor, db: Db, body: VerifyOtpIn, request: Request, response: Response
) -> VerifyOtpOut:
    proof = request.cookies.get(SIGNUP_COOKIE, "")
    with db.begin():
        account, reset_token = auth.verify_otp(
            db, body.email, body.purpose, body.code, proof, client_ip(request)
        )
        if reset_token:
            return VerifyOtpOut(me=None, reset_token=reset_token)
        token, remember = auth.open_session(db, account, remember=body.remember, replaces=actor)
        me = auth.me_out(db, account)
    set_session_cookie(response, token, remember=remember)
    return VerifyOtpOut(me=me, reset_token=None)


@router.post("/login")
def login(
    actor: MaybeActor, db: Db, body: LoginIn, request: Request, response: Response
) -> MeEnvelope:
    with db.begin():
        account = auth.login(db, body.email, body.password, ip=client_ip(request))
        token, remember = auth.open_session(db, account, remember=body.remember, replaces=actor)
        me = auth.me_out(db, account)
    set_session_cookie(response, token, remember=remember)
    return MeEnvelope(me=me)


@router.post("/staff/login")
def staff_login(
    actor: MaybeActor, db: Db, body: StaffLoginIn, request: Request, response: Response
) -> MeEnvelope:
    with db.begin():
        account = auth.login(db, body.email, body.password, staff=True, ip=client_ip(request))
        token, remember = auth.open_session(db, account, remember=False, replaces=actor)
        me = auth.me_out(db, account)
    set_session_cookie(response, token, remember=remember)
    return MeEnvelope(me=me)


@router.post("/logout", status_code=204)
def logout(actor: MaybeActor, db: Db, request: Request, response: Response) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with db.begin():
            revoke_session(db, token)
    clear_session_cookie(response)
    # Máy dùng chung: người sau không được thấy hội thoại của khách trước đó.
    clear_guest_cookie(response)


@router.post("/reset-password", status_code=204)
def reset_password(actor: MaybeActor, db: Db, body: ResetPasswordIn) -> None:
    with db.begin():
        auth.reset_password(db, body.reset_token, body.new_password)


# --- Google -------------------------------------------------------------------

ShortQuery = Annotated[str | None, Query(max_length=2000)]


def _to_web(path: str, **query: str | None) -> RedirectResponse:
    values = {name: value for name, value in query.items() if value}
    suffix = f"?{urlencode(values)}" if values else ""
    return RedirectResponse(settings.web_origin + path + suffix, status_code=302)


@router.get("/google")
def google_state(actor: MaybeActor, request: Request) -> GoogleState:
    identity = google.read_signup(request.cookies.get(GOOGLE_SIGNUP_COOKIE))
    signup = GoogleSignup(email=identity.email, full_name=identity.full_name) if identity else None
    return GoogleState(enabled=google.enabled(), signup=signup)


# Trình duyệt mở thẳng hai địa chỉ dưới đây nên lỗi chuyển về trang đăng nhập, không trả JSON.
@router.get("/google/start", status_code=302, response_class=RedirectResponse)
def google_start(
    actor: MaybeActor, next_path: Annotated[str | None, Query(alias="next")] = None
) -> RedirectResponse:
    if not google.enabled():
        return _to_web("/dang-nhap", google="loi", next=google.safe_next(next_path))
    url, flow = google.begin(next_path)
    response = RedirectResponse(url, status_code=302)
    set_google_cookie(response, GOOGLE_FLOW_COOKIE, flow)
    return response


@router.get("/google/callback", status_code=302, response_class=RedirectResponse)
def google_callback(
    actor: MaybeActor,
    db: Db,
    request: Request,
    code: ShortQuery = None,
    state: ShortQuery = None,
    error: ShortQuery = None,
) -> RedirectResponse:
    flow = request.cookies.get(GOOGLE_FLOW_COOKIE)
    next_path = google.next_of(flow)
    try:
        identity = google.identify(flow, state, code, error)
        with db.begin():
            account = google.find_account(db, identity)
            if account:
                token, remember = auth.open_session(db, account, remember=False, replaces=actor)
                home = auth.HOME_PATHS[account.role]
    except google.GoogleRefused as refused:
        response = _to_web("/dang-nhap", google=refused.reason, next=next_path)
    else:
        if account:
            response = _to_web(next_path or home)
            set_session_cookie(response, token, remember=remember)
        else:
            response = _to_web("/dang-ky/google", next=next_path)
            set_google_cookie(response, GOOGLE_SIGNUP_COOKIE, google.seal_signup(identity))
    set_google_cookie(response, GOOGLE_FLOW_COOKIE, "")
    return response


@router.post("/google/complete")
def google_complete(
    actor: MaybeActor, db: Db, body: GoogleCompleteIn, request: Request, response: Response
) -> MeEnvelope:
    with db.begin():
        account = google.complete(db, request.cookies.get(GOOGLE_SIGNUP_COOKIE), body)
        token, remember = auth.open_session(db, account, remember=False, replaces=actor)
        me = auth.me_out(db, account)
    set_session_cookie(response, token, remember=remember)
    set_google_cookie(response, GOOGLE_SIGNUP_COOKIE, "")
    return MeEnvelope(me=me)
