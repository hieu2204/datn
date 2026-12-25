"""Thông báo trong ứng dụng (gói 2)."""

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.models import Notification, new_id
from app.schemas.booking import NotificationOut, NotificationPage


def notify(
    db: Session,
    account_id: str,
    kind: str,
    title: str,
    body: str,
    link: str | None,
    dedupe_key: str,
) -> None:
    """Ghi một thông báo; trùng `dedupe_key` thì bỏ qua."""
    db.execute(
        insert(Notification)
        .values(
            id=new_id(),
            account_id=account_id,
            kind=str(kind),
            title=title,
            body=body,
            link=link,
            dedupe_key=dedupe_key,
            created_at=clock.now(db),
        )
        .on_conflict_do_nothing(index_elements=[Notification.dedupe_key])
    )


def unread_count(db: Session, account_id: str) -> int:
    return db.scalar(
        select(func.count()).where(
            Notification.account_id == account_id, Notification.read_at.is_(None)
        )
    )


def list_page(db: Session, account_id: str, page: int, page_size: int) -> NotificationPage:
    mine = Notification.account_id == account_id
    rows = db.scalars(
        select(Notification)
        .where(mine)
        .order_by(Notification.created_at.desc(), Notification.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return NotificationPage(
        items=[
            NotificationOut(
                id=row.id,
                kind=row.kind,
                title=row.title,
                body=row.body,
                link=row.link,
                read=row.read_at is not None,
                created_at=row.created_at,
            )
            for row in rows
        ],
        total=db.scalar(select(func.count()).where(mine)),
        page=page,
        page_size=page_size,
        unread=unread_count(db, account_id),
    )


def mark_read(db: Session, account_id: str, ids: list[str] | None) -> int:
    """Đánh dấu đã đọc; `ids` là None thì đọc hết. Trả số thông báo còn chưa đọc."""
    statement = update(Notification).where(
        Notification.account_id == account_id, Notification.read_at.is_(None)
    )
    if ids is not None:
        statement = statement.where(Notification.id.in_(ids))
    db.execute(statement.values(read_at=clock.now(db)))
    return unread_count(db, account_id)
