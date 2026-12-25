"""Thông báo trong ứng dụng (gói 2)."""

from fastapi import APIRouter

from app.core.db import Db, DbRoute
from app.core.permissions import PatientActor
from app.schemas.base import Paging
from app.schemas.booking import NotificationPage, ReadNotificationsIn, UnreadCount
from app.services import notifications

router = APIRouter(prefix="/notifications", tags=["notifications"], route_class=DbRoute)


@router.get("")
def list_notifications(actor: PatientActor, db: Db, paging: Paging) -> NotificationPage:
    return notifications.list_page(db, actor.id, paging.page, paging.page_size)


@router.post("/read")
def mark_read(actor: PatientActor, db: Db, body: ReadNotificationsIn) -> UnreadCount:
    with db.begin():
        return UnreadCount(unread=notifications.mark_read(db, actor.id, body.ids))
