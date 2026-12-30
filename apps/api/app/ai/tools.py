# ruff: noqa: E501 (mẫu câu và lời thoại tiếng Việt, ngắt dòng làm khó đọc)
"""Tám tool dùng chung cho engine cơ bản và Claude (hợp đồng mục 9).

Không tool nào nhận mã người dùng: quyền lấy từ `ToolContext.actor`. Không có tool đặt, đổi
hay hủy lịch; `hold_slot` chỉ giữ chỗ tạm, người dùng tự bấm Xác nhận trên thẻ.
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date as Day
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession
from sqlalchemy.orm import joinedload

from app.ai import kb, prices, redflags, symptoms
from app.ai.privacy import redact_json
from app.core import clock, settings_store
from app.core.db import SessionLocal
from app.core.errors import AppError, ErrorCode
from app.core.security import Actor
from app.enums import AiUse, DayStatus, Gender, Relation, Session, SlotStatus, TriageLevel
from app.models import Conversation, Department, Doctor, Patient, ToolLog
from app.schemas.booking import AppointmentTab
from app.schemas.catalog import DoctorFilter, ServiceOut
from app.schemas.chat import (
    AppointmentsCard,
    BookingCard,
    DepartmentsCard,
    DepartmentSuggestion,
    DoctorsCard,
    HoldExistsCard,
    LoginCard,
    SlotsCard,
    SourceItem,
)
from app.schemas.common import DayOut, DeptBrief, DoctorBrief, SlotRef
from app.services import booking, catalog

logger = logging.getLogger("antam.ai")

MAX_DAYS = 4
MAX_DOCTORS = 4
PRICE_SOURCE = SourceItem(
    document_id="bang-gia", title="Bảng giá dịch vụ", heading="Giá tham khảo", notice=None,
    href="/bang-gia",
)  # fmt: skip


@dataclass(frozen=True)
class ToolContext:
    actor: Actor | None
    conversation_id: str
    message_id: str
    # Lời người dùng kể (đã che), điền sẵn vào ô "Lý do khám" của thẻ đặt lịch.
    reason: str | None = None
    relation: Relation | None = None


@dataclass
class ToolResult:
    # Phần model đọc và ghi nhật ký: không có tên người khám, số điện thoại.
    output: dict[str, Any]
    cards: list[Any] = field(default_factory=list)
    sources: list[SourceItem] = field(default_factory=list)
    error_code: str | None = None
    # Đối tượng gốc cho engine cơ bản dùng tiếp.
    data: Any = None

    @property
    def ok(self) -> bool:
        return self.error_code is None


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SuggestDepartments(_Input):
    symptoms: str = Field(min_length=1, max_length=1000)


class SearchKnowledge(_Input):
    query: str = Field(min_length=1, max_length=500)


class FindDoctors(_Input):
    department_id: str | None = Field(None, max_length=60)
    name: str | None = Field(None, max_length=100)
    date: Day | None = None
    session: Session | None = None
    gender: Gender | None = None


class GetServicePrice(_Input):
    query: str = Field(min_length=1, max_length=300)


class GetAvailableSlots(_Input):
    doctor_id: str = Field(max_length=60)
    date_from: Day | None = None
    date_to: Day | None = None


class HoldSlot(_Input):
    doctor_id: str = Field(max_length=60)
    starts_at: datetime


class GetMyAppointments(_Input):
    pass


class FlagEmergency(_Input):
    reason: str = Field(min_length=1, max_length=500)


# --- Từng tool ----------------------------------------------------------------


def _suggest_departments(context: ToolContext, body: SuggestDepartments) -> ToolResult:
    with SessionLocal() as db:
        departments = {item.id: item for item in db.scalars(select(Department))}
    found = symptoms.suggest(
        body.symptoms, {key: item.symptoms for key, item in departments.items()}
    )
    items = [
        DepartmentSuggestion(
            id=item.department_id,
            name=departments[item.department_id].name,
            location=departments[item.department_id].location,
            reason=_reason(item, body.symptoms),
        )
        for item in found
        if item.department_id in departments
    ]
    if not items:
        return ToolResult(
            {
                "departments": [],
                "note": "Chưa đủ thông tin để gợi ý khoa. Hỏi thêm triệu chứng, hoặc gợi ý khoa "
                "Nội tổng quát (id noi-tong-quat).",
            },
            data=[],
        )
    return ToolResult(
        {"departments": [item.model_dump(mode="json") for item in items]},
        cards=[DepartmentsCard(items=items)],
        data=list(zip(items, found, strict=False)),
    )


def _reason(item: symptoms.Suggestion, raw: str) -> str:
    if item.department_id == "nhi":
        return "Khoa khám cho trẻ dưới 16 tuổi"
    if item.matched:
        return "Thường tiếp nhận: " + ", ".join(item.matched[:3])
    return "Khoa bạn nhắc tới" if raw else ""


def _search_knowledge(context: ToolContext, body: SearchKnowledge) -> ToolResult:
    with SessionLocal() as db:
        result = kb.search(db, body.query)
        if not result.answered:
            return ToolResult(
                {
                    "answered": False,
                    "note": "Kho tri thức không có thông tin này. Nói rõ là chưa có thông tin và "
                    f"gợi ý gọi hotline {redflags.HOTLINE}.",
                },
                data=[],
            )
        # Chỉ lấy thêm đoạn gần ngang điểm với đoạn đầu, tránh kéo theo mục không liên quan.
        best = result.hits[0]
        hits = [
            hit
            for hit in result.hits[: 1 if best.semantic else 3]
            if hit is best or (hit.score >= best.score * 0.8 and hit.coverage >= best.coverage)
        ]
        items = []
        for hit in hits:
            source = kb.source_of(hit)
            content = kb.answer_text(db, hit, body.query)
            items.append(
                {
                    "title": source.title,
                    "heading": source.heading,
                    "notice": source.notice,
                    "href": source.href,
                    "content": content
                    or "Chỉ được dẫn link bài viết, không trích hay tóm tắt nội dung.",
                }
            )
    sources = list(
        {(item.document_id, item.heading): item for item in map(kb.source_of, hits)}.values()
    )
    return ToolResult(
        {"answered": True, "items": items},
        sources=sources,
        data=[
            (hit, item["content"], hit.chunk.ai_use == AiUse.link_only)
            for hit, item in zip(hits, items, strict=True)
        ],
    )


def _find_doctors(context: ToolContext, body: FindDoctors) -> ToolResult:
    with SessionLocal() as db:
        if body.department_id and db.get(Department, body.department_id) is None:
            raise AppError(
                ErrorCode.NOT_FOUND, "Không có khoa này. Dùng id do suggest_departments trả về."
            )
        filters = DoctorFilter(
            q=_bare_name(body.name),
            department_id=body.department_id,
            date=body.date,
            session=body.session,
            gender=[body.gender] if body.gender else [],
            page_size=MAX_DOCTORS,
        )
        page = catalog.search_doctors(db, filters)
    items = page.items
    output = [
        {
            "doctor_id": item.id,
            "name": item.display_name,
            "department": item.department.name,
            "department_id": item.department.id,
            "location": item.room,
            "years_experience": item.years_experience,
            "focus": item.focus,
            "fee": item.fee,
            "accepts_bhyt": item.accepts_bhyt,
            "rating": item.rating,
            "next_slots": [_iso(slot.starts_at) for slot in item.next_slots[:3]],
        }
        for item in items
    ]
    return ToolResult(
        {"doctors": output, "total": page.total},
        cards=[DoctorsCard(items=items)] if items else [],
        data=items,
    )


def _bare_name(name: str | None) -> str | None:
    if not name:
        return None
    kept = [word for word in name.replace(".", " ").split() if word.lower() not in _TITLES]
    return " ".join(kept) or None


_TITLES = {"bác", "sĩ", "sỹ", "bs", "ths", "ts", "pgs", "gs", "cki", "ckii", "bscki", "bsckii"}


def _get_service_price(context: ToolContext, body: GetServicePrice) -> ToolResult:
    with SessionLocal() as db:
        services = catalog.search_services(db, None)
    found, exact = prices.match(services, body.query)
    output: dict[str, Any] = {"exact": exact, "services": [_service(item) for item in found[:8]]}
    if not found:
        output["note"] = "Bảng giá không có dịch vụ này. Nói rõ là chưa có giá, gợi ý gọi hotline."
    elif not exact:
        output["note"] = "Không có đúng dịch vụ được hỏi; đây là các mục gần nhất."
    return ToolResult(output, sources=[PRICE_SOURCE] if found else [], data=(found[:8], exact))


def _service(item: ServiceOut) -> dict[str, Any]:
    return item.model_dump(mode="json", include={"name", "price", "price_from", "note", "bhyt"})


def _get_available_slots(context: ToolContext, body: GetAvailableSlots) -> ToolResult:
    with SessionLocal() as db:
        doctor = _doctor(db, body.doctor_id)
        today = clock.today(db)
        last = today + timedelta(days=settings_store.get(db, "booking.book_ahead_days"))
        first = max(body.date_from or today, today)
        until = min(body.date_to or last, last)
        days = booking.list_days(db, doctor.id, first, until) if first <= until else []
    free = [_only_free(day) for day in days if day.status == DayStatus.open and day.available_count]
    output: dict[str, Any] = {
        "doctor": doctor.display_name,
        "days": [
            {"date": str(day.date), "slots": [_iso(slot.starts_at) for slot in day.slots]}
            for day in free[:MAX_DAYS]
        ],
    }
    if not free:
        reasons = {day.note for day in days if day.note}
        output["note"] = "Không còn giờ trống trong khoảng này. " + "; ".join(sorted(reasons))
        if first > last:
            output["note"] = f"Chỉ mở đặt lịch tới {last:%d/%m/%Y}."
    return ToolResult(
        output,
        cards=[SlotsCard(doctor=doctor, days=free[:MAX_DAYS])] if free else [],
        data=(doctor, free, days),
    )


def _doctor(db: DbSession, doctor_id: str) -> DoctorBrief:
    doctor = db.scalar(
        select(Doctor)
        .options(joinedload(Doctor.department))
        .where(Doctor.id == doctor_id, Doctor.active)
    )
    if doctor is None:
        raise AppError(ErrorCode.NOT_FOUND, "Không có bác sĩ này. Dùng id do find_doctors trả về.")
    return DoctorBrief(
        id=doctor.id,
        display_name=doctor.display_name,
        title=doctor.title,
        photo_url=doctor.photo_url,
        room=doctor.room,
        fee=doctor.fee,
        department=DeptBrief.model_validate(doctor.department),
    )


def _only_free(day: DayOut) -> DayOut:
    free = [slot for slot in day.slots if slot.status == SlotStatus.available]
    return day.model_copy(update={"slots": free})


def _iso(value: datetime) -> str:
    return clock.to_vn(value).isoformat(timespec="minutes")


def hold(context: ToolContext, body: HoldSlot, *, replace_current: bool = False) -> ToolResult:
    """Giữ chỗ. Chỉ nút trên thẻ (do người dùng bấm) mới được truyền `replace_current`."""
    if body.starts_at.tzinfo is None:
        body = body.model_copy(update={"starts_at": body.starts_at.replace(tzinfo=clock.VN_TZ)})
    with SessionLocal() as db:
        conversation = db.get(Conversation, context.conversation_id)
        if conversation is None:
            raise AppError(ErrorCode.NOT_FOUND)
        if conversation.triage_level == TriageLevel.red:
            raise AppError(ErrorCode.CONVERSATION_LOCKED)
        if conversation.triage_pending:
            return ToolResult(
                {"error": "Phải chờ người dùng trả lời câu hỏi về dấu hiệu nguy hiểm trước."},
                error_code="TRIAGE_PENDING",
            )
        if not settings_store.get(db, "ai.allow_booking"):
            return ToolResult(
                {"error": "Đặt lịch qua trợ lý đang tắt. Hướng dẫn dùng trang Đặt lịch."},
                error_code="BOOKING_DISABLED",
            )
        doctor = _doctor(db, body.doctor_id)
    if context.actor is None:
        local = clock.to_vn(body.starts_at)
        return ToolResult(
            {"error": "Khách chưa đăng nhập. Đã hiện thẻ đăng nhập."},
            cards=[
                LoginCard(
                    message=f"Đăng nhập để giữ chỗ {local:%H:%M} ngày {local:%d/%m} với "
                    f"{doctor.display_name}."
                )
            ],
            error_code=ErrorCode.UNAUTHENTICATED.value,
            data=doctor,
        )
    try:
        with SessionLocal.begin() as db:
            held, _ = booking.create_hold(
                db, context.actor, doctor.id, body.starts_at, replace=replace_current
            )
    except AppError as error:
        if error.code != ErrorCode.HOLD_EXISTS:
            raise
        wanted = SlotRef(
            doctor_id=doctor.id,
            starts_at=body.starts_at,
            time=f"{clock.to_vn(body.starts_at):%H:%M}",
        )
        current = error.details["hold"]
        return ToolResult(
            {
                "error": "Người dùng đang giữ một giờ khác. Đã hiện thẻ để họ chọn giữ giờ nào.",
                "current": _iso(current.starts_at),
            },
            cards=[HoldExistsCard(hold=current, wanted=wanted)],
            error_code=error.code.value,
            data=current,
        )
    with SessionLocal() as db:
        patient_id = _patient_for(db, context)
    return ToolResult(
        {
            "held": True,
            "doctor": held.doctor.display_name,
            "starts_at": _iso(held.starts_at),
            "expires_at": _iso(held.expires_at),
            "note": "Mới giữ chỗ tạm, CHƯA đặt lịch. Người dùng phải bấm Xác nhận trên thẻ.",
        },
        cards=[BookingCard(hold=held, patient_id=patient_id, reason=context.reason)],
        data=held,
    )


def _patient_for(db: DbSession, context: ToolContext) -> str | None:
    """Hồ sơ khớp người được nhắc tới; không chắc thì để người dùng tự chọn trên thẻ."""
    patients = db.scalars(
        select(Patient)
        .where(Patient.account_id == context.actor.id, Patient.deleted_at.is_(None))
        .order_by(Patient.created_at)
    ).all()
    wanted = context.relation or Relation.self
    same = [item.id for item in patients if item.relation == wanted]
    if len(same) == 1:
        return same[0]
    return patients[0].id if len(patients) == 1 and context.relation is None else None


def _hold_slot(context: ToolContext, body: HoldSlot) -> ToolResult:
    return hold(context, body)


def _get_my_appointments(context: ToolContext, body: GetMyAppointments) -> ToolResult:
    if context.actor is None:
        return ToolResult(
            {"error": "Khách chưa đăng nhập. Đã hiện thẻ đăng nhập."},
            cards=[LoginCard(message="Đăng nhập để xem lịch hẹn của bạn.")],
            error_code=ErrorCode.UNAUTHENTICATED.value,
        )
    with SessionLocal() as db:
        page = booking.list_my_appointments(db, context.actor, AppointmentTab.upcoming, 1, 10)
    # Mã QR chỉ cần ở trang lịch hẹn, không đi qua hội thoại.
    items = [item.model_copy(update={"qr_token": None}) for item in page.items]
    return ToolResult(
        {
            "appointments": [
                {
                    "code": item.code,
                    "status": item.status.value,
                    "starts_at": _iso(item.starts_at),
                    "doctor": item.doctor.display_name,
                    "department": item.doctor.department.name,
                    "for": item.patient.relation.value,
                    "can_reschedule": item.can_reschedule,
                    "can_cancel": item.can_cancel,
                    "blocked_reason": item.blocked_reason,
                }
                for item in items
            ],
            "note": "Đổi hoặc hủy phải do người dùng tự làm ở trang Lịch hẹn.",
        },
        cards=[AppointmentsCard(items=items)] if items else [],
        data=items,
    )


def _flag_emergency(context: ToolContext, body: FlagEmergency) -> ToolResult:
    # Nơi gọi khóa hội thoại và gửi sự kiện `emergency`; tool chỉ ghi nhận.
    return ToolResult({"flagged": True}, data=body.reason)


@dataclass(frozen=True)
class Tool:
    model: type[_Input]
    run: Callable[[ToolContext, Any], ToolResult]
    status: str
    description: str


TOOLS: dict[str, Tool] = {
    "suggest_departments": Tool(
        SuggestDepartments,
        _suggest_departments,
        "Đang chọn chuyên khoa phù hợp",
        "Gợi ý chuyên khoa để đăng ký khám từ mô tả triệu chứng. Gọi khi người dùng kể triệu chứng "
        "hoặc hỏi nên khám khoa nào. Kết quả chỉ mang tính hành chính, không phải chẩn đoán. "
        "Giao diện tự hiện thẻ khoa.",
    ),
    "search_knowledge": Tool(
        SearchKnowledge,
        _search_knowledge,
        "Đang tra tài liệu của An Tâm",
        "Tìm quy định, chính sách, thủ tục, BHYT, giờ làm việc, địa chỉ, quy trình khám trong kho tri "
        "thức. Luôn gọi trước khi trả lời các câu hỏi này. Nếu answered là false thì không được đoán.",
    ),
    "find_doctors": Tool(
        FindDoctors,
        _find_doctors,
        "Đang tìm bác sĩ",
        "Tìm bác sĩ theo khoa, tên, ngày (YYYY-MM-DD), buổi hoặc giới tính. Trả tối đa 4 bác sĩ kèm giờ trống gần "
        "nhất. department_id lấy từ suggest_departments hoặc danh sách khoa trong hướng dẫn. "
        "Giao diện tự hiện thẻ bác sĩ.",
    ),
    "get_service_price": Tool(
        GetServicePrice,
        _get_service_price,
        "Đang tra bảng giá",
        "Tra giá dịch vụ, xét nghiệm, chụp chiếu trong bảng giá. Phí khám của từng bác sĩ lấy ở "
        "find_doctors.",
    ),
    "get_available_slots": Tool(
        GetAvailableSlots,
        _get_available_slots,
        "Đang tìm giờ trống",
        "Lấy giờ khám còn trống của một bác sĩ, tối đa 4 ngày có giờ. Bỏ trống ngày để lấy các ngày gần "
        "nhất. Giao diện tự hiện thẻ chọn giờ.",
    ),
    "hold_slot": Tool(
        HoldSlot,
        _hold_slot,
        "Đang giữ chỗ cho bạn",
        "Giữ chỗ tạm một giờ khám. Chỉ gọi khi người dùng đã nêu rõ cả bác sĩ, ngày và giờ, với "
        "starts_at đúng một giá trị do get_available_slots hoặc find_doctors trả về. Đây chưa phải là "
        "đặt lịch: người dùng phải tự bấm Xác nhận trên thẻ.",
    ),
    "get_my_appointments": Tool(
        GetMyAppointments,
        _get_my_appointments,
        "Đang xem lịch hẹn của bạn",
        "Xem các lịch hẹn sắp tới của chính người đang đăng nhập. Không đổi hay hủy được qua tool.",
    ),
    "flag_emergency": Tool(
        FlagEmergency,
        _flag_emergency,
        "Đang kiểm tra dấu hiệu nguy hiểm",
        "Gọi ngay, trước mọi tool khác, khi người dùng mô tả tình huống có thể nguy hiểm tính mạng "
        "đang xảy ra hoặc ý định tự hại mà hệ thống chưa nhận ra.",
    ),
}  # fmt: skip


def _schema(model: type[_Input]) -> dict[str, Any]:
    """JSON Schema dạng nghiêm ngặt: đủ `required`, trường tùy chọn nhận null, không ràng buộc phụ."""
    kinds = {
        str: {"type": "string"},
        Day: {"type": "string", "format": "date"},
        datetime: {"type": "string", "format": "date-time"},
    }
    properties: dict[str, Any] = {}
    for name, info in model.model_fields.items():
        optional = not info.is_required()
        kind = next(iter(getattr(info.annotation, "__args__", ())), info.annotation)
        if issubclass(kind, StrEnum):
            values = [item.value for item in kind]
            properties[name] = {"anyOf": [{"type": "string", "enum": values}, {"type": "null"}]}
            continue
        schema = dict(kinds[kind])
        properties[name] = {"anyOf": [schema, {"type": "null"}]} if optional else schema
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def definitions() -> list[dict[str, Any]]:
    """Danh sách tool gửi Claude, thứ tự cố định để bộ nhớ đệm prompt còn dùng được."""
    return [
        {
            "name": name,
            "description": tool.description,
            "strict": True,
            "input_schema": _schema(tool.model),
        }
        for name, tool in TOOLS.items()
    ]


# --- Chạy và ghi nhật ký --------------------------------------------------------


def run(
    context: ToolContext,
    name: str,
    arguments: dict[str, Any],
    *,
    replace_current: bool = False,
) -> ToolResult:
    """Chạy một tool, đổi mọi lỗi thành kết quả đọc được, ghi `tool_logs`."""
    started = time.perf_counter()
    try:
        tool = TOOLS[name]
        body = tool.model.model_validate(arguments)
        if name == "hold_slot":
            result = hold(context, body, replace_current=replace_current)
        else:
            result = tool.run(context, body)
    except KeyError:
        result = ToolResult({"error": f"Không có tool {name}."}, error_code="UNKNOWN_TOOL")
    except ValidationError as error:
        fields = ", ".join(str(item["loc"][0]) if item["loc"] else "?" for item in error.errors())
        result = ToolResult(
            {"error": f"Tham số không hợp lệ: {fields}."}, error_code="VALIDATION_ERROR"
        )
    except AppError as error:
        suggestions = error.details.get("suggestions") or []
        result = ToolResult(
            {
                "error": error.message,
                **(
                    {"nearby_slots": [_iso(slot.starts_at) for slot in suggestions]}
                    if suggestions
                    else {}
                ),
            },
            error_code=error.code.value,
            data=error,
        )
    except Exception:
        # Không ghi tham số: có thể chứa lời kể của người dùng.
        logger.exception("Tool %s lỗi", name)
        result = ToolResult(
            {"error": "Hệ thống đang gặp sự cố, chưa lấy được thông tin."}, error_code="INTERNAL"
        )
    _log(context, name, arguments, result, int((time.perf_counter() - started) * 1000))
    return result


def _log(
    context: ToolContext, name: str, arguments: dict[str, Any], result: ToolResult, latency: int
) -> None:
    with SessionLocal.begin() as db:
        if db.get(Conversation, context.conversation_id) is None:
            return  # người dùng vừa xóa hội thoại
        db.add(
            ToolLog(
                conversation_id=context.conversation_id,
                message_id=context.message_id,
                name=name,
                input=redact_json(_plain(arguments)),
                output=redact_json(result.output),
                ok=result.ok,
                error_code=result.error_code,
                latency_ms=latency,
                created_at=clock.now(db),
            )
        )


def _plain(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, datetime):
        return _iso(value)
    return value if isinstance(value, str | int | float | bool | None) else str(value)
