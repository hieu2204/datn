"""Nhật ký nhân viên xem dữ liệu nhạy cảm hoặc đổi cấu hình."""

from sqlalchemy.orm import Session

from app.core import clock
from app.core.security import Actor
from app.models import AuditLog


def log(db: Session, actor: Actor, action: str, entity: str, entity_id: str) -> None:
    """Ghi trong giao dịch hiện tại. Route GET có ghi audit cũng phải `with db.begin():`."""
    db.add(
        AuditLog(
            actor_id=actor.id,
            actor_role=actor.role,
            action=action,
            entity=entity,
            entity_id=entity_id,
            created_at=clock.real_now(),
        )
    )
