"""Một lượt chat từ lúc nhận tin tới lúc lưu câu trả lời, phát sự kiện SSE."""

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any
from weakref import WeakValueDictionary

from pydantic import TypeAdapter
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.ai import basic, budget, claude, nlu, prompt, redflags
from app.ai.output_filter import scrub
from app.ai.privacy import redact
from app.ai.tools import ToolContext
from app.core import clock, rate_limit, settings_store
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.emergency import CALL_EMERGENCY
from app.core.errors import AppError, ErrorCode
from app.core.security import Actor
from app.enums import ChatEngine, MessageRole, Relation, TriageLevel
from app.models import Conversation, Department, Message, new_id
from app.schemas.base import ResponseModel
from app.schemas.chat import (
    Card,
    CardEvent,
    ChatMessage,
    ChatMessageIn,
    DeltaData,
    DeltaEvent,
    DoneData,
    DoneEvent,
    EmergencyData,
    EmergencyEvent,
    ErrorData,
    ErrorEvent,
    MetaData,
    MetaEvent,
    SourceItem,
    SourcesData,
    SourcesEvent,
    StatusData,
    StatusEvent,
    TriageAnswerAction,
)
from app.services import booking

logger = logging.getLogger("antam.ai")

GUEST_LIMIT, ALL_GUESTS_LIMIT, ACCOUNT_LIMIT, HOUR = 10, 200, 30, 3600
# Tin có dấu hiệu nguy hiểm không bị chặn, nhưng quá số này thì trả lời mà không ghi thêm tin nào,
# để không ai làm đầy CSDL bằng câu cấp cứu giả.
SAFETY_GUEST_LIMIT, SAFETY_ALL_GUESTS_LIMIT, SAFETY_ACCOUNT_LIMIT = 30, 1000, 60
# Người đang nguy cấp không chờ khóa CSDL lâu hơn mức này.
EMERGENCY_LOCK_TIMEOUT = "5s"
PING_SECONDS = 15.0
TITLE_LENGTH = 48
_LEVELS = [TriageLevel.normal, TriageLevel.yellow, TriageLevel.red]
# Khóa của câu hỏi an toàn trong conversations.state, chỉ `prepare` được ghi.
_TRIAGE_KEYS = ("pending", "cleared")
# Thẻ dẫn tới đặt lịch, không bao giờ hiện trong hội thoại đỏ.
BOOKING_CARDS = {"departments", "doctors", "slots", "booking", "hold_exists", "triage"}

EMERGENCY_TEXT = (
    "Mình không thể chẩn đoán bệnh qua tin nhắn, nhưng điều bạn mô tả cần được giúp đỡ ngay. "
    f"Hãy gọi {CALL_EMERGENCY}, hoặc đến khoa Cấp cứu gần nhất. "
    "Mình dừng việc đặt lịch trong cuộc trò chuyện này."
)

_cards = TypeAdapter(list[Card])


@dataclass(frozen=True)
class Owner:
    """Người sở hữu hội thoại: tài khoản, hoặc khách nhận ra bằng cookie."""

    actor: Actor | None
    guest_id: str | None
    ip: str = ""

    @property
    def key(self) -> str:
        return f"account:{self.actor.id}" if self.actor else f"guest:{self.guest_id}"

    def owns(self, conversation: Conversation) -> bool:
        if conversation.account_id is not None:
            return self.actor is not None and conversation.account_id == self.actor.id
        return self.guest_id is not None and conversation.guest_id == self.guest_id


@dataclass
class Prepared:
    conversation_id: str
    title: str
    message_id: str
    text: str
    body: ChatMessageIn
    actor: Actor | None
    level: TriageLevel
    # Tin này làm hội thoại chuyển đỏ (hoặc lại có dấu hiệu nguy hiểm).
    emergency: EmergencyData | None = None
    pending: bool = False
    just_asked: bool = False
    cleared: bool = False
    # Đã trả lời tin này rồi (web gửi lại cùng client_message_id).
    stored: ChatMessage | None = None
    # False: tin chưa vào CSDL (lỗi, hoặc vượt trần an toàn), câu trả lời cũng không lưu.
    saved: bool = True


# --- Đọc ------------------------------------------------------------------------


def find_owned(
    db: Session, owner: Owner, conversation_id: str, *, lock: bool = False
) -> Conversation:
    conversation = db.get(Conversation, conversation_id, with_for_update=lock or None)
    if conversation is None or not owner.owns(conversation):
        raise AppError(ErrorCode.NOT_FOUND)
    return conversation


def owned_by(owner: Owner) -> Any:
    mine = Conversation.guest_id == (owner.guest_id or "")
    return or_(Conversation.account_id == owner.actor.id, mine) if owner.actor else mine


def to_message(message: Message, *, locked: bool) -> ChatMessage:
    payload = message.payload or {}
    cards = [
        card
        for card in payload.get("cards", [])
        if not (locked and card.get("type") in BOOKING_CARDS)
    ]
    return ChatMessage(
        id=message.id,
        role=message.role,
        content=message.content,
        created_at=message.created_at,
        engine=message.engine,
        sources=[SourceItem.model_validate(item) for item in payload.get("sources", [])],
        cards=_cards.validate_python(cards),
        emergency=payload.get("emergency"),
    )


def messages_of(db: Session, conversation_id: str) -> Sequence[Message]:
    return db.scalars(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.seq)
    ).all()


# --- Bước 1 tới 3: che, luật cấp cứu, giới hạn -----------------------------------


@dataclass
class _Triage:
    level: TriageLevel
    pending: bool
    just_asked: bool
    cleared: bool
    state: dict[str, Any]
    emergency: EmergencyData | None
    # Tin mức vàng đang cần câu hỏi an toàn. Câu trả lời là mẫu cố định, không gọi model.
    asks: bool = False


def _triage(
    conversation: Conversation | None, history: list[str], message: str, body: ChatMessageIn
) -> _Triage:
    level = conversation.triage_level if conversation else TriageLevel.normal
    pending = bool(conversation and conversation.triage_pending)
    state = dict(conversation.state) if conversation else {}
    result = redflags.check(message, history)
    answer: bool | None = None
    if isinstance(body.action, TriageAnswerAction):
        answer = body.action.value == "yes"
    elif pending:
        answer = nlu.yes_or_no(message)
    asked, cleared = list(state.get("pending", [])), list(state.get("cleared", []))

    said_yes = answer is True and (pending or isinstance(body.action, TriageAnswerAction))
    if result.level == TriageLevel.red or (said_yes and level != TriageLevel.red):
        matched = result.matched if result.level == TriageLevel.red else asked
        return _Triage(TriageLevel.red, False, False, False, state, redflags.emergency(matched))
    if level == TriageLevel.red:
        return _Triage(level, False, False, False, state, None)

    just_cleared = pending and answer is False
    if just_cleared:
        cleared = list(dict.fromkeys(cleared + asked))
        asked, pending = [], False
    new = (
        [item for item in result.matched if item not in cleared and item not in asked]
        if result.level == TriageLevel.yellow
        else []
    )
    if new:
        asked, pending = [*asked, *new], True
    state |= {"pending": asked, "cleared": cleared}
    level = max(level, result.level, key=_LEVELS.index)
    asks = pending and result.level == TriageLevel.yellow
    return _Triage(level, pending, bool(new), just_cleared and not new, state, None, asks)


def _title(message: str) -> str:
    title = " ".join(message.split())
    return (
        title if len(title) <= TITLE_LENGTH else title[: TITLE_LENGTH - 1].rsplit(" ", 1)[0] + "…"
    )


def _find_sent(db: Session, owner: Owner, body: ChatMessageIn) -> Message | None:
    """Tin người dùng đã lưu với cùng client_message_id."""
    query = (
        select(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Message.client_message_id == body.client_message_id, owned_by(owner))
    )
    if body.conversation_id:
        query = query.where(Message.conversation_id == body.conversation_id)
    return db.scalars(query.limit(1)).first()


def _find_reply(db: Session, sent: Message) -> Message | None:
    following = db.scalars(
        select(Message)
        .where(Message.conversation_id == sent.conversation_id, Message.seq > sent.seq)
        .order_by(Message.seq)
        .limit(1)
    ).first()
    return following if following and following.role == MessageRole.assistant else None


def prepare(owner: Owner, body: ChatMessageIn) -> Prepared:
    """Chạy trước khi mở luồng nên lỗi ở đây trả JSON bình thường.

    Dấu hiệu nguy hiểm được xét trước mọi giới hạn, và tin mức đỏ thì lỗi gì cũng vẫn thấy 115.
    """
    message = redact(body.text)
    # Xét riêng tin này trước, để CSDL hỏng ngay từ truy vấn đầu vẫn biết là cấp cứu.
    emergency = _triage(None, [], message, body).emergency
    try:
        with SessionLocal() as db:
            conversation = (
                find_owned(db, owner, body.conversation_id) if body.conversation_id else None
            )
            sent = _find_sent(db, owner, body)
            if sent and (reply := _find_reply(db, sent)):
                return _replay(db, sent, reply, body, owner)
            found = _triage(conversation, _user_texts(db, conversation, sent), message, body)
            guests_allowed = settings_store.get(db, "ai.allow_guest")
        emergency = found.emergency
        record = True
        if emergency or found.asks:
            record = _below_safety_limit(owner)
        else:
            if owner.actor is None and not guests_allowed:
                raise AppError(ErrorCode.CHAT_GUEST_DISABLED)
            _count(owner)
        with SessionLocal() as db:
            return booking.run_transaction(
                db, lambda: _receive(db, owner, body, message, record, urgent=bool(emergency))
            )
    except Exception as error:
        if emergency is None:
            raise
        if not isinstance(error, AppError):
            # safe_logs chỉ ghi loại lỗi và vị trí mã, không có nội dung tin.
            logger.exception("Không lưu được tin cấp cứu, vẫn trả hướng dẫn 115")
        return _unsaved(owner, body, message, TriageLevel.red, emergency)


def _unsaved(
    owner: Owner,
    body: ChatMessageIn,
    message: str,
    level: TriageLevel,
    emergency: EmergencyData | None,
) -> Prepared:
    return Prepared(
        conversation_id=body.conversation_id or new_id(),
        title=_title(message),
        message_id=new_id(),
        text=message,
        body=body,
        actor=owner.actor,
        level=level,
        emergency=emergency,
        saved=False,
    )


def _receive(
    db: Session, owner: Owner, body: ChatMessageIn, message: str, record: bool, *, urgent: bool
) -> Prepared:
    """Ghi tin và mức nguy hiểm trong một giao dịch; có thể chạy lại khi bị khóa chéo.

    Thứ tự khóa giống lúc xác nhận lịch: tài khoản, hội thoại, giữ chỗ. Nhờ vậy tin cấp cứu và
    nút Xác nhận bấm cùng lúc phải xếp hàng ở tài khoản, không chờ vòng.
    """
    if urgent:
        db.execute(
            text("SELECT set_config('lock_timeout', :value, true)"),
            {"value": EMERGENCY_LOCK_TIMEOUT},
        )
    # Hai yêu cầu trùng client_message_id gửi cùng lúc: cái sau chờ rồi thấy tin đã lưu.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
        {"key": f"{owner.key}:{body.client_message_id}"},
    )
    if owner.actor:
        booking.lock_account(db, owner.actor.id)
    now = clock.now(db)
    sent = _find_sent(db, owner, body)
    if sent and (reply := _find_reply(db, sent)):
        return _replay(db, sent, reply, body, owner)
    conversation_id = sent.conversation_id if sent else body.conversation_id
    if conversation_id:
        conversation = find_owned(db, owner, conversation_id, lock=True)
    elif not record:
        found = _triage(None, [], message, body)
        return _unsaved(owner, body, message, found.level, found.emergency)
    else:
        conversation = Conversation(
            id=new_id(),
            account_id=owner.actor.id if owner.actor else None,
            guest_id=None if owner.actor else owner.guest_id,
            title=_title(message),
            triage_level=TriageLevel.normal,
            state={},
            engine=ChatEngine.basic,
            model=None,
            prompt_version="",
            created_at=now,
            updated_at=now,
        )
        db.add(conversation)
        db.flush()
    if owner.actor and conversation.account_id is None:
        # Khách vừa đăng nhập: hội thoại đi theo tài khoản để đặt lịch được.
        conversation.account_id, conversation.guest_id = owner.actor.id, None
    found = _triage(conversation, _user_texts(db, conversation, sent), message, body)
    if sent:
        # Gửi lại sau khi luồng đứt: trạng thái an toàn đã tính ở lần đầu.
        pending = conversation.triage_pending
        found = replace(
            found,
            pending=pending and found.emergency is None,
            just_asked=pending,
            cleared=bool(found.state.get("cleared"))
            and not pending
            and nlu.yes_or_no(message) is False,
            level=max(conversation.triage_level, found.level, key=_LEVELS.index),
        )
    elif record:
        db.add(
            Message(
                conversation_id=conversation.id,
                seq=_next_seq(db, conversation.id),
                role=MessageRole.user,
                content=message,
                payload={"action": body.action.model_dump(mode="json")} if body.action else {},
                client_message_id=body.client_message_id,
                created_at=now,
            )
        )
    # Mức nguy hiểm vẫn được ghi khi vượt trần: hội thoại đỏ phải khóa đặt lịch.
    conversation.triage_level = found.level
    if found.level == TriageLevel.red and conversation.account_id:
        booking.release_chat_holds(db, conversation.id, conversation.account_id)
    conversation.triage_pending = found.pending
    conversation.state = found.state
    if record:
        conversation.updated_at = now
    return Prepared(
        conversation_id=conversation.id,
        title=conversation.title,
        message_id=new_id(),
        text=message,
        body=body,
        actor=owner.actor,
        level=found.level,
        emergency=found.emergency,
        pending=found.pending,
        just_asked=found.just_asked,
        cleared=found.cleared,
        saved=record,
    )


def _user_texts(db: Session, conversation: Conversation | None, sent: Message | None) -> list[str]:
    if conversation is None:
        return []
    query = select(Message.content).where(
        Message.conversation_id == conversation.id, Message.role == MessageRole.user
    )
    if sent:
        query = query.where(Message.seq < sent.seq)
    return list(db.scalars(query.order_by(Message.seq.desc()).limit(6)))[::-1]


def _next_seq(db: Session, conversation_id: str) -> int:
    last = db.scalar(
        select(func.max(Message.seq)).where(Message.conversation_id == conversation_id)
    )
    return (last or 0) + 1


def _count(owner: Owner) -> None:
    if owner.actor:
        rate_limit.hit(f"chat:{owner.actor.id}", ACCOUNT_LIMIT, HOUR)
        return
    rate_limit.hit(f"chat:guest:{owner.guest_id}", GUEST_LIMIT, HOUR)
    # Xóa cookie là thành khách mới, nên còn chặn theo IP trước khi đụng trần chung của mọi khách.
    rate_limit.hit(f"chat:ip:{owner.ip}", settings.ip_chat_limit, HOUR)
    rate_limit.hit("chat:guests", ALL_GUESTS_LIMIT, HOUR)


def _below_safety_limit(owner: Owner) -> bool:
    """Đếm một tin có dấu hiệu nguy hiểm. False: đã vượt trần, trả lời nhưng đừng ghi."""
    if owner.actor:
        limits = [(f"chat:safety:{owner.actor.id}", SAFETY_ACCOUNT_LIMIT)]
    else:
        limits = [
            ("chat:safety:guests", SAFETY_ALL_GUESTS_LIMIT),
            (f"chat:safety:guest:{owner.guest_id}", SAFETY_GUEST_LIMIT),
            (f"chat:safety:ip:{owner.ip}", settings.ip_chat_limit),
        ]
    try:
        # Xem trước: đã vượt trần thì bộ đếm cũng không được ghi nữa.
        for key, limit in limits:
            rate_limit.check(key, limit, HOUR)
        for key, limit in limits:
            rate_limit.hit(key, limit, HOUR)
    except AppError:
        return False
    return True


def _replay(
    db: Session, sent: Message, reply: Message, body: ChatMessageIn, owner: Owner
) -> Prepared:
    conversation = db.get_one(Conversation, sent.conversation_id)
    return Prepared(
        conversation_id=conversation.id,
        title=conversation.title,
        message_id=reply.id,
        text=sent.content,
        body=body,
        actor=owner.actor,
        level=conversation.triage_level,
        stored=to_message(reply, locked=conversation.triage_level == TriageLevel.red),
    )


# --- Bước 4: chạy engine, lưu, phát sự kiện ---------------------------------------

# Hai tin của cùng một hội thoại chạy lần lượt để trí nhớ không ghi đè nhau.
_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
_running: set[asyncio.Task[None]] = set()


def encode(event: ResponseModel) -> str:
    data = event.model_dump(mode="json")
    return f"event: {data['event']}\ndata: {json.dumps(data['data'], ensure_ascii=False)}\n\n"


async def stream(prepared: Prepared) -> AsyncIterator[str]:
    """Thân của phản hồi SSE. Người dùng đóng kết nối thì dừng lượt Claude đang chờ."""
    turn = _Turn(prepared)
    task = asyncio.create_task(turn.produce())
    _running.add(task)
    task.add_done_callback(_running.discard)
    try:
        while True:
            try:
                event = await asyncio.wait_for(turn.queue.get(), PING_SECONDS)
            except TimeoutError:
                yield ": ping\n\n"
                continue
            if event is None:
                return
            yield encode(event)
    finally:
        turn.stop()


class _Turn:
    def __init__(self, prepared: Prepared) -> None:
        self.prepared = prepared
        self.queue: asyncio.Queue[ResponseModel | None] = asyncio.Queue()
        self.loop = asyncio.get_running_loop()
        self.model_task: asyncio.Task[claude.Outcome] | None = None
        self.stopped = False

    def emit(self, event: ResponseModel) -> None:
        self.queue.put_nowait(event)

    def status(self, tool: str | None, message: str) -> None:
        """Gọi được từ luồng phụ."""
        event = StatusEvent(data=StatusData(tool=tool, text=message))
        self.loop.call_soon_threadsafe(self.queue.put_nowait, event)

    def stop(self) -> None:
        self.stopped = True
        if self.model_task:
            self.model_task.cancel()

    def meta(self, engine: ChatEngine, notice: str | None) -> None:
        prepared = self.prepared
        data = MetaData(
            conversation_id=prepared.conversation_id,
            message_id=prepared.message_id,
            title=prepared.title,
            engine=engine,
            notice=notice,
        )
        self.emit(MetaEvent(data=data))

    def done(self, stop_reason: str, level: TriageLevel) -> None:
        self.emit(
            DoneEvent(
                data=DoneData(
                    message_id=self.prepared.message_id,
                    stop_reason=stop_reason,
                    triage_level=level,
                    locked=level == TriageLevel.red,
                )
            )
        )

    async def produce(self) -> None:
        prepared = self.prepared
        lock = _locks.setdefault(prepared.conversation_id, asyncio.Lock())
        started = False
        try:
            if prepared.stored:
                self.replay(prepared.stored)
                return
            async with lock:
                started = await self.answer()
        except Exception:
            logger.exception("Lượt chat lỗi")
            if not started:
                self.meta(ChatEngine.basic, None)
            message = "Hệ thống đang gặp sự cố. Vui lòng gửi lại sau ít phút."
            self.emit(ErrorEvent(data=ErrorData(code=ErrorCode.INTERNAL, message=message)))
            self.done("error", prepared.level)
        finally:
            self.queue.put_nowait(None)

    def replay(self, message: ChatMessage) -> None:
        self.meta(message.engine or ChatEngine.basic, None)
        self.send(message.content, message.cards, message.sources, message.emergency)
        self.done("emergency" if message.emergency else "end", self.prepared.level)

    def send(
        self,
        content: str,
        cards: Sequence[Any],
        sources: Sequence[SourceItem],
        emergency: EmergencyData | None,
    ) -> None:
        if emergency:
            self.emit(EmergencyEvent(data=emergency))
        for part in re.findall(r"\S+\s*|\s+", content):
            self.emit(DeltaEvent(data=DeltaData(text=part)))
        if sources:
            self.emit(SourcesEvent(data=SourcesData(items=list(sources))))
        for card in cards:
            self.emit(CardEvent(data=card))

    async def answer(self) -> bool:
        prepared = self.prepared
        if prepared.emergency:
            # Không đọc CSDL ở nhánh này: CSDL hỏng vẫn phải thấy 115.
            self.meta(ChatEngine.basic, None)
            await self.finish(EMERGENCY_TEXT, _Plan(), emergency=prepared.emergency)
            return True
        if not prepared.saved:
            # Mức vàng vượt trần an toàn: dặn 115, không hỏi lại vì câu hỏi không được lưu.
            self.meta(ChatEngine.basic, None)
            await self.finish(redflags.check(prepared.text).message or EMERGENCY_TEXT, _Plan())
            return True
        plan = await run_in_threadpool(_plan, prepared)
        self.meta(ChatEngine.claude if plan.usage_id else ChatEngine.basic, plan.notice)
        if plan.usage_id:
            try:
                outcome = await self.ask_claude(plan)
            except claude.ClaudeFailed:
                # Engine đổi giữa chừng: báo lại bằng một `meta` nữa trước khi có chữ nào.
                plan.usage_id, plan.notice = None, "claude_error"
                self.meta(ChatEngine.basic, plan.notice)
            except asyncio.CancelledError:
                if self.stopped:
                    return True
                raise
            else:
                emergency = redflags.emergency([], None) if outcome.emergency is not None else None
                await self.finish(
                    EMERGENCY_TEXT if emergency else outcome.text,
                    plan,
                    cards=outcome.cards,
                    sources=outcome.sources,
                    emergency=emergency,
                    raw=outcome.messages,
                )
                return True
        turn = basic.Turn(
            context=self.context(),
            text=prepared.text,
            action=prepared.body.action,
            state=plan.state,
            level=prepared.level,
            triage_pending=prepared.pending,
            just_asked=prepared.just_asked,
            cleared=prepared.cleared,
            status=self.status,
        )
        reply = await run_in_threadpool(basic.reply, turn)
        await self.finish(scrub(reply.text), plan, cards=reply.cards, sources=reply.sources)
        return True

    def context(self, state: dict[str, Any] | None = None) -> ToolContext:
        prepared, state = self.prepared, state or {}
        relation = nlu.find_relation(prepared.text)
        if relation is None and state.get("relation"):
            relation = Relation(state["relation"])
        return ToolContext(
            actor=prepared.actor,
            conversation_id=prepared.conversation_id,
            message_id=prepared.message_id,
            reason=state.get("reason"),
            relation=relation,
        )

    async def ask_claude(self, plan: "_Plan") -> claude.Outcome:
        """Quyết toán token dù lượt thành công, hỏng hay bị người dùng dừng."""
        usage = budget.Usage()
        failed = True
        self.model_task = asyncio.create_task(
            claude.run(plan.request, self.context(plan.state), usage, self.status)
        )
        if self.stopped:
            self.model_task.cancel()
        try:
            outcome = await self.model_task
            failed = False
            return outcome
        finally:
            self.model_task = None
            await asyncio.shield(
                run_in_threadpool(budget.settle, plan.usage_id, usage, failed=failed)
            )

    async def finish(
        self,
        content: str,
        plan: "_Plan",
        *,
        cards: Sequence[Any] = (),
        sources: Sequence[SourceItem] = (),
        emergency: EmergencyData | None = None,
        raw: list[Any] | None = None,
    ) -> None:
        """Lưu trước rồi mới phát, để `done` luôn ứng với một tin đã có trong lịch sử.

        Riêng khối cấp cứu phát trước khi lưu: không được chờ, cũng không được mất vì lỗi CSDL.
        """
        level = TriageLevel.red if emergency else self.prepared.level
        if emergency:
            self.emit(EmergencyEvent(data=emergency))
        if self.prepared.saved:
            try:
                level = await run_in_threadpool(
                    _save, self.prepared, plan, content, cards, sources, emergency, raw, level
                )
            except Exception:
                if emergency is None:
                    raise
                logger.exception("Không lưu được câu trả lời cấp cứu")
        if level == TriageLevel.red:
            cards = [card for card in cards if card.type not in BOOKING_CARDS]
        self.send(content, cards, sources, None)
        self.done("emergency" if emergency else "end", level)


@dataclass
class _Plan:
    # None: lượt này không đụng tới trí nhớ của hội thoại.
    state: dict[str, Any] | None = None
    notice: str | None = None
    # Có giá trị nghĩa là đã giữ tiền cho một lượt Claude.
    usage_id: str | None = None
    request: claude.Request | None = None
    prompt_version: str = ""


def _plan(prepared: Prepared) -> _Plan:
    """Chọn engine. Thẻ bấm, câu hỏi an toàn và hội thoại đỏ luôn đi theo luật cố định."""
    with SessionLocal() as db:
        conversation = db.get(Conversation, prepared.conversation_id)
        if conversation is None:
            raise AppError(ErrorCode.NOT_FOUND)
        plan = _Plan(state=dict(conversation.state))
        config = settings_store.get_group(db, "ai")
        model = conversation.model or config["model"]
        plan.notice = budget.why_basic(db, prepared.actor, model)
        fixed = (
            prepared.body.action
            or prepared.pending
            or prepared.cleared
            or prepared.level == TriageLevel.red
        )
        if plan.notice or fixed:
            return plan
        system = prompt.build(db.scalars(select(Department).order_by(Department.sort_order)).all())
        plan.prompt_version = prompt.version_of(system)
        plan.state.setdefault("effort", config["effort"])
        plan.request = claude.Request(
            model=model,
            effort=plan.state["effort"],
            system=system,
            history=_history(messages_of(db, conversation.id), plan.prompt_version),
            text=prepared.text,
            now=_now_text(clock.now(db), prepared.actor),
        )
    reserved = budget.reserve(prepared.actor, prepared.conversation_id, model)
    if reserved in ("budget", "user_limit"):
        plan.notice, plan.request = reserved, None
    else:
        plan.usage_id = reserved
    return plan


def _now_text(now: datetime, actor: Actor | None) -> str:
    local = clock.to_vn(now)
    who = "đã đăng nhập" if actor else "là khách chưa đăng nhập"
    return (
        f"Bây giờ là {local:%H:%M} {nlu.WEEKDAY_NAMES[local.weekday()]} ngày {local:%d/%m/%Y} "
        f"({local:%Y-%m-%d}), giờ Việt Nam. Người dùng {who}."
    )


def _history(messages: Sequence[Message], version: str) -> list[dict[str, Any]]:
    """Lượt Claude cùng phiên bản prompt gửi lại nguyên khối; lượt khác chỉ gửi phần chữ.

    Cách dựng một lượt cũ không bao giờ đổi trong cùng phiên bản nên lịch sử chỉ nối thêm.
    """
    out: list[dict[str, Any]] = []
    # Tin cuối là tin đang trả lời, do Request.text mang.
    for index, message in enumerate(messages[:-1]):
        if message.role == MessageRole.assistant:
            if _is_raw(message, version):
                out.extend(message.raw_content or [])
            elif message.content:
                out.append({"role": "assistant", "content": message.content})
        elif not _is_raw(messages[index + 1], version):
            out.append({"role": "user", "content": message.content})
    return out


def _is_raw(message: Message, version: str) -> bool:
    return (
        message.role == MessageRole.assistant
        and bool(message.raw_content)
        and message.payload.get("prompt_version") == version
        # Lượt bị cắt bởi flag_emergency còn tool chưa có kết quả, không gửi lại nguyên khối được.
        and not message.payload.get("emergency")
    )


def _save(
    prepared: Prepared,
    plan: _Plan,
    content: str,
    cards: Sequence[Any],
    sources: Sequence[SourceItem],
    emergency: EmergencyData | None,
    raw: list[Any] | None,
    level: TriageLevel,
) -> TriageLevel:
    """Lưu câu trả lời, trả mức cuối cùng của hội thoại.

    Thẻ giữ chỗ được lưu cả khi hội thoại đỏ: `release_chat_holds` tìm giờ cần nhả qua thẻ, còn
    `to_message` giấu thẻ đó khi đọc lại.
    """
    used_claude = raw is not None

    def work() -> TriageLevel:
        # Cùng thứ tự khóa với `_receive`. Tài khoản lấy từ hội thoại vì khách có thể vừa đăng nhập.
        account_id = db.scalar(
            select(Conversation.account_id).where(Conversation.id == prepared.conversation_id)
        )
        if account_id:
            booking.lock_account(db, account_id)
        conversation = db.get(
            Conversation, prepared.conversation_id, with_for_update=True, populate_existing=True
        )
        if conversation is None:
            return level  # người dùng xóa hội thoại trong lúc chờ
        now = clock.now(db)
        payload: dict[str, Any] = {
            "cards": [card.model_dump(mode="json") for card in cards],
            "sources": [item.model_dump(mode="json") for item in sources],
            "emergency": emergency.model_dump(mode="json") if emergency else None,
            "notice": plan.notice,
        }
        if used_claude:
            payload["prompt_version"] = plan.prompt_version
            conversation.model = plan.request.model
            conversation.prompt_version = plan.prompt_version
        db.add(
            Message(
                id=prepared.message_id,
                conversation_id=conversation.id,
                seq=_next_seq(db, conversation.id),
                role=MessageRole.assistant,
                content=content,
                payload=payload,
                raw_content=raw,
                engine=ChatEngine.claude if used_claude else ChatEngine.basic,
                stop_reason="emergency" if emergency else "end",
                created_at=now,
            )
        )
        if plan.state is not None:
            triage = {
                key: conversation.state[key] for key in _TRIAGE_KEYS if key in conversation.state
            }
            conversation.state = {**plan.state, **triage}
        conversation.engine = ChatEngine.claude if used_claude else ChatEngine.basic
        conversation.updated_at = now
        # Tin cấp cứu có thể tới trong lúc lượt này đang giữ chỗ: giờ vừa giữ cũng phải nhả.
        final = max(level, conversation.triage_level, key=_LEVELS.index)
        if final == TriageLevel.red:
            conversation.triage_level, conversation.triage_pending = final, False
            if conversation.account_id:
                db.flush()
                booking.release_chat_holds(db, conversation.id, conversation.account_id)
        return final

    with SessionLocal() as db:
        return booking.run_transaction(db, work)
