"""Kho tri thức và log AI (gói 3)."""

import re
from typing import Annotated, Any

from fastapi import APIRouter, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import kb, logs
from app.core import audit, clock
from app.core.db import Db, DbRoute
from app.core.errors import AppError, ErrorCode
from app.core.permissions import AdminActor
from app.core.text import fold
from app.enums import KbKind
from app.models import KbChunk, KbDocument, new_id
from app.schemas.admin_ai import (
    AiLogDetail,
    AiLogPage,
    AiLogResult,
    KbChunkOut,
    KbCreate,
    KbDetail,
    KbHit,
    KbItem,
    KbList,
    KbSearchIn,
    KbSearchOut,
    KbUpdate,
)
from app.schemas.base import Paging, SearchQuery

router = APIRouter(prefix="/admin", tags=["admin-ai"], route_class=DbRoute)


def _fields(document: KbDocument, chunk_count: int) -> dict[str, Any]:
    return {
        "id": document.id,
        "title": document.title,
        "kind": document.kind,
        "status": document.status,
        "ai_use": document.ai_use,
        "chunk_count": chunk_count,
        "updated_at": document.updated_at,
    }


def _find(db: Session, document_id: str, *, lock: bool = False) -> KbDocument:
    document = db.get(KbDocument, document_id, with_for_update=lock or None)
    if document is None:
        raise AppError(ErrorCode.NOT_FOUND)
    return document


def _ensure_slug(db: Session, document: KbDocument) -> None:
    """Bài cẩm nang cần đường dẫn mới hiện ở /cam-nang. Đã có thì giữ, để link cũ còn mở được."""
    if document.kind != KbKind.article or document.slug:
        return
    base = re.sub(r"[^a-z0-9]+", "-", fold(document.title).lower()).strip("-")[:80] or "bai-viet"
    slug, number = base, 1
    while db.scalar(select(KbDocument.id).where(KbDocument.slug == slug)):
        number += 1
        slug = f"{base}-{number}"
    document.slug = slug


def _detail(db: Session, document: KbDocument) -> KbDetail:
    chunks = db.scalars(
        select(KbChunk).where(KbChunk.document_id == document.id).order_by(KbChunk.position)
    ).all()
    return KbDetail(
        **_fields(document, len(chunks)),
        body_md=document.body_md,
        source_label=document.source_label,
        chunks=[KbChunkOut.model_validate(chunk) for chunk in chunks],
    )


@router.get("/kb")
def list_documents(actor: AdminActor, db: Db) -> KbList:
    counts = dict(
        db.execute(select(KbChunk.document_id, func.count()).group_by(KbChunk.document_id)).all()
    )
    documents = db.scalars(select(KbDocument).order_by(KbDocument.kind, KbDocument.title))
    return KbList(items=[KbItem(**_fields(item, counts.get(item.id, 0))) for item in documents])


@router.get("/kb/{document_id}")
def get_document(actor: AdminActor, db: Db, document_id: str) -> KbDetail:
    return _detail(db, _find(db, document_id))


@router.post("/kb", status_code=201)
def create_document(actor: AdminActor, db: Db, body: KbCreate) -> KbDetail:
    with db.begin():
        document = KbDocument(
            id=new_id(),
            **body.model_dump(),
            sources=[],
            summary=kb.summarize(body.body_md),
            updated_at=clock.now(db),
            updated_by=actor.id,
        )
        _ensure_slug(db, document)
        db.add(document)
        db.flush()
        kb.rebuild_chunks(db, document)
        audit.log(db, actor, "kb.create", "kb_document", document.id)
        return _detail(db, document)


@router.put("/kb/{document_id}")
def update_document(actor: AdminActor, db: Db, document_id: str, body: KbUpdate) -> KbDetail:
    with db.begin():
        document = _find(db, document_id, lock=True)
        for name, value in body.model_dump(exclude_unset=True).items():
            setattr(document, name, value)
        _ensure_slug(db, document)
        document.summary = kb.summarize(document.body_md)
        document.updated_at = clock.now(db)
        document.updated_by = actor.id
        db.flush()
        kb.rebuild_chunks(db, document)
        audit.log(db, actor, "kb.update", "kb_document", document.id)
        return _detail(db, document)


@router.delete("/kb/{document_id}", status_code=204)
def delete_document(actor: AdminActor, db: Db, document_id: str) -> None:
    with db.begin():
        db.delete(_find(db, document_id, lock=True))
        audit.log(db, actor, "kb.delete", "kb_document", document_id)


@router.post("/kb/search")
def search_documents(actor: AdminActor, db: Db, body: KbSearchIn) -> KbSearchOut:
    result = kb.search(db, body.q)
    return KbSearchOut(
        items=[
            KbHit(
                document_id=hit.document.id,
                title=hit.document.title,
                heading=hit.chunk.heading,
                content=hit.chunk.content,
                score=hit.score,
                answered=kb.is_enough(hit),
            )
            for hit in result.hits
        ]
    )


@router.get("/ai-logs")
def list_ai_logs(
    actor: AdminActor,
    db: Db,
    paging: Paging,
    q: SearchQuery = None,
    result: AiLogResult = AiLogResult.all,
    days: Annotated[int, Query(ge=1, le=90)] = 7,
) -> AiLogPage:
    with db.begin():
        audit.log_view(db, actor, "list_ai_logs", "conversation", "list")
        return logs.list_logs(db, q, result, days, paging)


@router.get("/ai-logs/{conversation_id}")
def get_ai_log(actor: AdminActor, db: Db, conversation_id: str) -> AiLogDetail:
    with db.begin():
        detail = logs.get_log(db, conversation_id)
        audit.log(db, actor, "view_ai_log", "conversation", conversation_id)
        return detail
