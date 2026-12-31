"""Lõi đặt lịch (gói 2). Chữ ký theo hợp đồng mục 10, các gói khác gọi trực tiếp.

Thứ tự khóa ở mọi thao tác ghi: account → doctor → appointment → slot_claims → booking_counters.
`clock.now(db)` luôn đọc sau khi đã khóa account.
"""

import secrets
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from psycopg.errors import DeadlockDetected
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.sql.elements import ColumnElement

from app import mail
from app.ai import redflags
from app.core import clock, rate_limit, settings_store
from app.core.errors import AppError, ErrorCode
from app.core.masking import mask_phone
from app.core.security import Actor
from app.core.settings_store import SLOT_MINUTES
from app.enums import (
    ActionReason,
    AppointmentStatus,
    Channel,
    DayStatus,
    EventType,
    LeaveSession,
    MailKind,
    MessageRole,
    OutboxStatus,
    SlotStatus,
)
from app.enums import Session as Shift
from app.models import (
    Account,
    Appointment,
    AppointmentEvent,
    BookingCounter,
    Conversation,
    Doctor,
    DoctorLeave,
    DoctorShift,
    Holiday,
    Message,
    Outbox,
    Patient,
    Review,
    SlotClaim,
    new_id,
)
from app.schemas.account import PatientOut
from app.schemas.booking import (
    AppointmentCounts,
    AppointmentOut,
    AppointmentPage,
    AppointmentTab,
    HoldOut,
    TimelineItem,
    TimelineKey,
    VisitQueue,
)
from app.schemas.common import DayOut, DoctorBrief, ReviewOut, SlotOut, SlotRef
from app.services import notifications

SLOT = timedelta(minutes=SLOT_MINUTES)
HOLD_LIMIT, HOLD_LIMIT_WINDOW = 10, 600
MAX_SUGGESTIONS = 3

TAB_STATUSES = {
    AppointmentTab.upcoming: (
        AppointmentStatus.confirmed,
        AppointmentStatus.checked_in,
        AppointmentStatus.in_progress,
    ),
    AppointmentTab.completed: (AppointmentStatus.completed,),
    AppointmentTab.cancelled: (AppointmentStatus.cancelled, AppointmentStatus.no_show),
}

# Loại nhắc → (gửi từ trước giờ khám bao lâu, muộn hơn mốc này thì thôi).
REMINDERS = {
    MailKind.remind_24h: (timedelta(hours=24), timedelta(hours=2)),
    MailKind.remind_2h: (timedelta(hours=2), timedelta(0)),
}


# Nạp sẵn bác sĩ, khoa, người khám khi đọc nhiều lịch.
WITH_PEOPLE = (
    joinedload(Appointment.doctor).joinedload(Doctor.department),
    joinedload(Appointment.patient),
)


def run_transaction[T](db: Session, work: Callable[[], T]) -> T:
    """Chạy `work` trong một giao dịch; bị PostgreSQL hủy vì khóa chéo thì chạy lại đúng một lần."""
    try:
        with db.begin():
            return work()
    except OperationalError as error:
        if not isinstance(error.orig, DeadlockDetected):
            raise
    with db.begin():
        return work()


# --- Ngày và ô giờ -----------------------------------------------------------


def _build_grid() -> dict[time, Shift]:
    grid = {}
    for shift, first, count in ((Shift.morning, 7, 18), (Shift.afternoon, 13, 16)):
        for index in range(count):
            minutes = first * 60 + index * SLOT_MINUTES
            grid[time(minutes // 60, minutes % 60)] = shift
    return grid


# Mọi giờ có thể đặt trong ngày: 07:00 đến 11:15 và 13:00 đến 16:45.
GRID = _build_grid()

_LEAVE_COVERS = {
    LeaveSession.morning: {Shift.morning},
    LeaveSession.afternoon: {Shift.afternoon},
    LeaveSession.full: {Shift.morning, Shift.afternoon},
}
_SHIFT_LABELS = {Shift.morning: "buổi sáng", Shift.afternoon: "buổi chiều"}


def slot_time(value: datetime) -> str:
    return f"{clock.to_vn(value):%H:%M}"


def session_of(starts_at: datetime) -> Shift:
    return Shift.morning if clock.to_vn(starts_at).hour < 12 else Shift.afternoon


def no_show_wait(db: Session) -> timedelta:
    return timedelta(minutes=settings_store.get(db, "booking.no_show_after_minutes"))


def day_bounds(day: date) -> tuple[datetime, datetime]:
    """Đầu ngày và đầu ngày hôm sau theo giờ Việt Nam."""
    start = datetime.combine(day, time(), clock.VN_TZ)
    return start, start + timedelta(days=1)


@dataclass(slots=True)
class _Calendar:
    """Ca, ngày nghỉ, ngày lễ của vài bác sĩ trong một khoảng ngày."""

    today: date
    ahead_days: int
    shifts: dict[str, set[tuple[int, Shift]]]
    leaves: dict[tuple[str, date], set[Shift]]
    holidays: dict[date, str]

    @property
    def last_day(self) -> date:
        return self.today + timedelta(days=self.ahead_days)

    def shifts_on(self, doctor_id: str, day: date) -> set[Shift]:
        return {part for weekday, part in self.shifts[doctor_id] if weekday == day.isoweekday()}

    def look_up(self, doctor_id: str, day: date) -> tuple[DayStatus, str | None, set[Shift]]:
        """Trạng thái (open nếu còn buổi khám), ghi chú, các buổi khám được."""
        if day < self.today:
            return DayStatus.past, "Đã qua", set()
        if day > self.last_day:
            note = f"Chỉ nhận đặt trước {self.ahead_days} ngày"
            return DayStatus.out_of_range, note, set()
        if day in self.holidays:
            return DayStatus.holiday, self.holidays[day], set()
        shifts = self.shifts_on(doctor_id, day)
        if not shifts:
            return DayStatus.no_shift, "Không có ca khám", set()
        away = self.leaves.get((doctor_id, day), set()) & shifts
        if away == shifts:
            return DayStatus.leave, "Bác sĩ nghỉ", set()
        note = f"Bác sĩ nghỉ {_SHIFT_LABELS[next(iter(away))]}" if away else None
        return DayStatus.open, note, shifts - away


def _load_calendar(
    db: Session, doctor_ids: Sequence[str], date_from: date, date_to: date, now: datetime
) -> _Calendar:
    shifts: dict[str, set[tuple[int, Shift]]] = defaultdict(set)
    rows = db.execute(
        select(DoctorShift.doctor_id, DoctorShift.weekday, DoctorShift.session)
        .join(Doctor, Doctor.id == DoctorShift.doctor_id)
        .where(DoctorShift.doctor_id.in_(doctor_ids), Doctor.active)
    )
    for doctor_id, weekday, part in rows:
        shifts[doctor_id].add((weekday, part))
    leaves: dict[tuple[str, date], set[Shift]] = defaultdict(set)
    rows = db.execute(
        select(DoctorLeave.doctor_id, DoctorLeave.date, DoctorLeave.session).where(
            DoctorLeave.doctor_id.in_(doctor_ids), DoctorLeave.date.between(date_from, date_to)
        )
    )
    for doctor_id, day, part in rows:
        leaves[doctor_id, day] |= _LEAVE_COVERS[part]
    holidays = db.execute(
        select(Holiday.date, Holiday.name).where(Holiday.date.between(date_from, date_to))
    )
    return _Calendar(
        today=clock.to_vn(now).date(),
        ahead_days=settings_store.get(db, "booking.book_ahead_days"),
        shifts=shifts,
        leaves=leaves,
        holidays={day: name for day, name in holidays},
    )


def list_days(
    db: Session, doctor_id: str, date_from: date, date_to: date, account_id: str | None = None
) -> list[DayOut]:
    """Các ngày kèm ô giờ của một bác sĩ. Có `account_id` thì điền `held_by_me`."""
    now = clock.now(db)
    return _days(db, [doctor_id], date_from, date_to, now, account_id)[doctor_id]


def list_days_bulk(
    db: Session, doctor_ids: list[str], date_from: date, date_to: date
) -> dict[str, list[DayOut]]:
    """Như list_days cho nhiều bác sĩ, số câu truy vấn không tăng theo số bác sĩ."""
    return _days(db, doctor_ids, date_from, date_to, clock.now(db))


def _days(
    db: Session,
    doctor_ids: Sequence[str],
    date_from: date,
    date_to: date,
    now: datetime,
    account_id: str | None = None,
) -> dict[str, list[DayOut]]:
    calendar = _load_calendar(db, doctor_ids, date_from, date_to, now)
    first, last = max(date_from, calendar.today), min(date_to, calendar.last_day)
    taken: dict[tuple[str, datetime], tuple[SlotStatus, bool]] = {}
    if first <= last:
        rows = db.execute(
            select(
                SlotClaim.doctor_id, SlotClaim.starts_at, SlotClaim.expires_at, SlotClaim.account_id
            ).where(
                SlotClaim.doctor_id.in_(doctor_ids),
                SlotClaim.starts_at >= day_bounds(first)[0],
                SlotClaim.starts_at < day_bounds(last)[1],
                or_(SlotClaim.expires_at.is_(None), SlotClaim.expires_at > now),
            )
        )
        for doctor_id, starts_at, expires_at, owner in rows:
            held = expires_at is not None
            taken[doctor_id, starts_at] = (
                SlotStatus.held if held else SlotStatus.booked,
                held and account_id is not None and owner == account_id,
            )
    days = [date_from + timedelta(days=index) for index in range((date_to - date_from).days + 1)]
    grids = {
        day: [
            _free_slot(datetime.combine(day, at, clock.VN_TZ), part, now)
            for at, part in GRID.items()
        ]
        for day in days
        if first <= day <= last
    }
    return {
        doctor_id: [_day_out(calendar, doctor_id, day, grids.get(day, []), taken) for day in days]
        for doctor_id in doctor_ids
    }


def _free_slot(starts_at: datetime, part: Shift, now: datetime) -> SlotOut:
    return SlotOut(
        starts_at=starts_at,
        time=f"{starts_at:%H:%M}",
        session=part,
        status=SlotStatus.past if starts_at <= now else SlotStatus.available,
        held_by_me=False,
    )


def _day_out(
    calendar: _Calendar,
    doctor_id: str,
    day: date,
    grid: list[SlotOut],
    taken: dict[tuple[str, datetime], tuple[SlotStatus, bool]],
) -> DayOut:
    status, note, open_shifts = calendar.look_up(doctor_id, day)
    slots, available, future, mine = [], 0, False, False
    # Mọi bác sĩ dùng chung các ô trống của `grid`; chỉ ô đã có người mới tạo bản riêng.
    for slot in grid:
        if slot.session not in open_shifts:
            continue
        if slot.status != SlotStatus.past:
            future = True
            if claimed := taken.get((doctor_id, slot.starts_at)):
                slot_status, held_by_me = claimed
                mine = mine or held_by_me
                slot = slot.model_copy(update={"status": slot_status, "held_by_me": held_by_me})
            else:
                available += 1
        slots.append(slot)
    if status == DayStatus.open and not future:
        status, note = DayStatus.past, "Đã hết giờ khám"
    elif status == DayStatus.open and not available and not mine:
        status, note = DayStatus.full, "Kín lịch"
    return DayOut(
        date=day,
        weekday=day.isoweekday(),
        status=status,
        note=note,
        available_count=available,
        slots=slots,
    )


_UNAVAILABLE_MESSAGES = {
    DayStatus.past: "Giờ này đã qua. Vui lòng chọn giờ khác.",
    DayStatus.no_shift: "Bác sĩ không có ca khám vào giờ này.",
    DayStatus.leave: "Bác sĩ nghỉ vào giờ này. Vui lòng chọn ngày khác.",
    DayStatus.holiday: "Bệnh viện nghỉ lễ vào ngày này.",
    DayStatus.out_of_range: "Ngày này chưa mở đặt lịch.",
}


def _require_open_slot(db: Session, doctor_id: str, starts_at: datetime, now: datetime) -> None:
    """Giờ phải nằm trong ca, không nghỉ, không quá hạn đặt trước. Chưa xét ai đang chiếm."""
    local = clock.to_vn(starts_at)
    day = local.date()
    calendar = _load_calendar(db, [doctor_id], day, day, now)
    status, _, open_shifts = calendar.look_up(doctor_id, day)
    if starts_at <= now:
        status = DayStatus.past
    elif status == DayStatus.open:
        part = GRID.get(local.time())
        if part in open_shifts:
            return
        on_leave = part in calendar.shifts_on(doctor_id, day)
        status = DayStatus.leave if on_leave else DayStatus.no_shift
    raise AppError(
        ErrorCode.SLOT_UNAVAILABLE, _UNAVAILABLE_MESSAGES[status], {"day_status": status}
    )


def _slot_taken(
    db: Session, doctor_id: str, starts_at: datetime, now: datetime, skip: datetime | None = None
) -> AppError:
    """SLOT_TAKEN kèm các giờ trống gần nhất. `skip`: giờ người này đang giữ, không gợi ý lại."""
    day = clock.to_vn(starts_at).date()

    def free_slots(before: int, after: int) -> list[SlotOut]:
        date_from, date_to = day - timedelta(days=before), day + timedelta(days=after)
        days = _days(db, [doctor_id], date_from, date_to, now)[doctor_id]
        return [
            slot
            for item in days
            for slot in item.slots
            if slot.status == SlotStatus.available and slot.starts_at not in (starts_at, skip)
        ]

    # Giờ cùng ngày luôn gần hơn giờ của ngày khác nên chỉ tìm rộng ra khi trong ngày thiếu.
    free = free_slots(0, 0)
    if len(free) < MAX_SUGGESTIONS:
        free = free_slots(7, 14)
    free.sort(key=lambda slot: (abs(slot.starts_at - starts_at), slot.starts_at))
    suggestions = [
        SlotRef(doctor_id=doctor_id, starts_at=slot.starts_at, time=slot.time)
        for slot in free[:MAX_SUGGESTIONS]
    ]
    return AppError(ErrorCode.SLOT_TAKEN, details={"suggestions": suggestions})


# --- Khóa dòng và chiếm ô giờ ------------------------------------------------


def lock_account(db: Session, account_id: str) -> Account:
    return db.scalars(
        select(Account)
        .where(Account.id == account_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def lock_appointment(db: Session, *conditions: ColumnElement[bool]) -> Appointment:
    """Khóa tài khoản của lịch rồi mới khóa lịch, để không khóa chéo với thao tác của bệnh nhân."""
    found = db.execute(select(Appointment.id, Appointment.account_id).where(*conditions)).first()
    if found is None:
        raise AppError(ErrorCode.NOT_FOUND)
    if found.account_id:
        lock_account(db, found.account_id)
    return db.scalars(
        select(Appointment)
        .where(Appointment.id == found.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def _own_appointment(actor: Actor, code: str) -> tuple[ColumnElement[bool], ...]:
    return Appointment.code == code.strip().upper(), Appointment.account_id == actor.id


def _lock_doctor(db: Session, doctor_id: str) -> Doctor:
    """Khóa chia sẻ: nhiều người đặt cùng lúc được, nhưng phải chờ admin đang thêm ngày nghỉ."""
    doctor = db.scalars(
        select(Doctor)
        .where(Doctor.id == doctor_id)
        .with_for_update(read=True)
        .execution_options(populate_existing=True)
    ).one_or_none()
    if doctor is None:
        raise AppError(ErrorCode.NOT_FOUND, "Không tìm thấy bác sĩ này.")
    return doctor


def _lock_claim(db: Session, hold_id: str) -> SlotClaim | None:
    return db.scalars(
        select(SlotClaim)
        .where(SlotClaim.hold_id == hold_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()


def _claim_slot(
    db: Session,
    doctor_id: str,
    starts_at: datetime,
    now: datetime,
    *,
    hold_id: str,
    account_id: str | None,
    for_appointment_id: str | None = None,
    expires_at: datetime | None = None,
) -> bool:
    """Chiếm ô giờ nếu còn trống hoặc giữ chỗ cũ đã hết hạn. False: người khác đang chiếm."""
    values = {
        "hold_id": hold_id,
        "account_id": account_id,
        "appointment_id": None,
        "for_appointment_id": for_appointment_id,
        "expires_at": expires_at,
        "created_at": now,
    }
    statement = (
        insert(SlotClaim)
        .values(doctor_id=doctor_id, starts_at=starts_at, **values)
        .on_conflict_do_update(
            index_elements=[SlotClaim.doctor_id, SlotClaim.starts_at],
            set_=values,
            where=SlotClaim.expires_at <= now,
        )
        .returning(SlotClaim.hold_id)
    )
    return db.scalar(statement) is not None


def _own_live_hold(
    db: Session, account_id: str, hold_id: str, now: datetime
) -> tuple[Doctor, SlotClaim]:
    """Khóa bác sĩ rồi khóa giữ chỗ; giữ chỗ phải còn hạn và thuộc tài khoản này."""
    found = db.execute(
        select(SlotClaim.account_id, SlotClaim.doctor_id).where(SlotClaim.hold_id == hold_id)
    ).one_or_none()
    if found is None:
        raise AppError(ErrorCode.HOLD_EXPIRED)
    if found.account_id != account_id:
        raise AppError(ErrorCode.NOT_FOUND)
    doctor = _lock_doctor(db, found.doctor_id)
    claim = _lock_claim(db, hold_id)
    if claim is None or claim.expires_at is None or claim.expires_at <= now:
        raise AppError(ErrorCode.HOLD_EXPIRED)
    return doctor, claim


@contextmanager
def _unique_conflicts(errors: dict[str, Callable[[], AppError]]) -> Iterator[None]:
    """Đổi lỗi trùng của CSDL thành lỗi nghiệp vụ; phần thân phải nằm trong savepoint."""
    try:
        yield
    except IntegrityError as error:
        make_error = errors.get(error.orig.diag.constraint_name)
        if make_error is None:
            raise
        raise make_error() from error


# --- Giữ chỗ -----------------------------------------------------------------


def _hold_out(
    claim: SlotClaim, doctor: Doctor, moving: Appointment | None, now: datetime
) -> HoldOut:
    return HoldOut(
        hold_id=claim.hold_id,
        doctor=DoctorBrief.model_validate(doctor),
        starts_at=claim.starts_at,
        ends_at=claim.starts_at + SLOT,
        expires_at=claim.expires_at,
        server_now=now,
        # Đổi lịch giữ nguyên phí đã chụp lúc đặt.
        fee=moving.fee if moving else doctor.fee,
        for_appointment_code=moving.code if moving else None,
    )


def _load_hold_out(db: Session, claim: SlotClaim, now: datetime) -> HoldOut:
    moving = db.get_one(Appointment, claim.for_appointment_id) if claim.for_appointment_id else None
    return _hold_out(claim, db.get_one(Doctor, claim.doctor_id), moving, now)


def _require_not_locked(account: Account, now: datetime) -> None:
    if account.booking_locked_until and account.booking_locked_until > now:
        raise AppError(
            ErrorCode.ACCOUNT_LOCKED, details={"locked_until": account.booking_locked_until}
        )


def _require_below_limit(db: Session, account_id: str, now: datetime) -> None:
    limit = settings_store.get(db, "booking.max_upcoming")
    upcoming = db.scalar(
        select(func.count()).where(
            Appointment.account_id == account_id,
            Appointment.status == AppointmentStatus.confirmed,
            Appointment.starts_at > now,
            # Bác sĩ ngừng khám: lịch cũ không dùng được, đừng để nó chặn đặt bác sĩ khác.
            or_(
                Appointment.needs_action_reason.is_(None),
                Appointment.needs_action_reason != ActionReason.doctor_inactive,
            ),
        )
    )
    if upcoming >= limit:
        raise AppError(ErrorCode.LIMIT_UPCOMING, details={"limit": limit})


def create_hold(
    db: Session,
    actor: Actor,
    doctor_id: str,
    starts_at: datetime,
    *,
    replace: bool = False,
    for_appointment_code: str | None = None,
) -> tuple[HoldOut, bool]:
    """Giữ chỗ. Phần tử thứ hai là True khi tạo mới, False khi trả lại giữ chỗ cũ."""
    # Trước mọi truy vấn: bộ đếm dùng kết nối riêng, không nên giữ hai kết nối cùng lúc.
    rate_limit.hit(f"hold:{actor.id}", HOLD_LIMIT, HOLD_LIMIT_WINDOW)
    account = lock_account(db, actor.id)
    now = clock.now(db)
    _require_not_locked(account, now)
    moving = None
    if for_appointment_code:
        moving = db.scalars(
            select(Appointment).where(*_own_appointment(actor, for_appointment_code))
        ).one_or_none()
        if moving is None:
            raise AppError(ErrorCode.NOT_FOUND)
        _require_reschedulable(db, moving, now)
        if moving.doctor_id != doctor_id:
            raise _field_error("doctor_id", "Đổi lịch phải giữ nguyên bác sĩ")
        if moving.starts_at == starts_at:
            raise _field_error("starts_at", "Giờ mới phải khác giờ hiện tại")

    doctor = _lock_doctor(db, doctor_id)
    is_mine = and_(SlotClaim.account_id == actor.id, SlotClaim.expires_at.is_not(None))
    is_target = and_(SlotClaim.doctor_id == doctor_id, SlotClaim.starts_at == starts_at)
    # Khóa ô cũ và ô mới theo cùng một thứ tự để hai người đổi chỗ cho nhau không chờ vòng.
    claims = db.scalars(
        select(SlotClaim)
        .where(or_(is_mine, is_target))
        .order_by(SlotClaim.doctor_id, SlotClaim.starts_at)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    mine = target = None
    for claim in claims:
        live = claim.expires_at is None or claim.expires_at > now
        if live and claim.account_id == actor.id and claim.expires_at is not None:
            mine = claim
        if live and (claim.doctor_id, claim.starts_at) == (doctor_id, starts_at):
            target = claim

    if mine and mine is target and mine.for_appointment_id == (moving.id if moving else None):
        return _hold_out(mine, doctor, moving, now), False
    _require_open_slot(db, doctor_id, starts_at, now)
    previous = mine.starts_at if mine and mine.doctor_id == doctor_id else None
    if target and target is not mine:
        raise _slot_taken(db, doctor_id, starts_at, now, previous)
    if mine and not replace:
        raise AppError(ErrorCode.HOLD_EXISTS, details={"hold": _load_hold_out(db, mine, now)})
    if moving is None:
        _require_below_limit(db, actor.id, now)

    db.execute(delete(SlotClaim).where(is_mine).execution_options(synchronize_session=False))
    hold_id = new_id()
    minutes = settings_store.get(db, "booking.hold_minutes")
    claimed = _claim_slot(
        db,
        doctor_id,
        starts_at,
        now,
        hold_id=hold_id,
        account_id=actor.id,
        for_appointment_id=moving.id if moving else None,
        expires_at=now + timedelta(minutes=minutes),
    )
    if not claimed:
        raise _slot_taken(db, doctor_id, starts_at, now, previous)
    return _hold_out(_lock_claim(db, hold_id), doctor, moving, now), True


def _field_error(field: str, message: str) -> AppError:
    return AppError(ErrorCode.VALIDATION_ERROR, message, {"fields": {field: message}})


def get_current_hold(db: Session, actor: Actor) -> HoldOut | None:
    now = clock.now(db)
    claim = db.scalars(
        select(SlotClaim).where(SlotClaim.account_id == actor.id, SlotClaim.expires_at > now)
    ).one_or_none()
    return _load_hold_out(db, claim, now) if claim else None


def release_hold(db: Session, actor: Actor, hold_id: str) -> None:
    """Bỏ giữ chỗ. Đã hết hạn, đã bỏ hoặc đã thành lịch hẹn thì không làm gì."""
    owner = db.execute(
        select(SlotClaim.account_id).where(SlotClaim.hold_id == hold_id)
    ).one_or_none()
    if owner and owner.account_id != actor.id:
        raise AppError(ErrorCode.NOT_FOUND)
    db.execute(
        delete(SlotClaim).where(
            SlotClaim.hold_id == hold_id,
            SlotClaim.account_id == actor.id,
            SlotClaim.expires_at.is_not(None),
        )
    )


def release_chat_holds(db: Session, conversation_id: str, account_id: str) -> None:
    """Hội thoại chuyển đỏ: nhả giờ đang giữ từ chính hội thoại đó.

    Chỉ chặn theo conversation_id thì gọi thẳng API, bỏ mã hội thoại, vẫn đặt được.
    """
    payloads = db.scalars(
        select(Message.payload).where(
            Message.conversation_id == conversation_id, Message.role == MessageRole.assistant
        )
    )
    hold_ids = {
        card["hold"]["hold_id"]
        for payload in payloads
        for card in payload.get("cards", [])
        if card.get("type") == "booking"
    }
    if hold_ids:
        db.execute(
            delete(SlotClaim).where(
                SlotClaim.hold_id.in_(hold_ids),
                SlotClaim.account_id == account_id,
                SlotClaim.expires_at.is_not(None),
            )
        )


# --- Tạo, đổi, hủy lịch ------------------------------------------------------


def _next_code(db: Session, day: date) -> str:
    number = db.scalar(
        insert(BookingCounter)
        .values(date=day, last_no=1)
        .on_conflict_do_update(
            index_elements=[BookingCounter.date], set_={"last_no": BookingCounter.last_no + 1}
        )
        .returning(BookingCounter.last_no)
    )
    return f"BK-{day:%Y%m%d}-{number:04d}"


def _busy_code(
    db: Session, patient_id: str, starts_at: datetime, except_id: str | None = None
) -> str | None:
    return db.scalar(
        select(Appointment.code).where(
            Appointment.patient_id == patient_id,
            Appointment.starts_at == starts_at,
            Appointment.status != AppointmentStatus.cancelled,
            Appointment.id != (except_id or ""),
        )
    )


def _patient_busy(
    db: Session, patient_id: str, starts_at: datetime, except_id: str | None = None
) -> AppError:
    code = _busy_code(db, patient_id, starts_at, except_id)
    return AppError(ErrorCode.PATIENT_BUSY, details={"code": code})


def add_event(
    db: Session,
    appointment: Appointment,
    kind: EventType,
    now: datetime,
    *,
    actor: Actor | None = None,
    from_status: AppointmentStatus | None = None,
    hold_id: str | None = None,
    data: dict[str, Any] | None = None,
) -> None:
    db.add(
        AppointmentEvent(
            appointment_id=appointment.id,
            type=kind,
            from_status=from_status,
            to_status=appointment.status,
            actor_id=actor.id if actor else None,
            actor_role=actor.role if actor else None,
            hold_id=hold_id,
            data=data or {},
            at=now,
        )
    )


def _create_appointment(
    db: Session,
    actor: Actor,
    patient: Patient,
    doctor: Doctor,
    starts_at: datetime,
    now: datetime,
    *,
    hold_id: str,
    channel: Channel,
    reason: str | None,
    use_bhyt: bool,
    remind_email: bool,
    conversation_id: str | None = None,
) -> Appointment:
    """Tạo lịch trên ô giờ đã chiếm bằng `hold_id`, rồi đánh dấu ô đó là đã đặt."""
    if use_bhyt and not doctor.accepts_bhyt:
        raise _field_error("use_bhyt", "Bác sĩ này không nhận khám BHYT")
    if _busy_code(db, patient.id, starts_at):
        raise _patient_busy(db, patient.id, starts_at)
    appointment = Appointment(
        id=new_id(),
        code=_next_code(db, clock.to_vn(starts_at).date()),
        hold_id=hold_id,
        patient_id=patient.id,
        account_id=patient.account_id,
        doctor_id=doctor.id,
        department_id=doctor.department_id,
        starts_at=starts_at,
        ends_at=starts_at + SLOT,
        status=AppointmentStatus.confirmed,
        channel=channel,
        reason=reason or None,
        use_bhyt=use_bhyt,
        fee=doctor.fee,
        reschedule_count=0,
        remind_email=remind_email,
        qr_token=secrets.token_urlsafe(24),
        conversation_id=conversation_id,
        created_by=actor.id,
        created_at=now,
        updated_at=now,
        scheduled_at=now,
    )
    conflicts = {
        # Lễ tân có thể vừa đặt hộ người này cùng giờ.
        "uq_appointments_patient_slot": lambda: _patient_busy(db, patient.id, starts_at),
        "uq_appointments_doctor_slot": lambda: _slot_taken(db, doctor.id, starts_at, now),
    }
    with _unique_conflicts(conflicts), db.begin_nested():
        db.add(appointment)
    claim = _lock_claim(db, hold_id)
    claim.expires_at, claim.appointment_id = None, appointment.id
    add_event(db, appointment, EventType.created, now, actor=actor, hold_id=hold_id)
    db.flush()
    return appointment


def confirm_hold(
    db: Session,
    actor: Actor,
    hold_id: str,
    patient_id: str,
    *,
    reason: str | None,
    use_bhyt: bool,
    remind_email: bool,
    conversation_id: str | None = None,
) -> tuple[AppointmentOut, bool]:
    """Biến giữ chỗ thành lịch hẹn. Phần tử thứ hai là True khi tạo mới."""
    account = lock_account(db, actor.id)
    now = clock.now(db)
    existing = db.scalars(select(Appointment).where(Appointment.hold_id == hold_id)).one_or_none()
    if existing:
        if existing.account_id != actor.id:
            raise AppError(ErrorCode.NOT_FOUND)
        return to_appointment_out(db, existing, now), False

    if conversation_id:
        _require_bookable_conversation(db, actor, conversation_id)
    doctor, claim = _own_live_hold(db, actor.id, hold_id, now)
    if claim.for_appointment_id:
        raise _field_error("hold_id", "Giữ chỗ này dùng để đổi lịch, không dùng để đặt mới")
    _require_not_locked(account, now)
    patient = db.scalars(
        select(Patient).where(
            Patient.id == patient_id,
            Patient.account_id == actor.id,
            Patient.deleted_at.is_(None),
        )
    ).one_or_none()
    if patient is None:
        raise AppError(ErrorCode.NOT_FOUND, "Không tìm thấy hồ sơ người khám.")
    _require_open_slot(db, doctor.id, claim.starts_at, now)
    _require_below_limit(db, actor.id, now)
    appointment = _create_appointment(
        db,
        actor,
        patient,
        doctor,
        claim.starts_at,
        now,
        hold_id=hold_id,
        channel=Channel.ai_chat if conversation_id else Channel.web,
        reason=reason,
        use_bhyt=use_bhyt,
        remind_email=remind_email,
        conversation_id=conversation_id,
    )
    return announce(db, account, appointment, MailKind.booking_confirmed, now), True


def _require_bookable_conversation(db: Session, actor: Actor, conversation_id: str) -> None:
    owned = db.scalar(
        select(Conversation.id).where(
            Conversation.id == conversation_id, Conversation.account_id == actor.id
        )
    )
    if owned is None:
        raise AppError(ErrorCode.NOT_FOUND, "Không tìm thấy cuộc trò chuyện.")
    if redflags.is_conversation_locked(db, conversation_id, actor.id):
        raise AppError(ErrorCode.CONVERSATION_LOCKED)
    if db.get_one(Conversation, conversation_id).triage_pending:
        raise _field_error(
            "conversation_id", "Hãy trả lời câu hỏi an toàn trong cuộc trò chuyện trước khi đặt."
        )


def book_directly(
    db: Session,
    actor: Actor,
    patient: Patient,
    doctor_id: str,
    starts_at: datetime,
    now: datetime,
    *,
    reason: str | None,
    use_bhyt: bool,
) -> Appointment:
    """Lễ tân đặt hộ: không qua giữ chỗ, không xét trần lịch hay khóa đặt lịch.

    Nơi gọi đã khóa tài khoản của người bệnh (nếu có) và đọc `now` sau đó.
    """
    doctor = _lock_doctor(db, doctor_id)
    _require_open_slot(db, doctor.id, starts_at, now)
    hold_id = new_id()
    if not _claim_slot(
        db, doctor.id, starts_at, now, hold_id=hold_id, account_id=patient.account_id
    ):
        raise _slot_taken(db, doctor.id, starts_at, now)
    appointment = _create_appointment(
        db,
        actor,
        patient,
        doctor,
        starts_at,
        now,
        hold_id=hold_id,
        channel=Channel.counter,
        reason=reason,
        use_bhyt=use_bhyt,
        remind_email=patient.account_id is not None,
    )
    if patient.account_id:
        account = db.get_one(Account, patient.account_id)
        announce(db, account, appointment, MailKind.booking_confirmed, now)
    return appointment


def _change_error(
    appointment: Appointment, now: datetime, policy: dict[str, Any]
) -> AppError | None:
    """Vì sao bệnh nhân không hủy được lịch này; None là hủy được."""
    if appointment.status != AppointmentStatus.confirmed:
        return AppError(ErrorCode.INVALID_STATE, details={"status": appointment.status})
    if appointment.needs_action_reason:
        return None  # Bệnh viện đổi lịch làm việc, không bắt người bệnh theo hạn giờ.
    hours = policy["change_cancel_min_hours"]
    if appointment.starts_at - now < timedelta(hours=hours):
        return AppError(ErrorCode.TOO_LATE, details={"min_hours": hours})
    return None


def _reschedule_error(
    appointment: Appointment, now: datetime, policy: dict[str, Any]
) -> AppError | None:
    error = _change_error(appointment, now, policy)
    if error is None and appointment.needs_action_reason:
        if can_keep_doctor(appointment):
            return None
        # Đổi lịch phải giữ nguyên bác sĩ, mà bác sĩ này không còn giờ nào.
        return AppError(ErrorCode.SLOT_UNAVAILABLE, details={"day_status": DayStatus.no_shift})
    limit = policy["max_reschedules"]
    if error is None and appointment.reschedule_count >= limit:
        return AppError(ErrorCode.MAX_RESCHEDULES, details={"limit": limit})
    return error


def can_keep_doctor(appointment: Appointment) -> bool:
    return appointment.needs_action_reason != ActionReason.doctor_inactive


def _require_reschedulable(db: Session, appointment: Appointment, now: datetime) -> None:
    policy = settings_store.get_group(db, "booking")
    if error := _reschedule_error(appointment, now, policy):
        raise error


def apply_cancel(
    db: Session, actor: Actor, appointment: Appointment, reason: str | None, now: datetime
) -> None:
    """Ghi trạng thái hủy và trả ô giờ. Nơi gọi đã khóa lịch và kiểm điều kiện."""
    from_status = appointment.status
    appointment.status = AppointmentStatus.cancelled
    appointment.cancel_reason = reason or None
    appointment.cancelled_at = appointment.updated_at = now
    appointment.needs_action_reason = appointment.needs_action_at = None
    add_event(db, appointment, EventType.cancelled, now, actor=actor, from_status=from_status)
    # Trả ô giờ, bỏ luôn giữ chỗ để đổi lịch này nếu có.
    db.execute(
        delete(SlotClaim).where(
            or_(
                SlotClaim.appointment_id == appointment.id,
                SlotClaim.for_appointment_id == appointment.id,
            )
        )
    )
    db.flush()


def set_notify_earlier(db: Session, actor: Actor, code: str, enabled: bool) -> AppointmentOut:
    appointment = lock_appointment(db, *_own_appointment(actor, code))
    now = clock.now(db)
    if enabled:
        # Báo giờ sớm chỉ có ích khi còn đổi được lịch: cùng điều kiện với nút Đổi lịch.
        if error := _reschedule_error(appointment, now, settings_store.get_group(db, "booking")):
            raise error
        _require_not_locked(db.get_one(Account, actor.id), now)
    appointment.notify_earlier = enabled
    db.flush()
    return to_appointment_outs(db, [appointment], now)[0]


def notify_earlier_slot(db: Session, appointment: Appointment) -> bool:
    """Bác sĩ còn giờ trống ở ngày sớm hơn thì báo, mỗi lịch tối đa một lần một ngày.
    Không tự đổi lịch."""
    now = clock.now(db)
    if _reschedule_error(appointment, now, settings_store.get_group(db, "booking")):
        return False
    today = clock.to_vn(now).date()
    last = clock.to_vn(appointment.starts_at).date() - timedelta(days=1)
    if last < today:
        return False
    for day in list_days(db, appointment.doctor_id, today, last):
        for slot in day.slots:
            # Chừa một ngày để người bệnh còn kịp thu xếp.
            if slot.status != SlotStatus.available or slot.starts_at < now + timedelta(days=1):
                continue
            when = clock.to_vn(slot.starts_at)
            notifications.notify(
                db,
                appointment.account_id,
                "earlier_slot",
                "Có giờ khám sớm hơn",
                f"Lịch {appointment.code}: bác sĩ còn trống lúc {when:%H:%M ngày %d/%m}.",
                appointment_link(appointment.code),
                f"earlier_slot:{appointment.id}:{today:%Y%m%d}",
            )
            return True
    return False


def cancel_appointment(db: Session, actor: Actor, code: str, reason: str | None) -> AppointmentOut:
    account = lock_account(db, actor.id)
    now = clock.now(db)
    appointment = lock_appointment(db, *_own_appointment(actor, code))
    if appointment.status == AppointmentStatus.cancelled:
        return to_appointment_out(db, appointment, now)
    if error := _change_error(appointment, now, settings_store.get_group(db, "booking")):
        raise error
    apply_cancel(db, actor, appointment, reason, now)
    return announce(db, account, appointment, MailKind.booking_cancelled, now)


def reschedule_appointment(db: Session, actor: Actor, code: str, hold_id: str) -> AppointmentOut:
    account = lock_account(db, actor.id)
    now = clock.now(db)
    appointment = db.scalars(
        select(Appointment).where(*_own_appointment(actor, code))
    ).one_or_none()
    if appointment is None:
        raise AppError(ErrorCode.NOT_FOUND)
    already_moved = db.scalar(
        select(AppointmentEvent.id).where(
            AppointmentEvent.hold_id == hold_id,
            AppointmentEvent.appointment_id == appointment.id,
            AppointmentEvent.type == EventType.rescheduled,
        )
    )
    if already_moved:
        return to_appointment_out(db, appointment, now)

    # Khóa bác sĩ trước lịch hẹn, đúng thứ tự khóa chung. Giữ chỗ cũng được khóa ở đây.
    doctor, claim = _own_live_hold(db, actor.id, hold_id, now)
    appointment = lock_appointment(db, Appointment.id == appointment.id)
    if claim.for_appointment_id != appointment.id:
        raise _field_error("hold_id", "Giữ chỗ này không dùng để đổi lịch hẹn đang chọn")
    _require_reschedulable(db, appointment, now)
    _require_open_slot(db, doctor.id, claim.starts_at, now)
    old_starts_at = appointment.starts_at
    # Đổi vì bệnh viện thay lịch làm việc thì không trừ vào số lần đổi của người bệnh.
    counted = appointment.needs_action_reason is None
    _move(db, actor, appointment, claim, now, counted=counted)
    return announce(
        db,
        account,
        appointment,
        MailKind.booking_rescheduled,
        now,
        old_starts_at=old_starts_at,
        move_id=hold_id,
    )


def reschedule_directly(
    db: Session, actor: Actor, code: str, starts_at: datetime, reason: str
) -> tuple[Appointment, datetime, bool]:
    """Lễ tân đổi hộ: cùng bác sĩ, không qua giữ chỗ, không xét hạn 4 giờ và số lần đổi.

    Trả lịch, giờ hiện tại, và True nếu có đổi (False: giờ mới trùng giờ cũ).
    """
    found = db.execute(
        select(Appointment.id, Appointment.account_id, Appointment.doctor_id).where(
            Appointment.code == code.strip().upper()
        )
    ).one_or_none()
    if found is None:
        raise AppError(ErrorCode.NOT_FOUND)
    account = lock_account(db, found.account_id) if found.account_id else None
    doctor = _lock_doctor(db, found.doctor_id)
    appointment = lock_appointment(db, Appointment.id == found.id)
    now = clock.now(db)
    if appointment.status != AppointmentStatus.confirmed:
        raise AppError(ErrorCode.INVALID_STATE, details={"status": appointment.status})
    old_starts_at = appointment.starts_at
    if old_starts_at == starts_at:
        return appointment, now, False
    _require_open_slot(db, doctor.id, starts_at, now)
    # Người bệnh có thể đang giữ chính giờ này để tự đổi lịch này: nhả ra rồi mới chiếm.
    db.execute(delete(SlotClaim).where(SlotClaim.for_appointment_id == appointment.id))
    hold_id = new_id()
    if not _claim_slot(
        db, doctor.id, starts_at, now, hold_id=hold_id, account_id=appointment.account_id
    ):
        raise _slot_taken(db, doctor.id, starts_at, now)
    claim = _lock_claim(db, hold_id)
    _move(db, actor, appointment, claim, now, counted=False, data={"reason": reason})
    if account:
        announce(
            db,
            account,
            appointment,
            MailKind.booking_rescheduled,
            now,
            old_starts_at=old_starts_at,
            move_id=hold_id,
        )
    return appointment, now, True


def _move(
    db: Session,
    actor: Actor,
    appointment: Appointment,
    claim: SlotClaim,
    now: datetime,
    *,
    counted: bool,
    data: dict[str, Any] | None = None,
) -> None:
    """Chuyển lịch sang ô giờ của `claim` và trả ô cũ. Nơi gọi đã khóa và kiểm điều kiện."""
    if _busy_code(db, appointment.patient_id, claim.starts_at, appointment.id):
        raise _patient_busy(db, appointment.patient_id, claim.starts_at, appointment.id)

    old_starts_at, new_starts_at = appointment.starts_at, claim.starts_at
    doctor_id = appointment.doctor_id
    conflicts = {
        "uq_appointments_patient_slot": lambda: _patient_busy(
            db, appointment.patient_id, new_starts_at, appointment.id
        ),
        "uq_appointments_doctor_slot": lambda: _slot_taken(db, doctor_id, new_starts_at, now),
    }
    with _unique_conflicts(conflicts), db.begin_nested():
        appointment.starts_at = new_starts_at
        appointment.ends_at = new_starts_at + SLOT
        appointment.reschedule_count += counted
        appointment.needs_action_reason = appointment.needs_action_at = None
        appointment.scheduled_at = appointment.updated_at = now
    db.execute(delete(SlotClaim).where(SlotClaim.appointment_id == appointment.id))
    claim.expires_at, claim.for_appointment_id = None, None
    claim.appointment_id = appointment.id
    add_event(
        db,
        appointment,
        EventType.rescheduled,
        now,
        actor=actor,
        from_status=AppointmentStatus.confirmed,
        hold_id=claim.hold_id,
        data={"from": clock.vn_iso(old_starts_at), "to": clock.vn_iso(new_starts_at)}
        | (data or {}),
    )
    db.flush()


# --- Lịch cần xử lý ----------------------------------------------------------
#
# Nơi gọi khóa tài khoản của các lịch liên quan, rồi khóa bác sĩ, rồi mới gọi các hàm này.


def lock_owners(db: Session, *conditions: ColumnElement[bool]) -> None:
    """Khóa tài khoản của các lịch chưa khám: ghi thư, thông báo sau khi khóa bác sĩ cũng chạm
    dòng tài khoản, không khóa trước thì khóa chéo với người bệnh đang đặt lịch."""
    owners = select(Appointment.account_id).where(
        Appointment.status == AppointmentStatus.confirmed, *conditions
    )
    db.execute(
        select(Account.id).where(Account.id.in_(owners)).order_by(Account.id).with_for_update()
    )


def mark_affected(db: Session, now: datetime, *conditions: ColumnElement[bool]) -> None:
    """Đặt dấu cho lịch không còn khám được theo lịch làm việc vừa lưu và báo người bệnh."""
    # Tính cả người đang trễ vài phút: họ chưa bị tính vắng mặt nên vẫn có thể đang chờ.
    still_waiting = Appointment.starts_at > now - no_show_wait(db)
    _recheck(db, _lock_confirmed(db, still_waiting, *conditions), now)


def unmark_resolved(db: Session, now: datetime, *conditions: ColumnElement[bool]) -> None:
    """Gỡ dấu cho lịch khám lại được; còn lý do khác thì giữ dấu và đổi lý do."""
    marked = Appointment.needs_action_reason.is_not(None)
    _recheck(db, _lock_confirmed(db, marked, *conditions), now)


def mark_if_doctor_away(db: Session, appointment: Appointment, now: datetime) -> bool:
    """Worker gọi trước khi tính vắng hoặc nhắc hẹn, cho lịch lọt qua lúc lưu ngày nghỉ.

    Chỉ xét lý do gắn với đúng ngày khám. Ca theo tuần có thể đã đổi sau buổi khám.
    """
    if appointment.needs_action_reason:
        return True
    reasons = _reasons(db, [appointment], now)[appointment.id]
    if all(reason == ActionReason.shift_removed for reason in reasons):
        return False
    _recheck(db, [appointment], now)
    return True


def _lock_confirmed(db: Session, *conditions: ColumnElement[bool]) -> Sequence[Appointment]:
    return db.scalars(
        select(Appointment)
        .options(*WITH_PEOPLE)
        .where(Appointment.status == AppointmentStatus.confirmed, *conditions)
        .order_by(Appointment.starts_at, Appointment.id)
        .with_for_update(of=Appointment)
        .execution_options(populate_existing=True)
    ).all()


def _reasons(
    db: Session, appointments: Sequence[Appointment], now: datetime
) -> dict[str, list[ActionReason]]:
    """Mọi lý do khiến từng lịch không khám được, theo lịch làm việc hiện tại."""
    days = [clock.to_vn(item.starts_at).date() for item in appointments]
    doctor_ids = list({item.doctor_id for item in appointments})
    calendar = _load_calendar(db, doctor_ids, min(days), max(days), now)
    result = {}
    for item, day in zip(appointments, days, strict=True):
        part = session_of(item.starts_at)
        active = item.doctor.active
        checks = {
            ActionReason.doctor_inactive: not active,
            ActionReason.holiday: day in calendar.holidays,
            ActionReason.doctor_leave: part in calendar.leaves.get((item.doctor_id, day), set()),
            # Bác sĩ ngừng nhận khám thì `calendar` không nạp ca của họ.
            ActionReason.shift_removed: active
            and part not in calendar.shifts_on(item.doctor_id, day),
        }
        result[item.id] = [reason for reason, applies in checks.items() if applies]
    return result


def _recheck(db: Session, appointments: Sequence[Appointment], now: datetime) -> None:
    if not appointments:
        return
    reasons_of = _reasons(db, appointments, now)
    added, freed = [], []
    for item in appointments:
        reasons, current = reasons_of[item.id], item.needs_action_reason
        if current in reasons:
            continue
        if reasons:
            # Chỉ đổi lý do thì không báo lại, người bệnh đã được báo từ lần đặt dấu.
            if current is None:
                item.needs_action_at = now
                added.append(item)
            item.needs_action_reason = reasons[0]
        elif current and item.starts_at > now:
            # Giờ khám đã qua thì giữ dấu, gỡ ra là worker tính vắng mặt oan.
            freed.append((item, item.needs_action_at))
            item.needs_action_reason = item.needs_action_at = None
    db.flush()
    _announce_affected(db, added, now)
    for item, marked_at in freed:
        if item.account_id:
            notifications.notify(
                db,
                item.account_id,
                "booking_restored",
                "Lịch khám giữ nguyên như cũ",
                f"Bác sĩ khám lại bình thường. {summary_line(item)}",
                appointment_link(item.code),
                f"restored:{item.id}:{marked_at.isoformat()}",
            )


def _announce_affected(db: Session, appointments: Sequence[Appointment], now: datetime) -> None:
    owned = [item for item in appointments if item.account_id]
    accounts = {
        account.id: account
        for account in db.scalars(
            select(Account).where(Account.id.in_({item.account_id for item in owned}))
        )
    }
    for item, out in zip(owned, to_appointment_outs(db, owned, now), strict=True):
        link = appointment_link(item.code)
        todo = (
            "Mời bạn chọn giờ khác."
            if can_keep_doctor(item)
            else "Mời bạn đặt bác sĩ khác. Lịch cũ hủy lúc nào cũng được, không mất phí."
        )
        _tell(
            db,
            accounts[item.account_id],
            item,
            MailKind.booking_affected,
            "Lịch khám cần đổi giờ" if can_keep_doctor(item) else "Bác sĩ ngừng nhận khám",
            f"{link}/doi-lich" if can_keep_doctor(item) else link,
            f"affected:{item.id}:{item.needs_action_at.isoformat()}",
            {"appointment": out},
            body=f"{summary_line(item)} {todo}",
        )


def appointment_link(code: str) -> str:
    return f"/tai-khoan/lich-hen/{code}"


def announce(
    db: Session,
    account: Account,
    appointment: Appointment,
    kind: MailKind,
    now: datetime,
    *,
    old_starts_at: datetime | None = None,
    move_id: str | None = None,
) -> AppointmentOut:
    """Xếp hàng email và ghi thông báo cho chủ tài khoản, trả về lịch đã cập nhật.

    `move_id` phân biệt các lần đổi, vì đổi do bệnh viện không tăng `reschedule_count`.
    """
    dedupe_key, title = {
        MailKind.booking_confirmed: (f"confirmed:{appointment.id}", "Đặt lịch thành công"),
        MailKind.booking_rescheduled: (
            f"rescheduled:{appointment.id}:{move_id}",
            "Đã đổi lịch hẹn",
        ),
        MailKind.booking_cancelled: (f"cancelled:{appointment.id}", "Đã hủy lịch hẹn"),
    }[kind]
    context = {
        "appointment": to_appointment_out(db, appointment, now),
        "old_starts_at": old_starts_at,
    }
    link = appointment_link(appointment.code)
    _tell(db, account, appointment, kind, title, link, dedupe_key, context)
    return to_appointment_out(db, appointment, now)


def _tell(
    db: Session,
    account: Account,
    appointment: Appointment,
    kind: MailKind,
    title: str,
    link: str,
    dedupe_key: str,
    context: dict[str, Any],
    body: str | None = None,
) -> None:
    mail.enqueue(
        db,
        kind,
        account.email,
        context | {"full_name": account.full_name},
        dedupe_key,
        account_id=account.id,
        appointment_id=appointment.id,
    )
    notifications.notify(
        db,
        account.id,
        kind,
        title,
        body or summary_line(appointment),
        link,
        dedupe_key,
    )


def summary_line(appointment: Appointment) -> str:
    when = clock.to_vn(appointment.starts_at)
    return (
        f"{appointment.patient.full_name} khám {appointment.doctor.display_name} "
        f"lúc {when:%H:%M} ngày {when:%d/%m/%Y}, mã {appointment.code}."
    )


# --- Đọc lịch hẹn ------------------------------------------------------------


def age_on(dob: date, day: date) -> int:
    return day.year - dob.year - ((day.month, day.day) < (dob.month, dob.day))


def upcoming_counts(db: Session, patient_ids: Sequence[str], now: datetime) -> dict[str, int]:
    """Số lịch sắp tới theo từng hồ sơ người khám."""
    rows = db.execute(
        select(Appointment.patient_id, func.count())
        .where(
            Appointment.patient_id.in_(patient_ids),
            Appointment.status == AppointmentStatus.confirmed,
            Appointment.starts_at > now,
        )
        .group_by(Appointment.patient_id)
    )
    return {patient_id: count for patient_id, count in rows}


def stale_checked_in(now: datetime) -> ColumnElement[bool]:
    """Lịch đã đến từ ngày trước mà chưa được đóng."""
    today_start, _ = day_bounds(clock.to_vn(now).date())
    return and_(
        Appointment.status == AppointmentStatus.checked_in, Appointment.starts_at < today_start
    )


def reminder_key(kind: MailKind, appointment: Appointment) -> str:
    prefix = {MailKind.remind_24h: "remind24", MailKind.remind_2h: "remind2"}[kind]
    return f"{prefix}:{appointment.id}:{clock.vn_iso(appointment.starts_at)}"


def reminder_applies(kind: MailKind, appointment: Appointment, now: datetime) -> bool:
    """Lịch đặt hoặc đổi sau mốc nhắc thì không nhắc; lỡ quá lâu cũng thôi."""
    before, until = REMINDERS[kind]
    starts_at = appointment.starts_at
    return appointment.scheduled_at <= starts_at - before and now < starts_at - until


def get_my_appointment(db: Session, actor: Actor, code: str) -> tuple[AppointmentOut, datetime]:
    now = clock.now(db)
    appointment = db.scalars(
        select(Appointment).where(*_own_appointment(actor, code))
    ).one_or_none()
    if appointment is None:
        raise AppError(ErrorCode.NOT_FOUND)
    return to_appointment_out(db, appointment, now), now


def get_my_queue(db: Session, actor: Actor, code: str) -> VisitQueue:
    """Số người trước mình, đếm đúng thứ tự hàng đợi của lễ tân (theo giờ hẹn)."""
    now = clock.now(db)
    mine = db.scalars(select(Appointment).where(*_own_appointment(actor, code))).one_or_none()
    if mine is None:
        raise AppError(ErrorCode.NOT_FOUND)
    ahead = None
    if mine.status == AppointmentStatus.checked_in:
        start, _ = day_bounds(clock.to_vn(mine.starts_at).date())
        waiting_before = and_(
            Appointment.status == AppointmentStatus.checked_in,
            Appointment.starts_at >= start,
            Appointment.starts_at < mine.starts_at,
        )
        ahead = db.scalar(
            select(func.count()).where(
                Appointment.doctor_id == mine.doctor_id,
                or_(Appointment.status == AppointmentStatus.in_progress, waiting_before),
            )
        )
    return VisitQueue(status=mine.status, ahead=ahead, room=mine.doctor.room, server_now=now)


def list_my_appointments(
    db: Session, actor: Actor, tab: AppointmentTab, page: int, page_size: int
) -> AppointmentPage:
    now = clock.now(db)
    rows = db.execute(
        select(Appointment.status, func.count())
        .where(Appointment.account_id == actor.id)
        .group_by(Appointment.status)
    )
    by_status = Counter({status: count for status, count in rows})
    counts = {
        name: sum(by_status[status] for status in statuses)
        for name, statuses in TAB_STATUSES.items()
    }
    # Đã đến mà qua ngày vẫn chưa được khám thì không còn là lịch sắp tới: hiện ở mục đã hủy/vắng,
    # trạng thái giữ nguyên để lễ tân đóng ở danh sách Cần xử lý.
    stale = stale_checked_in(now)
    left = db.scalar(select(func.count()).where(Appointment.account_id == actor.id, stale))
    counts[AppointmentTab.upcoming] -= left
    counts[AppointmentTab.cancelled] += left
    wanted = Appointment.status.in_(TAB_STATUSES[tab])
    if tab == AppointmentTab.upcoming:
        wanted = and_(wanted, ~stale)
    elif tab == AppointmentTab.cancelled:
        wanted = or_(wanted, stale)
    soonest_first = tab == AppointmentTab.upcoming
    order = Appointment.starts_at if soonest_first else Appointment.starts_at.desc()
    appointments = db.scalars(
        select(Appointment)
        .options(*WITH_PEOPLE)
        .where(Appointment.account_id == actor.id, wanted)
        .order_by(order, Appointment.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return AppointmentPage(
        items=to_appointment_outs(db, appointments, now),
        total=counts[tab],
        page=page,
        page_size=page_size,
        counts=AppointmentCounts(**counts),
        server_now=now,
    )


def to_appointment_out(db: Session, appointment: Appointment, now: datetime) -> AppointmentOut:
    return to_appointment_outs(db, [appointment], now)[0]


def to_appointment_outs(
    db: Session, appointments: Sequence[Appointment], now: datetime
) -> list[AppointmentOut]:
    """Dựng nhiều lịch với số câu truy vấn cố định (doctor, patient nên được nạp sẵn)."""
    if not appointments:
        return []
    ids = [item.id for item in appointments]
    policy = settings_store.get_group(db, "booking")
    upcoming = upcoming_counts(db, list({item.patient_id for item in appointments}), now)
    reviews = {
        review.appointment_id: review
        for review in db.scalars(select(Review).where(Review.appointment_id.in_(ids)))
    }
    mails = {
        key: (status, sent_at)
        for key, status, sent_at in db.execute(
            select(Outbox.dedupe_key, Outbox.status, Outbox.sent_at).where(
                Outbox.appointment_id.in_(ids)
            )
        )
    }
    account_ids = {item.account_id for item in appointments if item.account_id}
    locked = set(
        db.scalars(
            select(Account.id).where(
                Account.id.in_(account_ids), Account.booking_locked_until > now
            )
        )
    )
    today = clock.to_vn(now).date()
    result = []
    for item in appointments:
        cancel_error = _change_error(item, now, policy)
        error = _reschedule_error(item, now, policy)
        if error is None and item.account_id in locked:
            error = AppError(ErrorCode.ACCOUNT_LOCKED)
        review = reviews.get(item.id)
        patient = item.patient
        result.append(
            AppointmentOut(
                code=item.code,
                status=item.status,
                channel=item.channel,
                starts_at=item.starts_at,
                ends_at=item.ends_at,
                doctor=DoctorBrief.model_validate(item.doctor),
                patient=PatientOut(
                    id=patient.id,
                    full_name=patient.full_name,
                    relation=patient.relation,
                    dob=patient.dob,
                    age=age_on(patient.dob, today),
                    gender=patient.gender,
                    phone_masked=mask_phone(patient.phone),
                    bhyt_masked=patient.bhyt_masked,
                    upcoming_count=upcoming.get(patient.id, 0),
                ),
                reason=item.reason,
                use_bhyt=item.use_bhyt,
                fee=item.fee,
                reschedule_count=item.reschedule_count,
                max_reschedules=policy["max_reschedules"],
                remind_email=item.remind_email,
                notify_earlier=item.notify_earlier,
                created_at=item.created_at,
                checked_in_at=item.checked_in_at,
                completed_at=item.completed_at,
                cancelled_at=item.cancelled_at,
                cancel_reason=item.cancel_reason,
                qr_token=(item.qr_token if item.status == AppointmentStatus.confirmed else None),
                can_cancel=cancel_error is None,
                can_reschedule=error is None,
                blocked_reason=error.code if error else None,
                needs_action_reason=item.needs_action_reason,
                can_review=review is None
                and _in_review_window(item, today, policy["review_window_days"]),
                review=ReviewOut.model_validate(review) if review else None,
                timeline=_timeline(item, mails, now),
            )
        )
    return result


def _in_review_window(appointment: Appointment, today: date, window_days: int) -> bool:
    if appointment.status != AppointmentStatus.completed or appointment.completed_at is None:
        return False
    last_day = clock.to_vn(appointment.completed_at).date() + timedelta(days=window_days)
    return today <= last_day


def _timeline(
    appointment: Appointment,
    mails: dict[str, tuple[OutboxStatus, datetime | None]],
    now: datetime,
) -> list[TimelineItem]:
    status = appointment.status
    waiting = status == AppointmentStatus.confirmed
    ended = status in TAB_STATUSES[AppointmentTab.cancelled]
    steps: list[tuple[TimelineKey, str, datetime | None]] = [
        (TimelineKey.created, "done", appointment.created_at)
    ]

    def add_mail(key: TimelineKey, dedupe_key: str, state: str, at: datetime | None) -> None:
        mail_status, sent_at = mails.get(dedupe_key, (None, None))
        if mail_status == OutboxStatus.sent:
            state, at = "done", sent_at
        elif mail_status == OutboxStatus.pending:
            state = "upcoming"
        steps.append((key, state, at))

    add_mail(TimelineKey.email_sent, f"confirmed:{appointment.id}", "skipped", None)
    for kind, key in (
        (MailKind.remind_24h, TimelineKey.remind_24h),
        (MailKind.remind_2h, TimelineKey.remind_2h),
    ):
        planned = (
            waiting
            and appointment.remind_email
            and not appointment.needs_action_reason
            and reminder_applies(kind, appointment, now)
        )
        at = appointment.starts_at - REMINDERS[kind][0]
        add_mail(
            key,
            reminder_key(kind, appointment),
            "upcoming" if planned else "skipped",
            at if planned else None,
        )

    if ended:
        # Lịch đã kết thúc sớm: chỉ kể những gì đã xảy ra.
        steps = [step for step in steps if step[1] == "done"]
        cancelled = status == AppointmentStatus.cancelled
        steps.append(
            (TimelineKey.cancelled, "done", appointment.cancelled_at)
            if cancelled
            else (TimelineKey.no_show, "done", appointment.updated_at)
        )
    else:
        for key, at in (
            (TimelineKey.check_in, appointment.checked_in_at),
            (TimelineKey.completed, appointment.completed_at),
        ):
            steps.append((key, "done" if at else "upcoming", at))

    items = [TimelineItem(key=key, state=state, at=at) for key, state, at in steps]
    current = next((item for item in items if item.state == "upcoming"), None)
    if current:
        current.state = "current"
    return items
