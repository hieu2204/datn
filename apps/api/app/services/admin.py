"""Quản trị: tổng quan, cài đặt, bác sĩ, ca, ngày nghỉ, ngày lễ, hộp thư đi."""

import re
from collections.abc import Collection, Sequence
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.sql.elements import ColumnElement

from app.core import audit, clock, settings_store
from app.core.config import settings as env
from app.core.errors import AppError, ErrorCode
from app.core.masking import mask_phone
from app.core.security import Actor
from app.core.text import fold
from app.enums import (
    AppointmentStatus,
    Channel,
    LeaveSession,
    OutboxStatus,
    PaymentMethod,
    PaymentStatus,
)
from app.models import (
    AiUsage,
    Appointment,
    Conversation,
    Department,
    Doctor,
    DoctorLeave,
    DoctorShift,
    Holiday,
    KbChunk,
    KbDocument,
    Outbox,
    Payment,
    Service,
    Setting,
    ToolLog,
    new_id,
)
from app.schemas.admin import (
    AdminDoctor,
    AdminDoctorPage,
    AdminService,
    AdminServiceList,
    AiSettings,
    BookingSettings,
    DepartmentCreate,
    DepartmentUpdate,
    DoctorCreate,
    DoctorUpdate,
    EmailSettings,
    HolidayCreated,
    HolidayIn,
    HolidayList,
    HolidayOut,
    LeaveCreate,
    OutboxItem,
    OutboxPage,
    OverviewAi,
    OverviewAppointments,
    OverviewDay,
    OverviewKb,
    OverviewOut,
    RecentTool,
    RevenueDay,
    RevenueOut,
    ServiceCreate,
    ServiceUpdate,
    SettingsOut,
    SettingsUpdate,
    ShiftsUpdate,
    VoidedReceipt,
)
from app.schemas.base import PageParams
from app.schemas.catalog import DepartmentOut
from app.schemas.common import AffectedAppointment, DoctorBrief, LeaveOut
from app.schemas.common import Shift as ShiftItem
from app.services import booking
from app.services.booking import day_bounds
from app.services.catalog import count_rows, invalid, matches_words
from app.services.patients import contact_phones

MODEL_OPTIONS = ["claude-opus-5-6", "claude-opus-5-5", "claude-sonnet-5-6", "claude-haiku-5-5"]
RECENT_TOOLS = 10
# Có thể là email riêng của một người: nhật ký chỉ ghi là đã đổi.
PERSONAL_SETTINGS = {"email.reply_to"}
DOCTOR_FIELDS_LOGGED = {
    "name", "title", "department_id", "position", "focus", "room", "fee", "accepts_bhyt", "active",
}  # fmt: skip
# Đổi một trong các cột này thì ô tìm bác sĩ phải ghép lại.
DOCTOR_SEARCH_FIELDS = {"name", "title", "department_id", "position", "focus"}
# Đầu ghi chú do payments.void_cash viết khi hủy phiếu đã thu.
VOID_NOTE = "Hủy phiếu đã thu: "
# Lịch chưa khám xong; đổi ca hay thêm ngày nghỉ phải báo cho những người này.
WAITING = (AppointmentStatus.confirmed, AppointmentStatus.checked_in)


# --- Cài đặt -----------------------------------------------------------------


def month_cost_usd(db: Session) -> float:
    """Chi phí AI từ đầu tháng này, theo giờ thật và lịch Việt Nam."""
    first = clock.to_vn(clock.real_now()).date().replace(day=1)
    total = db.scalar(
        select(func.sum(AiUsage.cost_usd)).where(AiUsage.created_at >= day_bounds(first)[0])
    )
    return float(total or 0)


def get_settings(db: Session) -> SettingsOut:
    since = clock.now(db) - timedelta(days=7)
    mails = dict(
        db.execute(
            select(Outbox.status, func.count())
            .where(Outbox.created_at >= since)
            .group_by(Outbox.status)
        ).all()
    )
    return SettingsOut(
        booking=BookingSettings(**settings_store.get_group(db, "booking")),
        ai=AiSettings(
            **settings_store.get_group(db, "ai"),
            has_api_key=bool(env.anthropic_api_key.get_secret_value()),
            month_cost_usd=month_cost_usd(db),
            model_options=MODEL_OPTIONS,
        ),
        email=EmailSettings(
            **settings_store.get_group(db, "email"),
            sent_7d=mails.get(OutboxStatus.sent, 0),
            failed_7d=mails.get(OutboxStatus.failed, 0),
        ),
        updated_at=db.scalar(select(func.max(Setting.updated_at))),
    )


def update_settings(db: Session, actor: Actor, body: SettingsUpdate) -> SettingsOut:
    changes = {
        f"{group}.{name}": value
        for group, fields in body.model_dump(mode="json", exclude_unset=True).items()
        for name, value in fields.items()
    }
    if changes.get("ai.model", MODEL_OPTIONS[0]) not in MODEL_OPTIONS:
        raise invalid("ai.model", "Model này không nằm trong danh sách cho phép")
    for key, value in changes.items():
        # Đọc trước khi ghi để nhật ký có giá trị cũ.
        detail = audit.changes({key: settings_store.get(db, key)}, {key: value})
        settings_store.set_value(db, key, value, actor.id)
        if detail:
            shown = None if key in PERSONAL_SETTINGS else detail
            audit.log(db, actor, "settings.update", "setting", key, shown)
    return get_settings(db)


# --- Tổng quan ---------------------------------------------------------------


def _closed_days(db: Session, first: date, last: date) -> set[date]:
    """Ngày lễ và ngày trong tuần không bác sĩ nào có ca."""
    working = set(
        db.scalars(
            select(DoctorShift.weekday)
            .join(Doctor, Doctor.id == DoctorShift.doctor_id)
            .where(Doctor.active)
            .distinct()
        )
    )
    closed = set(db.scalars(select(Holiday.date).where(Holiday.date.between(first, last))))
    days = (first + timedelta(days=index) for index in range((last - first).days + 1))
    return closed | {day for day in days if day.isoweekday() not in working}


def _ai_overview(db: Session, start: datetime, end: datetime) -> OverviewAi:
    in_range = ToolLog.created_at.between(start, end)
    calls, errors, latency, unanswered = db.execute(
        select(
            func.count(),
            func.count().filter(ToolLog.ok.is_(False)),
            func.avg(ToolLog.latency_ms),
            func.count().filter(
                ToolLog.name == "search_knowledge",
                ToolLog.output["answered"].as_boolean().is_(False),
            ),
        ).where(in_range)
    ).one()
    conversations = db.scalar(
        select(func.count())
        .select_from(Conversation)
        .where(Conversation.created_at.between(start, end))
    )
    return OverviewAi(
        conversations=conversations or 0,
        tool_calls=calls,
        tool_errors=errors,
        avg_latency_ms=round(float(latency or 0), 1),
        unanswered=unanswered,
        cost_usd=month_cost_usd(db),
        monthly_budget_usd=settings_store.get(db, "ai.monthly_budget_usd"),
    )


def get_overview(db: Session, days: int) -> OverviewOut:
    """Đếm theo ngày khám, không tính lịch đã hủy. Chi phí AI tính từ đầu tháng để so ngân sách."""
    last = clock.today(db)
    first = last - timedelta(days=days - 1)
    start, end = day_bounds(first)[0], day_bounds(last)[1]
    visit_day = func.date(func.timezone(clock.VN_TZ.key, Appointment.starts_at))
    by_day: dict[date, dict[Channel, int]] = {}
    no_shows = 0
    rows = db.execute(
        select(visit_day, Appointment.channel, Appointment.status, func.count())
        .where(
            Appointment.starts_at >= start,
            Appointment.starts_at < end,
            Appointment.status != AppointmentStatus.cancelled,
        )
        .group_by(visit_day, Appointment.channel, Appointment.status)
    )
    for day, channel, status, count in rows:
        channels = by_day.setdefault(day, {})
        channels[channel] = channels.get(channel, 0) + count
        no_shows += count if status == AppointmentStatus.no_show else 0
    closed = _closed_days(db, first, last)
    chart = [
        OverviewDay(
            date=day,
            **{channel.value: by_day.get(day, {}).get(channel, 0) for channel in Channel},
            closed=day in closed,
        )
        for day in (first + timedelta(days=index) for index in range(days))
    ]
    chunks = dict(
        db.execute(select(KbChunk.document_id, func.count()).group_by(KbChunk.document_id)).all()
    )
    return OverviewOut(
        from_date=first,
        to_date=last,
        appointments=OverviewAppointments(
            total=sum(day.web + day.ai_chat + day.counter for day in chart),
            ai_chat=sum(day.ai_chat for day in chart),
            no_show=no_shows,
        ),
        by_day=chart,
        ai=_ai_overview(db, start, end),
        recent_tools=[
            RecentTool(
                at=log.created_at,
                name=log.name,
                ok=log.ok,
                error_code=log.error_code,
                latency_ms=log.latency_ms,
            )
            for log in db.scalars(
                select(ToolLog).order_by(ToolLog.created_at.desc()).limit(RECENT_TOOLS)
            )
        ],
        kb=[
            OverviewKb(
                id=item.id,
                title=item.title,
                chunk_count=chunks.get(item.id, 0),
                status=item.status,
                ai_use=item.ai_use,
            )
            for item in db.scalars(select(KbDocument).order_by(KbDocument.kind, KbDocument.id))
        ],
    )


# --- Khoa, bác sĩ mới --------------------------------------------------------


def _new_id(db: Session, model: type[Department] | type[Doctor], name: str) -> str:
    """Mã đọc được từ tên (bỏ dấu, nối gạch); trùng thì thêm số."""
    base = re.sub(r"[^a-z0-9]+", "-", fold(name)).strip("-")[:40] or "moi"
    candidate, number = base, 1
    while db.get(model, candidate) is not None:
        number += 1
        candidate = f"{base}-{number}"
    return candidate


def _check_department_name(db: Session, name: str, ignore: str | None = None) -> None:
    for item in db.scalars(select(Department)):
        if item.id != ignore and fold(item.name) == fold(name):
            raise invalid("name", "Tên khoa này đã có")


def _department_search(department: Department) -> str:
    words = ("khoa", department.name, department.description, *department.symptoms)
    return fold(" ".join(words))


def _doctor_search(doctor: Doctor, department_name: str) -> str:
    words = ("bác sĩ", doctor.display_name, doctor.position, "khoa", department_name, *doctor.focus)
    return fold(" ".join(words))


def _department_out(db: Session, department: Department) -> DepartmentOut:
    count = db.scalar(
        select(func.count())
        .select_from(Doctor)
        .where(Doctor.department_id == department.id, Doctor.active)
    )
    return DepartmentOut(
        id=department.id,
        name=department.name,
        short_name=department.short_name,
        group=department.group_name,
        location=department.location,
        description=department.description,
        symptoms=department.symptoms,
        doctor_count=count or 0,
    )


def create_department(db: Session, actor: Actor, body: DepartmentCreate) -> DepartmentOut:
    _check_department_name(db, body.name)
    last = db.scalar(select(func.max(Department.sort_order))) or 0
    values = body.model_dump()
    values["group_name"] = values.pop("group")
    department = Department(
        id=_new_id(db, Department, body.name), sort_order=last + 1, search_text="", **values
    )
    department.search_text = _department_search(department)
    db.add(department)
    db.flush()
    detail = audit.changes({}, body.model_dump(mode="json"))
    audit.log(db, actor, "department.create", "department", department.id, detail)
    return _department_out(db, department)


def update_department(
    db: Session, actor: Actor, department_id: str, body: DepartmentUpdate
) -> DepartmentOut:
    department = db.get(Department, department_id, with_for_update=True)
    if department is None:
        raise AppError(ErrorCode.NOT_FOUND)
    values = body.model_dump(exclude_unset=True)
    if "name" in values:
        _check_department_name(db, values["name"], department_id)
    if "group" in values:
        values["group_name"] = values.pop("group")
    detail = audit.changes({name: getattr(department, name) for name in values}, values)
    for name, value in values.items():
        setattr(department, name, value)
    department.search_text = _department_search(department)
    if "name" in values:
        # Ô tìm bác sĩ có ghép tên khoa.
        for doctor in db.scalars(select(Doctor).where(Doctor.department_id == department_id)):
            doctor.search_text = _doctor_search(doctor, department.name)
    audit.log(db, actor, "department.update", "department", department_id, detail)
    db.flush()
    return _department_out(db, department)


def create_doctor(db: Session, actor: Actor, body: DoctorCreate) -> AdminDoctor:
    """Bác sĩ mới chưa có ca nên chưa ai đặt được; quản trị viên xếp ca sau."""
    department = db.get(Department, body.department_id)
    if department is None:
        raise invalid("department_id", "Không có khoa này")
    display_name = f"{body.title} {body.name}"
    doctor = Doctor(
        id=_new_id(db, Doctor, body.name),
        display_name=display_name,
        photo_url=None,
        career=[],
        education=[],
        rating=0,
        rating_sum=0,
        review_count=0,
        rating_distribution=dict.fromkeys("54321", 0),
        active=True,
        search_text="",
        **body.model_dump(),
    )
    doctor.search_text = _doctor_search(doctor, department.name)
    db.add(doctor)
    db.flush()
    detail = audit.changes({}, {"display_name": display_name, "department_id": department.id})
    audit.log(db, actor, "doctor.create", "doctor", doctor.id, detail)
    return _admin_doctors(db, [doctor])[0]


# --- Bác sĩ, ca, ngày nghỉ ---------------------------------------------------


def _admin_doctors(db: Session, doctors: Sequence[Doctor]) -> list[AdminDoctor]:
    ids = [doctor.id for doctor in doctors]
    shifts: dict[str, list[ShiftItem]] = {doctor_id: [] for doctor_id in ids}
    for shift in db.scalars(
        select(DoctorShift)
        .where(DoctorShift.doctor_id.in_(ids))
        .order_by(DoctorShift.weekday, DoctorShift.session.desc())
    ):
        shifts[shift.doctor_id].append(ShiftItem(weekday=shift.weekday, session=shift.session))
    leaves: dict[str, list[LeaveOut]] = {doctor_id: [] for doctor_id in ids}
    for leave in db.scalars(
        select(DoctorLeave)
        .where(DoctorLeave.doctor_id.in_(ids), DoctorLeave.date >= clock.today(db))
        .order_by(DoctorLeave.date, DoctorLeave.session)
    ):
        leaves[leave.doctor_id].append(LeaveOut.model_validate(leave))
    return [
        AdminDoctor(
            **DoctorBrief.model_validate(doctor).model_dump(),
            name=doctor.name,
            position=doctor.position,
            focus=doctor.focus,
            bio=doctor.bio,
            active=doctor.active,
            accepts_bhyt=doctor.accepts_bhyt,
            shifts=shifts[doctor.id],
            upcoming_leaves=leaves[doctor.id],
        )
        for doctor in doctors
    ]


def list_doctors(
    db: Session, q: str | None, department_id: str | None, paging: PageParams
) -> AdminDoctorPage:
    statement = select(Doctor).where(*matches_words(Doctor.search_text, q))
    if department_id:
        statement = statement.where(Doctor.department_id == department_id)
    doctors = db.scalars(
        statement.options(joinedload(Doctor.department))
        .order_by(Doctor.department_id, Doctor.name, Doctor.id)
        .offset(paging.offset)
        .limit(paging.page_size)
    ).all()
    return AdminDoctorPage(
        items=_admin_doctors(db, doctors),
        total=count_rows(db, statement),
        page=paging.page,
        page_size=paging.page_size,
    )


def _lock_doctor(db: Session, doctor_id: str) -> Doctor:
    """Gọi sau `booking.lock_owners` nếu có thể đổi dấu lịch hẹn: tài khoản khóa trước bác sĩ.

    Khóa FOR UPDATE: đặt lịch giữ khóa FOR SHARE nên không lịch nào lọt vào giữa chừng."""
    doctor = db.scalar(select(Doctor).where(Doctor.id == doctor_id).with_for_update())
    if doctor is None:
        raise AppError(ErrorCode.NOT_FOUND)
    return doctor


def update_doctor(db: Session, actor: Actor, doctor_id: str, body: DoctorUpdate) -> AdminDoctor:
    his = Appointment.doctor_id == doctor_id
    if body.active is not None:
        booking.lock_owners(db, his)
    doctor = _lock_doctor(db, doctor_id)
    was_active = doctor.active
    if body.active is False and was_active:
        _reject_conflict(_affected(db, _waiting_appointments(db, his)), body.force)
    values = body.model_dump(exclude_unset=True, exclude={"force"})
    department = None
    if "department_id" in values:
        department = db.get(Department, values["department_id"])
        if department is None:
            raise invalid("department_id", "Không có khoa này")
    if values.keys() & {"name", "title"}:
        title, name = values.get("title", doctor.title), values.get("name", doctor.name)
        values["display_name"] = f"{title} {name}"
    logged = values.keys() & DOCTOR_FIELDS_LOGGED
    detail = audit.changes(
        {name: getattr(doctor, name) for name in logged}, {name: values[name] for name in logged}
    )
    for name, value in values.items():
        setattr(doctor, name, value)
    # Lịch đã đặt giữ nguyên giờ, phí và khoa đã ghi trên lịch; chỉ hồ sơ bác sĩ đổi.
    if department is not None:
        doctor.department = department
    if values.keys() & DOCTOR_SEARCH_FIELDS:
        doctor.search_text = _doctor_search(doctor, doctor.department.name)
    audit.log(db, actor, "doctor.update", "doctor", doctor_id, detail)
    db.flush()
    if doctor.active != was_active:
        change = booking.unmark_resolved if doctor.active else booking.mark_affected
        change(db, clock.now(db), his)
    return _admin_doctors(db, [doctor])[0]


def set_doctor_photo(
    db: Session, actor: Actor, doctor_id: str, url: str
) -> tuple[AdminDoctor, str | None]:
    """Trả thêm ảnh cũ để xóa tệp sau khi giao dịch đã lưu."""
    doctor = _lock_doctor(db, doctor_id)
    old, doctor.photo_url = doctor.photo_url, url
    audit.log(db, actor, "doctor.photo", "doctor", doctor_id, {})
    db.flush()
    return _admin_doctors(db, [doctor])[0], old


def _waiting_appointments(db: Session, *conditions: Any) -> list[Appointment]:
    # Kể cả người đang trễ mà chưa bị tính vắng mặt, giống phạm vi đặt dấu.
    since = clock.now(db) - booking.no_show_wait(db)
    return list(
        db.scalars(
            select(Appointment)
            .options(joinedload(Appointment.patient))
            .where(Appointment.status.in_(WAITING), Appointment.starts_at > since, *conditions)
            .order_by(Appointment.starts_at)
        )
    )


def _affected(db: Session, appointments: Sequence[Appointment]) -> list[AffectedAppointment]:
    phones = contact_phones(db, (item.patient for item in appointments))
    return [
        AffectedAppointment(
            code=item.code,
            starts_at=item.starts_at,
            patient_name=item.patient.full_name,
            phone_masked=mask_phone(phones[item.patient_id]),
        )
        for item in appointments
    ]


def _reject_conflict(affected: Collection[AffectedAppointment], force: bool) -> None:
    if affected and not force:
        raise AppError(ErrorCode.LEAVE_CONFLICT, details={"appointments": list(affected)})


def update_shifts(db: Session, actor: Actor, doctor_id: str, body: ShiftsUpdate) -> AdminDoctor:
    his = Appointment.doctor_id == doctor_id
    booking.lock_owners(db, his)
    doctor = _lock_doctor(db, doctor_id)
    wanted = {(shift.weekday, shift.session) for shift in body.shifts}
    current = {
        (shift.weekday, shift.session): shift
        for shift in db.scalars(select(DoctorShift).where(DoctorShift.doctor_id == doctor_id))
    }
    removed = current.keys() - wanted
    in_removed = [
        item
        for item in (_waiting_appointments(db, his) if removed else [])
        if (clock.to_vn(item.starts_at).isoweekday(), booking.session_of(item.starts_at)) in removed
    ]
    _reject_conflict(_affected(db, in_removed), body.force)
    for key in removed:
        db.delete(current[key])
    db.add_all(
        DoctorShift(id=new_id(), doctor_id=doctor_id, weekday=weekday, session=session)
        for weekday, session in wanted - current.keys()
    )
    audit.log(db, actor, "doctor.shifts", "doctor", doctor_id)
    db.flush()
    now = clock.now(db)
    booking.mark_affected(db, now, Appointment.id.in_([item.id for item in in_removed]))
    booking.unmark_resolved(db, now, his)
    return _admin_doctors(db, [doctor])[0]


def leave_affects(
    db: Session, doctor_id: str, day: date, session: LeaveSession
) -> list[AffectedAppointment]:
    if db.get(Doctor, doctor_id) is None:
        raise AppError(ErrorCode.NOT_FOUND)
    waiting = _waiting_appointments(db, *_visits_on(day, doctor_id))
    return _affected(
        db,
        [
            item
            for item in waiting
            if session == LeaveSession.full
            or booking.session_of(item.starts_at).value == session.value
        ],
    )


def _visits_on(day: date, doctor_id: str | None = None) -> list[ColumnElement[bool]]:
    start, end = day_bounds(day)
    conditions = [Appointment.starts_at >= start, Appointment.starts_at < end]
    return [*conditions, Appointment.doctor_id == doctor_id] if doctor_id else conditions


def create_leave(db: Session, actor: Actor, doctor_id: str, body: LeaveCreate) -> LeaveOut:
    visits = _visits_on(body.date, doctor_id)
    booking.lock_owners(db, *visits)
    _lock_doctor(db, doctor_id)
    if body.date < clock.today(db):
        raise invalid("date", "Không thêm được ngày nghỉ trong quá khứ")
    existing = db.scalars(
        select(DoctorLeave.session).where(
            DoctorLeave.doctor_id == doctor_id, DoctorLeave.date == body.date
        )
    ).all()
    if body.session in existing or LeaveSession.full in existing:
        raise invalid("date", "Bác sĩ đã có ngày nghỉ trùng thời gian này")
    _reject_conflict(leave_affects(db, doctor_id, body.date, body.session), body.force)
    leave = DoctorLeave(
        id=new_id(),
        doctor_id=doctor_id,
        date=body.date,
        session=body.session,
        reason=body.reason,
        created_by=actor.id,
        created_at=clock.now(db),
    )
    db.add(leave)
    audit.log(db, actor, "doctor.leave_create", "doctor", doctor_id)
    db.flush()
    booking.mark_affected(db, clock.now(db), *visits)
    return LeaveOut.model_validate(leave)


def delete_leave(db: Session, actor: Actor, doctor_id: str, leave_id: str) -> None:
    mine = DoctorLeave.id == leave_id, DoctorLeave.doctor_id == doctor_id
    day = db.scalar(select(DoctorLeave.date).where(*mine))
    if day is None:
        raise AppError(ErrorCode.NOT_FOUND)
    visits = _visits_on(day, doctor_id)
    booking.lock_owners(db, *visits)
    _lock_doctor(db, doctor_id)
    if db.scalar(delete(DoctorLeave).where(*mine).returning(DoctorLeave.id)) is None:
        raise AppError(ErrorCode.NOT_FOUND)  # Vừa bị xóa ở nơi khác.
    audit.log(db, actor, "doctor.leave_delete", "doctor", doctor_id)
    booking.unmark_resolved(db, clock.now(db), *visits)


# --- Bảng giá dịch vụ --------------------------------------------------------


def list_services(db: Session) -> AdminServiceList:
    rows = db.scalars(select(Service).order_by(Service.sort_order, Service.code))
    return AdminServiceList(items=[AdminService.model_validate(row) for row in rows])


def create_service(db: Session, actor: Actor, body: ServiceCreate) -> AdminService:
    """Dịch vụ mới đứng cuối nhóm của nó, hoặc cuối bảng nếu là nhóm mới."""
    last = db.scalar(
        select(func.max(Service.sort_order)).where(Service.group_name == body.group_name)
    )
    if last is None:
        last = db.scalar(select(func.max(Service.sort_order))) or 0
    db.execute(
        update(Service).where(Service.sort_order > last).values(sort_order=Service.sort_order + 1)
    )
    added = db.scalar(
        insert(Service)
        .values(**body.model_dump(), sort_order=last + 1)
        .on_conflict_do_nothing()
        .returning(Service.code)
    )
    if added is None:
        raise invalid("code", "Mã dịch vụ này đã có")
    detail = audit.changes({}, body.model_dump(mode="json", exclude={"code"}))
    audit.log(db, actor, "service.create", "service", body.code, detail)
    return AdminService.model_validate(db.get_one(Service, body.code))


def update_service(db: Session, actor: Actor, code: str, body: ServiceUpdate) -> AdminService:
    service = db.get(Service, code, with_for_update=True)
    if service is None:
        raise AppError(ErrorCode.NOT_FOUND)
    values = body.model_dump(exclude_unset=True)
    detail = audit.changes({name: getattr(service, name) for name in values}, values)
    for name, value in values.items():
        setattr(service, name, value)
    audit.log(db, actor, "service.update", "service", code, detail)
    db.flush()
    return AdminService.model_validate(service)


def delete_service(db: Session, actor: Actor, code: str) -> None:
    service = db.get(Service, code, with_for_update=True)
    if service is None:
        raise AppError(ErrorCode.NOT_FOUND)
    detail = audit.changes({"name": service.name, "price": service.price}, {})
    db.delete(service)
    audit.log(db, actor, "service.delete", "service", code, detail)


# --- Ngày lễ, hộp thư đi -----------------------------------------------------


def list_holidays(db: Session) -> HolidayList:
    rows = db.scalars(select(Holiday).order_by(Holiday.date))
    return HolidayList(items=[HolidayOut.model_validate(row) for row in rows])


def _lock_all_doctors(db: Session) -> None:
    # Ngày lễ áp cho mọi bác sĩ: chờ các lượt đặt đang dở để không lịch nào lọt qua lúc đặt dấu.
    db.execute(select(Doctor.id).order_by(Doctor.id).with_for_update())


def create_holiday(db: Session, actor: Actor, body: HolidayIn) -> HolidayCreated:
    """Không tự hủy lịch đã đặt mà đặt dấu cần xử lý; `affected_count` là số lịch như vậy."""
    visits = _visits_on(body.date)
    booking.lock_owners(db, *visits)
    _lock_all_doctors(db)
    added = db.scalar(
        insert(Holiday)
        .values(date=body.date, name=body.name)
        .on_conflict_do_nothing()
        .returning(Holiday.date)
    )
    if added is None:
        raise invalid("date", "Ngày này đã có trong danh sách nghỉ lễ")
    audit.log(db, actor, "holiday.create", "holiday", body.date.isoformat())
    db.flush()
    affected = _waiting_appointments(db, *visits)
    booking.mark_affected(db, clock.now(db), *visits)
    return HolidayCreated(date=body.date, name=body.name, affected_count=len(affected))


def delete_holiday(db: Session, actor: Actor, day: date) -> None:
    visits = _visits_on(day)
    booking.lock_owners(db, *visits)
    _lock_all_doctors(db)
    if db.scalar(delete(Holiday).where(Holiday.date == day).returning(Holiday.date)) is None:
        raise AppError(ErrorCode.NOT_FOUND)
    audit.log(db, actor, "holiday.delete", "holiday", day.isoformat())
    booking.unmark_resolved(db, clock.now(db), *visits)


def list_outbox(db: Session, paging: PageParams) -> OutboxPage:
    # Chỉ đọc các cột được phép trả; nội dung thư OTP không rời CSDL.
    columns = [getattr(Outbox, name) for name in OutboxItem.model_fields]
    statement = select(*columns)
    rows = db.execute(
        statement.order_by(Outbox.created_at.desc(), Outbox.id)
        .offset(paging.offset)
        .limit(paging.page_size)
    )
    return OutboxPage(
        items=[OutboxItem.model_validate(row) for row in rows],
        total=count_rows(db, statement),
        page=paging.page,
        page_size=paging.page_size,
    )


def get_revenue(db: Session, days: int) -> RevenueOut:
    """Tiền đã thu theo ngày thu (giờ Việt Nam), lấy số ghi trên phiếu."""
    last = clock.today(db)
    first = last - timedelta(days=days - 1)
    start, end = day_bounds(first)[0], day_bounds(last)[1]
    paid_day = func.date(func.timezone(clock.VN_TZ.key, Payment.paid_at))
    sums: dict[tuple[date, PaymentMethod], int] = {}
    receipts = 0
    rows = db.execute(
        select(paid_day, Payment.method, func.sum(Payment.amount), func.count())
        .where(
            Payment.status == PaymentStatus.paid, Payment.paid_at >= start, Payment.paid_at < end
        )
        .group_by(paid_day, Payment.method)
    )
    for day, method, amount, count in rows:
        sums[day, method] = amount
        receipts += count
    paid = select(Payment.appointment_id).where(Payment.status == PaymentStatus.paid)
    unpaid = db.scalar(
        select(func.count()).where(
            Appointment.status == AppointmentStatus.completed,
            Appointment.starts_at >= start,
            Appointment.starts_at < end,
            Appointment.id.not_in(paid),
        )
    )
    by_day = [
        RevenueDay(
            date=day,
            cash=sums.get((day, PaymentMethod.cash), 0),
            qr=sums.get((day, PaymentMethod.qr), 0),
        )
        for day in (first + timedelta(days=index) for index in range(days))
    ]
    cash, qr = sum(day.cash for day in by_day), sum(day.qr for day in by_day)
    voided = _voided_receipts(db, start, end)
    return RevenueOut(
        from_date=first,
        to_date=last,
        cash=cash,
        qr=qr,
        total=cash + qr,
        receipts=receipts,
        unpaid=unpaid,
        by_day=by_day,
        voided_count=len(voided),
        voided_amount=sum(item.amount for item in voided),
        voided=voided,
    )


def _voided_receipts(db: Session, start: datetime, end: datetime) -> list[VoidedReceipt]:
    """Phiếu đã hủy mà vẫn có giờ thu (hủy mã QR chưa trả thì không có), mới nhất trước."""
    rows = db.execute(
        select(Payment, Appointment.code)
        .join(Appointment, Appointment.id == Payment.appointment_id)
        .where(
            Payment.status == PaymentStatus.cancelled,
            Payment.paid_at >= start,
            Payment.paid_at < end,
        )
        .order_by(Payment.paid_at.desc(), Payment.id)
    )
    return [
        VoidedReceipt(
            code=code,
            amount=payment.amount,
            method=payment.method,
            paid_at=payment.paid_at,
            reason=(payment.note or "").rpartition(VOID_NOTE)[2],
        )
        for payment, code in rows
    ]
