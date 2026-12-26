"""Nhật ký nhân viên xem dữ liệu nhạy cảm hoặc đổi cấu hình."""

from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.security import Actor
from app.models import AuditLog

# Các danh sách được web hỏi lại mỗi 15 giây, ghi từng lần thì nhật ký thành vô dụng.
VIEW_WINDOW = timedelta(minutes=10)


def log(
    db: Session,
    actor: Actor,
    action: str,
    entity: str,
    entity_id: str,
    detail: dict[str, Any] | None = None,
) -> None:
    """Ghi trong giao dịch hiện tại. Route GET có ghi audit cũng phải `with db.begin():`."""
    db.add(
        AuditLog(
            actor_id=actor.id,
            actor_role=actor.role,
            action=action,
            entity=entity,
            entity_id=entity_id,
            detail=detail,
            created_at=clock.real_now(),
        )
    )


def log_view(db: Session, actor: Actor, action: str, entity: str, entity_id: str) -> None:
    """Ghi việc xem danh sách, tối đa một dòng cho mỗi người mỗi loại trong 10 phút."""
    recent = select(AuditLog.id).where(
        AuditLog.created_at > clock.real_now() - VIEW_WINDOW,
        AuditLog.actor_id == actor.id,
        AuditLog.action == action,
    )
    if db.scalar(recent.limit(1)):
        return
    # Hai thẻ trình duyệt hỏi cùng lúc: chờ nhau rồi xem lại, chỉ khi sắp ghi.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(f"audit:{actor.id}:{action}"))))
    if db.scalar(recent.limit(1)) is None:
        log(db, actor, action, entity, entity_id)


def changes(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any] | None:
    """`detail` cho cấu hình: {tên trường: {"old": ..., "new": ...}}, chỉ trường có đổi."""
    names = [name for name in {**old, **new} if old.get(name) != new.get(name)]
    return {name: {"old": old.get(name), "new": new.get(name)} for name in names} or None
