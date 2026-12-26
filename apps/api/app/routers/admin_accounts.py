"""Quản trị tài khoản và nhật ký thao tác."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.db import Db, DbRoute
from app.core.permissions import AdminActor
from app.enums import AccountStatus, Role
from app.schemas.admin_accounts import (
    AccountUpdate,
    AdminAccount,
    AdminAccountPage,
    AuditPage,
    StaffAccountCreate,
    TemporaryPassword,
)
from app.schemas.base import Paging, SearchQuery
from app.services import accounts as service

router = APIRouter(prefix="/admin", tags=["admin"], route_class=DbRoute)

ShortFilter = Annotated[str | None, Query(max_length=100)]


@router.get("/accounts")
def list_accounts(
    actor: AdminActor,
    db: Db,
    paging: Paging,
    q: SearchQuery = None,
    role: Role | None = None,
    status: AccountStatus | None = None,
) -> AdminAccountPage:
    return service.list_accounts(db, actor, q, role, status, paging)


@router.post("/accounts", status_code=201)
def create_account(actor: AdminActor, db: Db, body: StaffAccountCreate) -> TemporaryPassword:
    with db.begin():
        return service.create_account(db, actor, body)


@router.patch("/accounts/{account_id}")
def update_account(actor: AdminActor, db: Db, account_id: str, body: AccountUpdate) -> AdminAccount:
    with db.begin():
        return service.update_account(db, actor, account_id, body)


@router.post("/accounts/{account_id}/disable")
def disable_account(actor: AdminActor, db: Db, account_id: str) -> AdminAccount:
    with db.begin():
        return service.disable_account(db, actor, account_id)


@router.post("/accounts/{account_id}/enable")
def enable_account(actor: AdminActor, db: Db, account_id: str) -> AdminAccount:
    with db.begin():
        return service.enable_account(db, actor, account_id)


@router.post("/accounts/{account_id}/reset-password")
def reset_account_password(actor: AdminActor, db: Db, account_id: str) -> TemporaryPassword:
    with db.begin():
        return service.reset_staff_password(db, actor, account_id)


@router.post("/accounts/{account_id}/unlock-booking")
def unlock_booking(actor: AdminActor, db: Db, account_id: str) -> AdminAccount:
    with db.begin():
        return service.unlock_booking(db, actor, account_id)


@router.get("/audit-logs")
def list_audit_logs(
    actor: AdminActor,
    db: Db,
    paging: Paging,
    entity: ShortFilter = None,
    actor_id: ShortFilter = None,
    days: Annotated[int, Query(ge=1, le=90)] = 7,
) -> AuditPage:
    return service.list_audit(db, entity, actor_id, days, paging)
