"""Tài khoản đang đăng nhập (gói 1)."""

from fastapi import APIRouter, Response

from app.core import clock
from app.core.db import Db, DbRoute
from app.core.permissions import AnyActor, MaybeActor, PasswordActor, PatientActor
from app.core.security import clear_session_cookie
from app.models import Account
from app.schemas.account import (
    AiConsentIn,
    ChangePasswordIn,
    CurrentMe,
    DeleteAccountIn,
    ExportOut,
    MeEnvelope,
    UpdateMeIn,
)
from app.services import account_removal, auth

router = APIRouter(prefix="/me", tags=["me"], route_class=DbRoute)


@router.get("")
def get_me(actor: MaybeActor, db: Db) -> CurrentMe:
    account = db.get(Account, actor.id) if actor else None
    return CurrentMe(me=auth.me_out(db, account) if account else None, server_now=clock.now(db))


@router.patch("")
def update_me(actor: AnyActor, db: Db, body: UpdateMeIn) -> MeEnvelope:
    with db.begin():
        account = db.get_one(Account, actor.id)
        for name, value in body.model_dump(exclude_unset=True).items():
            setattr(account, name, value)
        return MeEnvelope(me=auth.me_out(db, account))


@router.post("/change-password", status_code=204)
def change_password(actor: PasswordActor, db: Db, body: ChangePasswordIn) -> None:
    with db.begin():
        auth.change_password(db, actor, body.current_password, body.new_password)


@router.post("/ai-consent")
def set_ai_consent(actor: PatientActor, db: Db, body: AiConsentIn) -> MeEnvelope:
    with db.begin():
        account = auth.set_ai_consent(db, actor, body.accepted)
        return MeEnvelope(me=auth.me_out(db, account))


@router.post("/delete", status_code=204)
def delete_account(actor: PatientActor, db: Db, body: DeleteAccountIn, response: Response) -> None:
    with db.begin():
        account_removal.delete_own_account(db, actor, body.password)
    clear_session_cookie(response)


@router.get("/export")
def export_my_data(actor: PatientActor, db: Db, response: Response) -> ExportOut:
    filename = f"an-tam-du-lieu-{clock.today(db)}.json"
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return auth.export_data(db, actor)
