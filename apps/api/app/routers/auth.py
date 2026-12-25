"""Đăng ký, OTP, đăng nhập (gói 1)."""

from fastapi import APIRouter, Request, Response

from app.core.db import Db, DbRoute
from app.core.permissions import MaybeActor
from app.core.security import (
    SESSION_COOKIE,
    SIGNUP_COOKIE,
    clear_session_cookie,
    revoke_session,
    set_session_cookie,
    set_signup_cookie,
)
from app.schemas.account import (
    LoginIn,
    MeEnvelope,
    OtpSent,
    RegisterIn,
    ResetPasswordIn,
    SendOtpIn,
    VerifyOtpIn,
    VerifyOtpOut,
)
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"], route_class=DbRoute)


@router.post("/register", status_code=202)
def register(actor: MaybeActor, db: Db, body: RegisterIn, response: Response) -> OtpSent:
    with db.begin():
        sent, proof = auth.register(db, body)
    set_signup_cookie(response, proof)
    return sent


@router.post("/send-otp", status_code=202)
def send_otp(actor: MaybeActor, db: Db, body: SendOtpIn) -> OtpSent:
    with db.begin():
        return auth.send_otp(db, body.email, body.purpose)


@router.post("/verify-otp")
def verify_otp(
    actor: MaybeActor, db: Db, body: VerifyOtpIn, request: Request, response: Response
) -> VerifyOtpOut:
    proof = request.cookies.get(SIGNUP_COOKIE, "")
    with db.begin():
        account, reset_token = auth.verify_otp(db, body.email, body.purpose, body.code, proof)
        if reset_token:
            return VerifyOtpOut(me=None, reset_token=reset_token)
        token, remember = auth.open_session(db, account, remember=body.remember, replaces=actor)
        me = auth.me_out(db, account)
    set_session_cookie(response, token, remember=remember)
    return VerifyOtpOut(me=me, reset_token=None)


@router.post("/login")
def login(actor: MaybeActor, db: Db, body: LoginIn, response: Response) -> MeEnvelope:
    with db.begin():
        account = auth.login(db, body.email, body.password)
        token, remember = auth.open_session(db, account, remember=body.remember, replaces=actor)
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


@router.post("/reset-password", status_code=204)
def reset_password(actor: MaybeActor, db: Db, body: ResetPasswordIn) -> None:
    with db.begin():
        auth.reset_password(db, body.reset_token, body.new_password)
