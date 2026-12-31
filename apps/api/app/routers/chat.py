"""Trợ lý AI (gói 3)."""

from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.ai import budget, conversation, redflags
from app.core import settings_store
from app.core.db import Db, DbRoute
from app.core.permissions import GuestOrPatient, MaybeActor
from app.core.rate_limit import client_ip
from app.core.security import Actor, ensure_guest, guest_id_of
from app.enums import ChatEngine, Role, TriageLevel
from app.models import Conversation
from app.schemas.chat import (
    ChatMessageIn,
    ChatStatus,
    ChatStream,
    ConversationBrief,
    ConversationDetail,
    ConversationList,
    TriageCheckIn,
    TriageCheckOut,
)
from app.services import booking

router = APIRouter(tags=["chat"], route_class=DbRoute)

SUGGESTIONS = [
    "Tôi hay ợ chua sau khi ăn, nên khám khoa nào?",
    "Khám BHYT cần mang gì?",
    "Giờ làm việc của bệnh viện?",
    "Đổi lịch hẹn của tôi",
]


def _owner(actor: Actor | None, request: Request) -> conversation.Owner:
    return conversation.Owner(actor, guest_id_of(request), client_ip(request))


@router.get("/chat/status")
def get_chat_status(actor: MaybeActor, db: Db) -> ChatStatus:
    config = settings_store.get_group(db, "ai")
    reason = budget.why_basic(db, actor, config["model"])
    return ChatStatus(
        engine=ChatEngine.basic if reason else ChatEngine.claude,
        reason=reason,
        needs_consent=reason == "no_consent" and actor is not None and actor.role == Role.patient,
        guest_allowed=config["allow_guest"],
        booking_allowed=config["allow_booking"],
        suggestions=SUGGESTIONS,
    )


# Không nhận `db`: kết nối sẽ bị giữ suốt luồng. Mỗi truy vấn tự mở SessionLocal
# trong run_in_threadpool. Cookie khách đặt vào header của StreamingResponse.
@router.post(
    "/chat/messages",
    response_class=StreamingResponse,
    responses={
        200: {
            "model": ChatStream,
            "description": "text/event-stream; ChatStream chỉ mô tả kiểu của từng sự kiện",
        }
    },
)
async def send_message(actor: GuestOrPatient, request: Request, body: ChatMessageIn):
    # Cookie của khách mới được gom vào phản hồi tạm rồi chép sang luồng.
    cookies = Response()
    guest_id = guest_id_of(request) if actor else ensure_guest(request, cookies)
    owner = conversation.Owner(actor, guest_id, client_ip(request))
    prepared = await run_in_threadpool(conversation.prepare, owner, body)
    response = StreamingResponse(
        conversation.stream(prepared),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
    for value in cookies.headers.getlist("set-cookie"):
        response.headers.append("set-cookie", value)
    return response


@router.get("/chat/conversations")
def list_conversations(actor: GuestOrPatient, db: Db, request: Request) -> ConversationList:
    rows = db.scalars(
        select(Conversation)
        .where(conversation.owned_by(_owner(actor, request)))
        .order_by(Conversation.updated_at.desc(), Conversation.id)
        .limit(30)
    )
    return ConversationList(items=[ConversationBrief.model_validate(row) for row in rows])


@router.get("/chat/conversations/{conversation_id}")
def get_conversation(
    actor: GuestOrPatient, db: Db, request: Request, conversation_id: str
) -> ConversationDetail:
    found = conversation.find_owned(db, _owner(actor, request), conversation_id)
    locked = found.triage_level == TriageLevel.red
    return ConversationDetail(
        id=found.id,
        title=found.title,
        triage_level=found.triage_level,
        triage_pending=found.triage_pending,
        locked=locked,
        messages=[
            conversation.to_message(item, locked=locked)
            for item in conversation.messages_of(db, found.id)
        ],
    )


@router.delete("/chat/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    actor: GuestOrPatient, db: Db, request: Request, response: Response, conversation_id: str
) -> None:
    with db.begin():
        if actor:
            # Cùng thứ tự khóa với lúc xác nhận lịch: tài khoản trước, hội thoại sau.
            booking.lock_account(db, actor.id)
        db.delete(conversation.find_owned(db, _owner(actor, request), conversation_id, lock=True))


@router.post("/triage/check")
def check_triage(actor: MaybeActor, body: TriageCheckIn) -> TriageCheckOut:
    result = redflags.check(body.text)
    return TriageCheckOut(level=result.level, message=result.message)
