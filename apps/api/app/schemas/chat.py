"""Trợ lý AI phía người dùng và sự kiện SSE (hợp đồng mục 8.6 và 9)."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.core.emergency import EMERGENCY_NUMBERS
from app.enums import ChatEngine, MessageRole, TriageLevel
from app.schemas.base import Iso, RequestModel, ResponseModel
from app.schemas.booking import AppointmentOut, HoldOut
from app.schemas.common import DayOut, DoctorBrief, DoctorCard, SlotRef

FallbackReason = Literal["no_key", "no_consent", "budget", "user_limit"]


class ChatStatus(ResponseModel):
    engine: ChatEngine
    reason: FallbackReason | None
    needs_consent: bool
    guest_allowed: bool
    booking_allowed: bool
    suggestions: list[str]


class SelectSlotAction(RequestModel):
    type: Literal["select_slot"]
    doctor_id: str
    starts_at: Iso
    replace: bool = False


class TriageAnswerAction(RequestModel):
    type: Literal["triage_answer"]
    value: Literal["yes", "no"]


class SelectDepartmentAction(RequestModel):
    type: Literal["select_department"]
    department_id: str


class SelectDoctorAction(RequestModel):
    type: Literal["select_doctor"]
    doctor_id: str


ChatAction = Annotated[
    SelectSlotAction | TriageAnswerAction | SelectDepartmentAction | SelectDoctorAction,
    Field(discriminator="type"),
]


class ChatMessageIn(RequestModel):
    conversation_id: str | None
    client_message_id: Annotated[str, StringConstraints(pattern=r"^[0-9A-Za-z-]{8,64}$")]
    text: Annotated[str, StringConstraints(min_length=1, max_length=1000)]
    action: ChatAction | None = None


# --- Thẻ ---------------------------------------------------------------------


class DepartmentSuggestion(ResponseModel):
    id: str
    name: str
    location: str
    reason: str


class DepartmentsCard(ResponseModel):
    type: Literal["departments"] = "departments"
    items: list[DepartmentSuggestion]


class DoctorsCard(ResponseModel):
    type: Literal["doctors"] = "doctors"
    items: list[DoctorCard]


class SlotsCard(ResponseModel):
    """Tối đa 4 ngày, chỉ gồm ô còn trống."""

    type: Literal["slots"] = "slots"
    doctor: DoctorBrief
    days: list[DayOut]


class BookingCard(ResponseModel):
    type: Literal["booking"] = "booking"
    hold: HoldOut
    patient_id: str | None
    reason: str | None


class AppointmentsCard(ResponseModel):
    type: Literal["appointments"] = "appointments"
    items: list[AppointmentOut]


class TriageOption(ResponseModel):
    value: Literal["yes", "no"]
    label: str


class TriageCard(ResponseModel):
    type: Literal["triage"] = "triage"
    question: str
    options: list[TriageOption]


class LoginCard(ResponseModel):
    type: Literal["login"] = "login"
    message: str


class HoldExistsCard(ResponseModel):
    type: Literal["hold_exists"] = "hold_exists"
    hold: HoldOut
    wanted: SlotRef


Card = Annotated[
    DepartmentsCard
    | DoctorsCard
    | SlotsCard
    | BookingCard
    | AppointmentsCard
    | TriageCard
    | LoginCard
    | HoldExistsCard,
    Field(discriminator="type"),
]


class SourceItem(ResponseModel):
    document_id: str
    title: str
    heading: str
    notice: str | None
    href: str | None


class EmergencyData(ResponseModel):
    title: str
    message: str
    steps: list[str]
    hotline: str
    call: str
    # Mọi số gọi được, mỗi số một nút. Tin lưu trước khi có trường này vẫn đọc lại được.
    calls: list[str] = Field(default_factory=lambda: list(EMERGENCY_NUMBERS))


# --- Hội thoại ---------------------------------------------------------------


class ChatMessage(ResponseModel):
    id: str
    role: MessageRole
    content: str
    created_at: Iso
    engine: ChatEngine | None
    sources: list[SourceItem]
    cards: list[Card]
    emergency: EmergencyData | None


class ConversationBrief(ResponseModel):
    id: str
    title: str
    triage_level: TriageLevel
    updated_at: Iso


class ConversationList(ResponseModel):
    items: list[ConversationBrief]


class ConversationDetail(ResponseModel):
    id: str
    title: str
    triage_level: TriageLevel
    triage_pending: bool
    locked: bool
    messages: list[ChatMessage]


class TriageCheckIn(RequestModel):
    text: Annotated[str, StringConstraints(max_length=500)]


class TriageCheckOut(ResponseModel):
    level: TriageLevel
    message: str | None


class TriageResult(TriageCheckOut):
    """Kết quả nội bộ của redflags.check; `matched` không trả cho người dùng."""

    matched: list[str]


# --- Sự kiện SSE -------------------------------------------------------------


class MetaData(ResponseModel):
    conversation_id: str
    message_id: str
    title: str
    engine: ChatEngine
    notice: FallbackReason | Literal["claude_error"] | None


class StatusData(ResponseModel):
    tool: str | None
    text: str


class DeltaData(ResponseModel):
    text: str


class SourcesData(ResponseModel):
    items: list[SourceItem]


class ErrorData(ResponseModel):
    code: str
    message: str


class DoneData(ResponseModel):
    message_id: str
    stop_reason: Literal["end", "emergency", "error", "limit"]
    triage_level: TriageLevel
    locked: bool


class MetaEvent(ResponseModel):
    event: Literal["meta"] = "meta"
    data: MetaData


class StatusEvent(ResponseModel):
    event: Literal["status"] = "status"
    data: StatusData


class DeltaEvent(ResponseModel):
    event: Literal["delta"] = "delta"
    data: DeltaData


class SourcesEvent(ResponseModel):
    event: Literal["sources"] = "sources"
    data: SourcesData


class CardEvent(ResponseModel):
    event: Literal["card"] = "card"
    data: Card


class EmergencyEvent(ResponseModel):
    event: Literal["emergency"] = "emergency"
    data: EmergencyData


class ErrorEvent(ResponseModel):
    event: Literal["error"] = "error"
    data: ErrorData


class DoneEvent(ResponseModel):
    event: Literal["done"] = "done"
    data: DoneData


ChatEvent = Annotated[
    MetaEvent
    | StatusEvent
    | DeltaEvent
    | SourcesEvent
    | CardEvent
    | EmergencyEvent
    | ErrorEvent
    | DoneEvent,
    Field(discriminator="event"),
]


class ChatStream(ResponseModel):
    """Chỉ để openapi.json có kiểu sự kiện cho web; thân thật là text/event-stream."""

    events: list[ChatEvent]
