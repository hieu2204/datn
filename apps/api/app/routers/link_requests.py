"""Quản trị viên duyệt yêu cầu nối hồ sơ do lễ tân gửi."""

from fastapi import APIRouter

from app.core.db import Db, DbRoute
from app.core.permissions import AdminActor
from app.enums import LinkRequestStatus
from app.schemas.base import Page, Paging
from app.schemas.staff import LinkRequestOut, LinkRequestRejectIn
from app.services import staff
from app.services.booking import run_transaction

router = APIRouter(prefix="/admin/link-requests", tags=["admin"], route_class=DbRoute)


@router.get("")
def list_link_requests(
    actor: AdminActor,
    db: Db,
    paging: Paging,
    status: LinkRequestStatus = LinkRequestStatus.pending,
) -> Page[LinkRequestOut]:
    # Mở giao dịch vì có ghi nhật ký xem.
    with db.begin():
        items, total = staff.list_link_requests(db, actor, status, paging.page, paging.page_size)
        return Page(items=items, total=total, page=paging.page, page_size=paging.page_size)


@router.post("/{request_id}/approve")
def approve_link_request(actor: AdminActor, db: Db, request_id: str) -> LinkRequestOut:
    return run_transaction(db, lambda: staff.approve_link(db, actor, request_id))


@router.post("/{request_id}/reject")
def reject_link_request(
    actor: AdminActor, db: Db, request_id: str, body: LinkRequestRejectIn
) -> LinkRequestOut:
    return run_transaction(db, lambda: staff.reject_link(db, actor, request_id, body.reason))
