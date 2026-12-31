"""Nghiệp vụ của lễ tân và bác sĩ (gói 2)."""

import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, contains_eager
from sqlalchemy.sql.elements import ColumnElement

from app.core import audit, clock, settings_store
from app.core.config import settings
from app.core.errors import AppError, ErrorCode
from app.core.masking import mask_bhyt, mask_phone
from app.core.security import Actor
from app.core.text import fold
from app.enums import (
    AccountStatus,
    AppointmentStatus,
    Channel,
    EventType,
    LinkRequestStatus,
    MailKind,
    PaymentStatus,
    Relation,
    Role,
)
from app.models import (
    Account,
    Appointment,
    AuditLog,
    Department,
    Doctor,
    LinkRequest,
    Patient,
    Payment,
    new_id,
)
from app.schemas.common import DoctorBrief
from app.schemas.payment import ServiceItemIn, ServiceLine
from app.schemas.staff import (
    BillingItem,
    BillingList,
    ChannelStats,
    CounterBookingIn,
    DayStats,
    DoctorScheduleItem,
    DoctorsSchedule,
    LinkRequestAccount,
    LinkRequestOut,
    LinkRequestPatient,
    MyWeek,
    PatientPhone,
    PendingLink,
    QueueItem,
    QueueOut,
    RescheduleVisitIn,
    StaffAppointment,
    StaffAppointmentPage,
    StaffPatient,
    StaffPatientBrief,
    StaffPatientDetail,
    StaffPatientUpdate,
    WeekDay,
)
from app.schemas.visit import AccountHolder
from app.services import booking, notifications, payments, visits
from app.services.patients import contact_phones

SEARCH_LIMIT = 20
ATTENTION_LIMIT = 200
PATIENT_HISTORY_LIMIT = 50
QR_PREFIX = "ANTAM:"
# Dưới số chữ số này thì không coi là SĐT, tránh dò ra cả loạt người bệnh.
MIN_PHONE_DIGITS = 4


# --- Đọc và trình bày --------------------------------------------------------


def _staff_out(
    actor: Actor,
    appointments: Sequence[Appointment],
    now: datetime,
    wait: timedelta,
    phones: dict[str, str | None],
    services: dict[str, list[ServiceLine]],
    receipts: dict[str, Payment],
) -> list[StaffAppointment]:
    today = clock.to_vn(now).date()
    result = []
    for item in appointments:
        is_own_doctor = actor.role == Role.doctor and actor.doctor_id == item.doctor_id
        receipt = receipts.get(item.id)
        result.append(
            StaffAppointment(
                code=item.code,
                status=item.status,
                channel=item.channel,
                starts_at=item.starts_at,
                ends_at=item.ends_at,
                doctor=DoctorBrief.model_validate(item.doctor),
                patient=StaffPatientBrief(**_patient_fields(item.patient, today, phones)),
                reason=item.reason if is_own_doctor else None,
                doctor_note=item.doctor_note if is_own_doctor else None,
                needs_action_reason=item.needs_action_reason,
                use_bhyt=item.use_bhyt,
                checked_in_at=item.checked_in_at,
                started_at=item.started_at,
                completed_at=item.completed_at,
                services=services.get(item.id, []),
                payment_status=receipt.status if receipt else None,
                can_edit_services=is_own_doctor and payments.can_edit_services(item, receipt),
                no_show_excused=item.no_show_excused_at is not None,
                allowed_actions=_allowed_actions(actor, item, now, wait),
            )
        )
    return result


def _patient_fields(patient: Patient, today: date, phones: dict[str, str | None]) -> dict[str, Any]:
    return {
        "id": patient.id,
        "full_name": patient.full_name,
        "gender": patient.gender,
        "age": booking.age_on(patient.dob, today),
        "phone_masked": mask_phone(phones[patient.id]),
        "bhyt_masked": patient.bhyt_masked,
    }


def _allowed_actions(
    actor: Actor, appointment: Appointment, now: datetime, wait: timedelta
) -> list[str]:
    status = appointment.status
    if actor.role == Role.receptionist:
        if status == AppointmentStatus.no_show:
            today = clock.to_vn(appointment.starts_at).date() == clock.to_vn(now).date()
            actions = ["restore_arrival"] if today else []
            return actions if appointment.no_show_excused_at else [*actions, "excuse_no_show"]
        if status == AppointmentStatus.confirmed:
            if now > appointment.starts_at + wait and not appointment.needs_action_reason:
                return []  # Worker sắp tính vắng mặt.
            actions = [] if _check_in_error(appointment, now, wait) else ["check_in"]
            actions.append("cancel")
            # Đổi hộ giữ nguyên bác sĩ, nên bác sĩ đã ngừng khám thì không đổi được.
            return [*actions, "reschedule"] if booking.can_keep_doctor(appointment) else actions
        return ["start", "cancel"] if status == AppointmentStatus.checked_in else []
    if actor.doctor_id != appointment.doctor_id:
        return []
    return {
        AppointmentStatus.checked_in: ["start"],
        AppointmentStatus.in_progress: ["note", "complete"],
    }.get(status, [])


def _present(
    db: Session, actor: Actor, appointments: Sequence[Appointment], now: datetime
) -> list[StaffAppointment]:
    phones = contact_phones(db, (item.patient for item in appointments))
    ids = [item.id for item in appointments]
    return _staff_out(
        actor,
        appointments,
        now,
        booking.no_show_wait(db),
        phones,
        payments.service_lines(db, ids),
        payments.latest(db, ids),
    )


def _on_day(day: date) -> tuple[ColumnElement[bool], ...]:
    start, end = booking.day_bounds(day)
    return Appointment.starts_at >= start, Appointment.starts_at < end


def list_day(
    db: Session,
    actor: Actor,
    day: date | None,
    doctor_id: str | None,
    status: AppointmentStatus | None,
    page: int,
    page_size: int,
) -> StaffAppointmentPage:
    now = clock.now(db)
    day = day or clock.to_vn(now).date()
    if actor.role == Role.doctor:
        # So với chuỗi rỗng khi tài khoản chưa gắn bác sĩ: không thấy lịch nào.
        doctor_id = actor.doctor_id or ""
    scope = list(_on_day(day))
    if doctor_id is not None:
        scope.append(Appointment.doctor_id == doctor_id)

    by_status: Counter[AppointmentStatus] = Counter()
    by_channel: Counter[Channel] = Counter()
    rows = db.execute(
        select(Appointment.status, Appointment.channel, func.count())
        .where(*scope)
        .group_by(Appointment.status, Appointment.channel)
    )
    for row_status, channel, count in rows:
        by_status[row_status] += count
        if row_status != AppointmentStatus.cancelled:
            by_channel[channel] += count

    filters = [*scope, Appointment.status == status] if status else scope
    appointments = db.scalars(
        select(Appointment)
        .options(*booking.WITH_PEOPLE)
        .where(*filters)
        .order_by(Appointment.starts_at, Appointment.code)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    unfinished: Sequence[Appointment] = []
    if actor.role == Role.doctor:
        today_start, _ = booking.day_bounds(clock.to_vn(now).date())
        unfinished = db.scalars(
            select(Appointment)
            .options(*booking.WITH_PEOPLE)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.status == AppointmentStatus.in_progress,
                Appointment.starts_at < today_start,
            )
        ).all()
    audit.log_view(db, actor, "list_appointments", "appointment", day.isoformat())
    return StaffAppointmentPage(
        items=_present(db, actor, appointments, now),
        total=by_status[status] if status else by_status.total(),
        page=page,
        page_size=page_size,
        stats=DayStats(
            total=by_channel.total(),
            by_channel=ChannelStats(**{item.value: by_channel[item] for item in Channel}),
            **{item.value: by_status[item] for item in AppointmentStatus},
        ),
        date=day,
        server_now=now,
        unfinished=_present(db, actor, unfinished, now),
    )


def list_attention(db: Session, actor: Actor) -> list[StaffAppointment]:
    """Lịch cần gọi người bệnh để đổi hoặc hủy.

    Gồm cả lịch đã qua ngày: chưa ai đổi hay hủy thì nó vẫn đang "Đã xác nhận", phải thấy để đóng.
    Kèm lịch "Đã đến" bỏ quên từ ngày trước. Lịch từ hôm nay đứng trước.
    """
    now = clock.now(db)
    day_start, _ = booking.day_bounds(clock.to_vn(now).date())
    appointments = db.scalars(
        select(Appointment)
        .options(*booking.WITH_PEOPLE)
        .where(
            or_(
                and_(
                    Appointment.needs_action_reason.is_not(None),
                    Appointment.status == AppointmentStatus.confirmed,
                ),
                booking.stale_checked_in(now),
            )
        )
        .order_by(Appointment.starts_at < day_start, Appointment.starts_at, Appointment.code)
        .limit(ATTENTION_LIMIT)
    ).all()
    audit.log_view(db, actor, "list_attention", "appointment", "attention")
    return _present(db, actor, appointments, now)


def get_appointment(db: Session, actor: Actor, code: str) -> StaffAppointment:
    now = clock.now(db)
    appointment = db.scalars(
        select(Appointment).options(*booking.WITH_PEOPLE).where(*_visible(actor, code))
    ).one_or_none()
    if appointment is None:
        raise AppError(ErrorCode.NOT_FOUND)
    audit.log(db, actor, "view_appointment", "appointment", appointment.id)
    return _present(db, actor, [appointment], now)[0]


def _visible(actor: Actor, code: str) -> tuple[ColumnElement[bool], ...]:
    """Bác sĩ chỉ thấy lịch của mình; lịch của bác sĩ khác coi như không tồn tại."""
    by_code = Appointment.code == code.strip().upper()
    if actor.role == Role.doctor:
        return by_code, Appointment.doctor_id == (actor.doctor_id or "")
    return (by_code,)


# --- Tìm kiếm ----------------------------------------------------------------


def _accent_table() -> tuple[str, str]:
    letters = [chr(code) for code in (*range(0xC0, 0x1B1), *range(0x1EA0, 0x1EFA))]
    pairs = [(letter, fold(letter)) for letter in letters]
    pairs = [(letter, plain) for letter, plain in pairs if len(plain) == 1 and plain.isascii()]
    return "".join(letter for letter, _ in pairs), "".join(plain for _, plain in pairs)


ACCENTED, PLAIN = _accent_table()


def folded_sql(column: Any) -> ColumnElement[str]:
    """Bản SQL của `fold`: bảng patients không có cột tìm kiếm không dấu."""
    return func.lower(func.translate(func.normalize(column), ACCENTED, PLAIN))


def _person_matches(q: str) -> list[ColumnElement[bool]]:
    """Điều kiện theo tên hoặc SĐT của người bệnh, kể cả SĐT của tài khoản đặt lịch."""
    matches = []
    name = fold(q)
    if any(char.isalpha() for char in name):
        matches.append(folded_sql(Patient.full_name).contains(name, autoescape=True))
    digits = re.sub(r"[\s.\-()]", "", q)
    digits = "0" + digits[3:] if digits.startswith("+84") else digits
    if digits.isascii() and digits.isdigit() and len(digits) >= MIN_PHONE_DIGITS:
        owners = select(Account.id).where(Account.phone.contains(digits))
        matches += [Patient.phone.contains(digits), Patient.account_id.in_(owners)]
    return matches


def search_appointments(db: Session, actor: Actor, q: str) -> list[StaffAppointment]:
    # Không ghi từ khóa vì có thể là tên hoặc SĐT.
    audit.log_view(db, actor, "search_appointment", "appointment", "search")
    now = clock.now(db)
    code = q.strip().upper()
    matches = _person_matches(q)
    if any(char.isdigit() for char in code) and len(code) >= MIN_PHONE_DIGITS:
        matches.append(Appointment.code.contains(code, autoescape=True))
    if not matches:
        return []
    day_start = booking.day_bounds(clock.to_vn(now).date())[0]
    distance = func.abs(func.extract("epoch", Appointment.starts_at - now))
    appointments = db.scalars(
        select(Appointment)
        .options(*booking.WITH_PEOPLE)
        .join(Patient, Patient.id == Appointment.patient_id)
        .where(or_(*matches))
        # Lịch từ hôm nay trở đi trước, gần giờ hiện tại nhất đứng đầu.
        .order_by(Appointment.starts_at < day_start, distance, Appointment.code)
        .limit(SEARCH_LIMIT)
    ).all()
    return _present(db, actor, appointments, now)


def _staff_patients(db: Session, patients: Sequence[Patient], now: datetime) -> list[StaffPatient]:
    today = clock.to_vn(now).date()
    upcoming = booking.upcoming_counts(db, [patient.id for patient in patients], now)
    phones = contact_phones(db, patients)
    return [
        StaffPatient(
            **_patient_fields(patient, today, phones),
            dob=patient.dob,
            has_account=patient.account_id is not None,
            upcoming_count=upcoming.get(patient.id, 0),
        )
        for patient in patients
    ]


def search_patients(db: Session, actor: Actor, q: str) -> list[StaffPatient]:
    matches = _person_matches(q)
    if not matches:
        return []
    patients = db.scalars(
        select(Patient)
        .where(Patient.deleted_at.is_(None), or_(*matches))
        .order_by(Patient.full_name, Patient.id)
        .limit(SEARCH_LIMIT)
    ).all()
    # Ghi từng người đã hiện ra, không ghi từ khóa vì có thể là SĐT.
    for patient in patients:
        audit.log(db, actor, "search_patient", "patient", patient.id)
    return _staff_patients(db, patients, clock.now(db))


def get_patient(db: Session, actor: Actor, patient_id: str) -> StaffPatientDetail:
    now = clock.now(db)
    patient = _find_patient(db, patient_id)
    appointments = db.scalars(
        select(Appointment)
        .options(*booking.WITH_PEOPLE)
        .where(Appointment.patient_id == patient.id)
        .order_by(Appointment.starts_at.desc())
        .limit(PATIENT_HISTORY_LIMIT)
    ).all()
    audit.log(db, actor, "view_patient", "patient", patient.id)
    return StaffPatientDetail(
        **dict(_staff_patients(db, [patient], now)[0]),
        appointments=_present(db, actor, appointments, now),
        can_unlink=patient.account_id is not None and _link_log(db, patient.id) is not None,
        can_edit=patient.account_id is None,
        pending_link=_pending_link(db, patient.id),
    )


def _pending_link(db: Session, patient_id: str) -> PendingLink | None:
    row = db.execute(
        select(Account.full_name, LinkRequest.requested_at)
        .join(Account, Account.id == LinkRequest.account_id)
        .where(
            LinkRequest.patient_id == patient_id,
            LinkRequest.status == LinkRequestStatus.pending,
        )
    ).one_or_none()
    return PendingLink(account_name=row[0], requested_at=row[1]) if row else None


def update_patient(
    db: Session, actor: Actor, patient_id: str, body: StaffPatientUpdate
) -> StaffPatientDetail:
    """Sửa hồ sơ nhập sai tại quầy. Hồ sơ đã thuộc tài khoản thì chỉ người bệnh tự sửa."""
    patient = _find_patient(db, patient_id, lock=True)
    if patient.account_id:
        raise AppError(
            ErrorCode.INVALID_STATE, "Hồ sơ đã thuộc tài khoản web, người bệnh tự sửa ở đó."
        )
    changes = body.model_dump(exclude_unset=True)
    if "dob" in changes and changes["dob"] > clock.today(db):
        raise _field_error("dob", "Ngày sinh không được ở tương lai")
    if "bhyt_number" in changes:
        changes["bhyt_masked"] = mask_bhyt(changes.pop("bhyt_number"))
    changed = sorted(name for name, value in changes.items() if getattr(patient, name) != value)
    if changed:
        for name in changed:
            setattr(patient, name, changes[name])
        # Chỉ ghi tên trường: nhật ký không chứa thông tin cá nhân của người bệnh.
        audit.log(db, actor, "update_patient", "patient", patient.id, {"fields": changed})
        db.flush()
    return get_patient(db, actor, patient.id)


def _field_error(field: str, message: str) -> AppError:
    return AppError(ErrorCode.VALIDATION_ERROR, message, {"fields": {field: message}})


def _require_linkable(db: Session, patient: Patient, account: Account) -> Sequence[Patient]:
    """Điều kiện nối, xét cả lúc gửi yêu cầu và lúc duyệt. Trả các hồ sơ tài khoản đang có."""
    if patient.account_id:
        raise _field_error("email", "Hồ sơ này đã thuộc một tài khoản")
    mine = db.scalars(
        select(Patient).where(Patient.account_id == account.id, Patient.deleted_at.is_(None))
    ).all()
    limit = settings_store.get(db, "booking.max_patient_profiles")
    if len(mine) >= limit:
        raise _field_error("email", f"Tài khoản đã đủ {limit} hồ sơ")
    return mine


def request_link(db: Session, actor: Actor, patient_id: str, email: str) -> StaffPatientDetail:
    """Lễ tân đã xem giấy tờ thì gửi yêu cầu; quản trị viên duyệt mới gắn lịch và báo người bệnh."""
    patient = _find_patient(db, patient_id, lock=True)
    account = _patient_account(db, email)
    _require_linkable(db, patient, account)
    if _pending_link(db, patient.id):
        raise _field_error("email", "Hồ sơ này đang có yêu cầu nối chờ duyệt")
    now = clock.now(db)
    db.add(
        LinkRequest(
            id=new_id(),
            patient_id=patient.id,
            account_id=account.id,
            status=LinkRequestStatus.pending,
            requested_by=actor.id,
            requested_at=now,
        )
    )
    audit.log(db, actor, "request_link", "patient", patient.id, {"account_id": account.id})
    db.flush()
    return get_patient(db, actor, patient_id)


def _link_request_outs(db: Session, rows: Sequence[LinkRequest]) -> list[LinkRequestOut]:
    patient_ids = [row.patient_id for row in rows]
    account_ids = {row.account_id for row in rows} | {row.requested_by for row in rows}
    patients = {
        item.id: item for item in db.scalars(select(Patient).where(Patient.id.in_(patient_ids)))
    }
    accounts = {
        item.id: item for item in db.scalars(select(Account).where(Account.id.in_(account_ids)))
    }
    counts = dict(
        db.execute(
            select(Appointment.patient_id, func.count())
            .where(Appointment.patient_id.in_(patient_ids))
            .group_by(Appointment.patient_id)
        ).all()
    )
    result = []
    for row in rows:
        patient, account = patients[row.patient_id], accounts[row.account_id]
        sender = accounts.get(row.requested_by)
        result.append(
            LinkRequestOut(
                id=row.id,
                status=row.status,
                patient=LinkRequestPatient(
                    id=patient.id,
                    full_name=patient.full_name,
                    gender=patient.gender,
                    dob=patient.dob,
                    phone_masked=mask_phone(patient.phone),
                    bhyt_masked=patient.bhyt_masked,
                    appointment_count=counts.get(patient.id, 0),
                ),
                account=LinkRequestAccount(
                    full_name=account.full_name,
                    email=account.email,
                    phone_masked=mask_phone(account.phone),
                ),
                requested_by_name=sender.full_name if sender else None,
                requested_at=row.requested_at,
                decided_at=row.decided_at,
                reject_reason=row.reject_reason,
            )
        )
    return result


def list_link_requests(
    db: Session, actor: Actor, status: LinkRequestStatus, page: int, page_size: int
) -> tuple[list[LinkRequestOut], int]:
    wanted = LinkRequest.status == status
    total = db.scalar(select(func.count()).select_from(LinkRequest).where(wanted))
    # Đang chờ: cũ nhất trước. Đã xử lý: mới nhất trước.
    order = (
        LinkRequest.requested_at
        if status == LinkRequestStatus.pending
        else LinkRequest.decided_at.desc()
    )
    rows = db.scalars(
        select(LinkRequest)
        .where(wanted)
        .order_by(order, LinkRequest.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    audit.log_view(db, actor, "list_link_requests", "link_request", status.value)
    return _link_request_outs(db, rows), total


def _pending_request(db: Session, request_id: str) -> LinkRequest:
    request = db.scalars(
        select(LinkRequest).where(LinkRequest.id == request_id).with_for_update()
    ).one_or_none()
    if request is None:
        raise AppError(ErrorCode.NOT_FOUND, "Không tìm thấy yêu cầu nối hồ sơ.")
    if request.status != LinkRequestStatus.pending:
        raise AppError(
            ErrorCode.INVALID_STATE,
            "Yêu cầu này đã được xử lý. Hãy tải lại trang.",
            {"status": request.status},
        )
    return request


def approve_link(db: Session, actor: Actor, request_id: str) -> LinkRequestOut:
    request = _pending_request(db, request_id)
    # Khóa hồ sơ trước rồi mới tới tài khoản, cùng thứ tự với đặt lịch tại quầy.
    patient = _find_patient(db, request.patient_id, lock=True)
    account = db.scalars(
        select(Account).where(Account.id == request.account_id).with_for_update()
    ).one()
    if account.status != AccountStatus.active:
        raise _field_error("request_id", "Tài khoản không còn hoạt động, hãy từ chối yêu cầu")
    mine = _require_linkable(db, patient, account)
    now = clock.now(db)
    relation = patient.relation
    patient.account_id = account.id
    if patient.relation == Relation.self and any(p.relation == Relation.self for p in mine):
        patient.relation = Relation.other
    db.execute(
        update(Appointment)
        .where(Appointment.patient_id == patient.id, Appointment.account_id.is_(None))
        .values(account_id=account.id)
    )
    request.status = LinkRequestStatus.approved
    request.decided_by, request.decided_at = actor.id, now
    audit.log(
        db,
        actor,
        "link_patient",
        "patient",
        patient.id,
        {"account_id": account.id, "relation": relation.value},
    )
    notifications.notify(
        db,
        account.id,
        "profile_linked",
        "Đã thêm hồ sơ khám vào tài khoản",
        f"Bệnh viện đã nối hồ sơ {patient.full_name} vào tài khoản của bạn.",
        "/tai-khoan/ho-so",
        f"profile_linked:{request.id}",
    )
    db.flush()
    return _link_request_outs(db, [request])[0]


def reject_link(db: Session, actor: Actor, request_id: str, reason: str) -> LinkRequestOut:
    request = _pending_request(db, request_id)
    now = clock.now(db)
    request.status = LinkRequestStatus.rejected
    request.decided_by, request.decided_at = actor.id, now
    request.reject_reason = reason
    audit.log(db, actor, "reject_link", "patient", request.patient_id)
    db.flush()
    return _link_request_outs(db, [request])[0]


def reveal_phone(db: Session, actor: Actor, patient_id: str) -> PatientPhone:
    """Nơi duy nhất trả số đầy đủ, để lễ tân gọi cho người bệnh."""
    patient = _find_patient(db, patient_id)
    audit.log(db, actor, "reveal_phone", "patient", patient.id)
    return PatientPhone(phone=contact_phones(db, [patient])[patient.id])


def _patient_account(db: Session, email: str, *, lock: bool = False) -> Account:
    statement = select(Account).where(
        Account.email == email,
        Account.role == Role.patient,
        Account.status == AccountStatus.active,
    )
    account = db.scalars(statement.with_for_update() if lock else statement).one_or_none()
    if account is None:
        raise _field_error("email", "Không có tài khoản người bệnh nào dùng email này")
    return account


def find_account_holder(db: Session, actor: Actor, email: str) -> AccountHolder:
    """Cho lễ tân đối chiếu tên chủ tài khoản trước khi nối, tránh gõ nhầm email."""
    account = _patient_account(db, email)
    audit.log(db, actor, "lookup_account", "account", account.id)
    return AccountHolder(full_name=account.full_name)


def _link_log(db: Session, patient_id: str) -> AuditLog | None:
    return db.scalars(
        select(AuditLog)
        .where(AuditLog.action == "link_patient", AuditLog.entity_id == patient_id)
        .order_by(AuditLog.created_at.desc())
        .limit(1)
    ).one_or_none()


def unlink_account(db: Session, actor: Actor, patient_id: str) -> StaffPatientDetail:
    """Gỡ hồ sơ đã nối nhầm: người giữ tài khoản không còn thấy lịch, kết quả, phiếu thu."""
    patient = _find_patient(db, patient_id, lock=True)
    log = _link_log(db, patient.id)
    if patient.account_id is None or log is None:
        raise _field_error("patient_id", "Chỉ gỡ được hồ sơ do quầy nối vào tài khoản")
    account_id = patient.account_id
    db.execute(
        update(Appointment)
        .where(Appointment.patient_id == patient.id, Appointment.account_id == account_id)
        .values(account_id=None, notify_earlier=False)
    )
    patient.account_id = None
    if relation := (log.detail or {}).get("relation"):
        patient.relation = Relation(relation)
    audit.log(db, actor, "unlink_patient", "patient", patient.id, {"account_id": account_id})
    db.flush()
    return get_patient(db, actor, patient.id)


def _find_patient(db: Session, patient_id: str, *, lock: bool = False) -> Patient:
    statement = select(Patient).where(Patient.id == patient_id, Patient.deleted_at.is_(None))
    patient = db.scalars(statement.with_for_update() if lock else statement).one_or_none()
    if patient is None:
        raise AppError(ErrorCode.NOT_FOUND, "Không tìm thấy hồ sơ người bệnh.")
    return patient


# --- Tiếp nhận và khám -------------------------------------------------------


def book_at_counter(db: Session, actor: Actor, body: CounterBookingIn) -> StaffAppointment:
    if body.patient_id:
        patient = _find_patient(db, body.patient_id, lock=True)
        if patient.account_id:
            booking.lock_account(db, patient.account_id)
            # Trong lúc chờ khóa, người bệnh có thể vừa xóa tài khoản.
            db.refresh(patient)
            if patient.deleted_at:
                raise AppError(ErrorCode.NOT_FOUND)
        now = clock.now(db)
    else:
        now = clock.now(db)
        new = body.new_patient
        patient = Patient(
            full_name=new.full_name,
            relation=Relation.self,
            dob=new.dob,
            gender=new.gender,
            phone=new.phone,
            bhyt_masked=mask_bhyt(new.bhyt_number),
            created_by=actor.id,
            created_at=now,
        )
        if patient.dob > clock.to_vn(now).date():
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                details={"fields": {"new_patient.dob": "Ngày sinh không được ở tương lai"}},
            )
        db.add(patient)
        db.flush()
    appointment = booking.book_directly(
        db,
        actor,
        patient,
        body.doctor_id,
        body.starts_at,
        now,
        reason=body.reason,
        use_bhyt=body.use_bhyt,
    )
    audit.log(db, actor, "book_appointment", "appointment", appointment.id)
    return _present(db, actor, [appointment], now)[0]


def _check_in_error(appointment: Appointment, now: datetime, wait: timedelta) -> AppError | None:
    details = {"starts_at": appointment.starts_at}
    if clock.to_vn(appointment.starts_at).date() != clock.to_vn(now).date():
        return AppError(ErrorCode.CHECKIN_WRONG_DAY, details=details)
    if now > appointment.starts_at + wait:
        return AppError(ErrorCode.CHECKIN_TOO_LATE, details=details)
    return None


def _require_status(appointment: Appointment, *allowed: AppointmentStatus) -> None:
    if appointment.status not in allowed:
        raise AppError(ErrorCode.INVALID_STATE, details={"status": appointment.status})


def check_in(db: Session, actor: Actor, value: str) -> StaffAppointment:
    """`value` là mã lịch hẹn, hoặc nội dung mã QR (có hay không có tiền tố ANTAM:)."""
    value = value.strip()
    if value.upper().startswith(QR_PREFIX):
        value = value[len(QR_PREFIX) :].strip()
    appointment = booking.lock_appointment(
        db, or_(Appointment.qr_token == value, Appointment.code == value.upper())
    )
    now = clock.now(db)
    _require_status(appointment, AppointmentStatus.confirmed)
    if error := _check_in_error(appointment, now, booking.no_show_wait(db)):
        raise error
    appointment.status = AppointmentStatus.checked_in
    appointment.checked_in_at = appointment.updated_at = now
    # Bệnh viện vẫn nhận khám nên không còn gì phải xử lý.
    appointment.needs_action_reason = appointment.needs_action_at = None
    booking.add_event(
        db,
        appointment,
        EventType.checked_in,
        now,
        actor=actor,
        from_status=AppointmentStatus.confirmed,
    )
    audit.log(db, actor, "check_in", "appointment", appointment.id)
    db.flush()
    return _present(db, actor, [appointment], now)[0]


def restore_arrival(db: Session, actor: Actor, code: str, reason: str) -> StaffAppointment:
    """Người bệnh đã đến nhưng bị tính vắng: đưa lại thành "Đã đến", chỉ trong ngày hẹn."""
    appointment = booking.lock_appointment(db, *_visible(actor, code))
    now = clock.now(db)
    _require_status(appointment, AppointmentStatus.no_show)
    if clock.to_vn(appointment.starts_at).date() != clock.to_vn(now).date():
        raise AppError(ErrorCode.CHECKIN_WRONG_DAY, details={"starts_at": appointment.starts_at})
    appointment.status = AppointmentStatus.checked_in
    appointment.checked_in_at = appointment.updated_at = now
    appointment.no_show_excused_at = None
    booking.add_event(
        db,
        appointment,
        EventType.checked_in,
        now,
        actor=actor,
        from_status=AppointmentStatus.no_show,
    )
    audit.log(db, actor, "restore_arrival", "appointment", appointment.id, {"reason": reason})
    db.flush()
    _release_booking_lock(db, appointment, now)
    return _present(db, actor, [appointment], now)[0]


def excuse_no_show(db: Session, actor: Actor, code: str, reason: str) -> StaffAppointment:
    """Gỡ lần vắng đánh nhầm: lịch vẫn là vắng mặt nhưng không tính vào khóa đặt lịch."""
    appointment = booking.lock_appointment(db, *_visible(actor, code))
    now = clock.now(db)
    _require_status(appointment, AppointmentStatus.no_show)
    if appointment.no_show_excused_at is None:
        appointment.no_show_excused_at = appointment.updated_at = now
        audit.log(db, actor, "excuse_no_show", "appointment", appointment.id, {"reason": reason})
        db.flush()
        _release_booking_lock(db, appointment, now)
    return _present(db, actor, [appointment], now)[0]


def _release_booking_lock(db: Session, appointment: Appointment, now: datetime) -> None:
    """Bớt một lần vắng mà lần khóa đang chạy không còn đủ số thì mở khóa."""
    if not appointment.account_id:
        return
    # `lock_appointment` đã khóa dòng tài khoản.
    account = db.get_one(Account, appointment.account_id)
    until = account.booking_locked_until
    if not until or until <= now:
        return
    policy = settings_store.get_group(db, "booking")
    # Lần khóa được đặt lúc `until - số ngày khóa`, xét các lần vắng trong cửa sổ trước đó.
    since = until - timedelta(days=policy["no_show_lock_days"] + policy["no_show_lock_window_days"])
    count = db.scalar(
        select(func.count()).where(
            Appointment.account_id == account.id,
            Appointment.status == AppointmentStatus.no_show,
            Appointment.no_show_excused_at.is_(None),
            Appointment.starts_at >= since,
        )
    )
    if count >= policy["no_show_lock_count"]:
        return
    account.booking_locked_until = None
    notifications.notify(
        db,
        account.id,
        "booking_unlocked",
        "Đã mở lại đặt lịch",
        "Bệnh viện đã gỡ một lần vắng mặt tính nhầm, bạn có thể đặt lịch lại.",
        None,
        f"booking_unlocked:{appointment.id}",
    )


def cancel_visit(db: Session, actor: Actor, code: str, reason: str) -> StaffAppointment:
    """Bệnh viện hủy hộ: không xét hạn 4 giờ, người bệnh có tài khoản được báo như khi tự hủy."""
    appointment = booking.lock_appointment(db, *_visible(actor, code))
    now = clock.now(db)
    if appointment.status != AppointmentStatus.cancelled:
        # Đã đến rồi bỏ về cũng hủy được, nếu không hàng đợi giữ tên họ mãi.
        _require_status(appointment, AppointmentStatus.confirmed, AppointmentStatus.checked_in)
        booking.apply_cancel(db, actor, appointment, reason, now)
        audit.log(db, actor, "cancel_appointment", "appointment", appointment.id)
        if appointment.account_id:
            account = db.get_one(Account, appointment.account_id)
            booking.announce(db, account, appointment, MailKind.booking_cancelled, now)
    return _present(db, actor, [appointment], now)[0]


def reschedule_visit(
    db: Session, actor: Actor, code: str, body: RescheduleVisitIn
) -> StaffAppointment:
    appointment, now, moved = booking.reschedule_directly(
        db, actor, code, body.starts_at, body.reason
    )
    if moved:
        audit.log(db, actor, "reschedule_appointment", "appointment", appointment.id)
    return _present(db, actor, [appointment], now)[0]


def start_visit(db: Session, actor: Actor, code: str) -> StaffAppointment:
    appointment = booking.lock_appointment(db, *_visible(actor, code))
    now = clock.now(db)
    _require_status(appointment, AppointmentStatus.checked_in)
    doctor_id = appointment.doctor_id
    if _current_code(db, doctor_id):
        raise _doctor_busy(db, doctor_id)
    try:
        with db.begin_nested():
            appointment.status = AppointmentStatus.in_progress
            appointment.started_at = appointment.updated_at = now
    except IntegrityError as error:
        # Lễ tân và bác sĩ gọi hai người vào cùng lúc.
        if error.orig.diag.constraint_name != "uq_appointments_doctor_in_progress":
            raise
        raise _doctor_busy(db, doctor_id) from error
    booking.add_event(
        db,
        appointment,
        EventType.started,
        now,
        actor=actor,
        from_status=AppointmentStatus.checked_in,
    )
    db.flush()
    return _present(db, actor, [appointment], now)[0]


def _current_code(db: Session, doctor_id: str) -> str | None:
    return db.scalar(
        select(Appointment.code).where(
            Appointment.doctor_id == doctor_id,
            Appointment.status == AppointmentStatus.in_progress,
        )
    )


def _doctor_busy(db: Session, doctor_id: str) -> AppError:
    return AppError(ErrorCode.DOCTOR_BUSY, details={"code": _current_code(db, doctor_id)})


def save_note(db: Session, actor: Actor, code: str, note: str) -> StaffAppointment:
    appointment = booking.lock_appointment(db, *_visible(actor, code))
    now = clock.now(db)
    _require_status(appointment, AppointmentStatus.in_progress)
    appointment.doctor_note = note or None
    appointment.updated_at = now
    db.flush()
    return _present(db, actor, [appointment], now)[0]


def complete_visit(db: Session, actor: Actor, code: str, note: str) -> StaffAppointment:
    appointment = booking.lock_appointment(db, *_visible(actor, code))
    now = clock.now(db)
    _require_status(appointment, AppointmentStatus.in_progress)
    appointment.status = AppointmentStatus.completed
    appointment.doctor_note = note or None
    appointment.completed_at = appointment.updated_at = now
    booking.add_event(
        db,
        appointment,
        EventType.completed,
        now,
        actor=actor,
        from_status=AppointmentStatus.in_progress,
    )
    db.flush()
    if appointment.account_id:
        notifications.notify(
            db,
            appointment.account_id,
            "review_invite",
            "Bạn thấy buổi khám thế nào?",
            f"{appointment.patient.full_name} đã khám xong với "
            f"{appointment.doctor.display_name}. Hãy gửi đánh giá để giúp người bệnh khác.",
            f"{booking.appointment_link(appointment.code)}/danh-gia",
            f"review_invite:{appointment.id}",
        )
        visits.notify_result(db, appointment)
    return _present(db, actor, [appointment], now)[0]


def save_services(
    db: Session, actor: Actor, code: str, items: list[ServiceItemIn]
) -> StaffAppointment:
    appointment = booking.lock_appointment(db, *_visible(actor, code))
    payments.record_services(db, actor, appointment, items)
    return _present(db, actor, [appointment], clock.now(db))[0]


# --- Thu phí ------------------------------------------------------------------


UNPAID_WINDOW = timedelta(days=60)
UNPAID_LIMIT = 200


def locked_visit(actor: Actor, code: str):
    """Hàm khóa và trả lịch, để `payments` gọi lại trong từng giao dịch của nó."""
    return lambda db: booking.lock_appointment(db, *_visible(actor, code))


def list_billing(db: Session, actor: Actor, day: date | None, unpaid: bool = False) -> BillingList:
    """Lịch đã khám trong ngày, chưa thu xếp trước. `unpaid`: mọi lịch chưa thu gần đây."""
    now = clock.now(db)
    day = day or clock.to_vn(now).date()
    if unpaid:
        paid = select(Payment.appointment_id).where(Payment.status == PaymentStatus.paid)
        since = booking.day_bounds(clock.to_vn(now).date() - UNPAID_WINDOW)[0]
        wanted = (Appointment.starts_at >= since, Appointment.id.not_in(paid))
    else:
        # Kèm lịch ngày trước được thu trong ngày này, để còn in lại hoặc hủy phiếu thu nhầm.
        start, end = booking.day_bounds(day)
        collected = select(Payment.appointment_id).where(
            Payment.status == PaymentStatus.paid, Payment.paid_at >= start, Payment.paid_at < end
        )
        # Kèm ca ngày trước bác sĩ mới bấm hoàn thành trong ngày này.
        finished = and_(Appointment.completed_at >= start, Appointment.completed_at < end)
        wanted = (or_(and_(*_on_day(day)), finished, Appointment.id.in_(collected)),)
    appointments = db.scalars(
        select(Appointment)
        .options(*booking.WITH_PEOPLE)
        .where(*wanted, Appointment.status == AppointmentStatus.completed)
        .order_by(Appointment.completed_at, Appointment.id)
        .limit(UNPAID_LIMIT)
    ).all()
    audit.log_view(db, actor, "view_billing", "appointment", "unpaid" if unpaid else str(day))
    receipts = payments.latest(db, [item.id for item in appointments])
    items = []
    for appointment, out in zip(appointments, _present(db, actor, appointments, now), strict=True):
        receipt = receipts.get(appointment.id)
        amount = (
            receipt.amount
            if receipt and receipt.status in payments.ACTIVE
            else appointment.fee + payments.total(out.services)
        )
        items.append(
            BillingItem(
                appointment=out,
                amount=amount,
                payment=payments.payment_out(receipt) if receipt else None,
            )
        )
    items.sort(key=lambda item: item.appointment.payment_status == "paid")
    return BillingList(items=items, date=day, qr_enabled=settings.payos_enabled)


# --- Hàng đợi, lịch bác sĩ, lịch tuần ----------------------------------------


def get_queue(db: Session, actor: Actor, doctor_id: str | None) -> QueueOut:
    """Hàng đợi hôm nay của các bác sĩ có người khám."""
    now = clock.now(db)
    # Ca đang khám được lấy dù hẹn ngày nào, vì nó chặn bác sĩ gọi người tiếp theo.
    waiting_today = and_(
        *_on_day(clock.to_vn(now).date()),
        Appointment.status.in_((AppointmentStatus.checked_in, AppointmentStatus.confirmed)),
    )
    statement = (
        select(Appointment)
        .options(*booking.WITH_PEOPLE)
        .where(or_(Appointment.status == AppointmentStatus.in_progress, waiting_today))
        .order_by(Appointment.starts_at, Appointment.checked_in_at)
    )
    if doctor_id:
        statement = statement.where(Appointment.doctor_id == doctor_id)
    appointments = db.scalars(statement).all()
    outs = _present(db, actor, appointments, now)

    groups: dict[str, dict[AppointmentStatus, list[StaffAppointment]]] = defaultdict(
        lambda: defaultdict(list)
    )
    doctors: dict[str, Doctor] = {}
    for appointment, out in zip(appointments, outs, strict=True):
        groups[appointment.doctor_id][appointment.status].append(out)
        doctors[appointment.doctor_id] = appointment.doctor
    if doctor_id and doctor_id not in doctors:
        doctor = db.get(Doctor, doctor_id)
        if doctor is None:
            raise AppError(ErrorCode.NOT_FOUND)
        doctors[doctor_id] = doctor
    ordered = sorted(
        doctors.values(), key=lambda doctor: (doctor.department.sort_order, doctor.name, doctor.id)
    )
    audit.log_view(db, actor, "view_queue", "appointment", "queue")
    return QueueOut(
        items=[
            QueueItem(
                doctor=DoctorBrief.model_validate(doctor),
                current=next(iter(groups[doctor.id][AppointmentStatus.in_progress]), None),
                waiting=groups[doctor.id][AppointmentStatus.checked_in],
                remaining_confirmed=len(groups[doctor.id][AppointmentStatus.confirmed]),
            )
            for doctor in ordered
        ],
        server_now=now,
    )


def doctors_schedule(db: Session, day: date | None, department_id: str | None) -> DoctorsSchedule:
    day = day or clock.today(db)
    statement = (
        select(Doctor)
        .join(Department, Department.id == Doctor.department_id)
        .options(contains_eager(Doctor.department))
        .where(Doctor.active)
        .order_by(Department.sort_order, Doctor.name, Doctor.id)
    )
    if department_id:
        statement = statement.where(Doctor.department_id == department_id)
    doctors = db.scalars(statement).all()
    ids = [doctor.id for doctor in doctors]
    days = booking.list_days_bulk(db, ids, day, day)
    counts = {
        doctor_id: count
        for doctor_id, count in db.execute(
            select(Appointment.doctor_id, func.count())
            .where(
                Appointment.doctor_id.in_(ids),
                Appointment.status != AppointmentStatus.cancelled,
                *_on_day(day),
            )
            .group_by(Appointment.doctor_id)
        )
    }
    return DoctorsSchedule(
        date=day,
        items=[
            DoctorScheduleItem(
                doctor=DoctorBrief.model_validate(doctor),
                day=days[doctor.id][0],
                booked_count=counts.get(doctor.id, 0),
            )
            for doctor in doctors
        ],
    )


def my_week(db: Session, actor: Actor, date_from: date | None) -> MyWeek:
    """Bảy ngày từ `date_from`, mặc định từ thứ Hai của tuần này. Không kể lịch đã hủy."""
    now = clock.now(db)
    today = clock.to_vn(now).date()
    date_from = date_from or today - timedelta(days=today.weekday())
    date_to = date_from + timedelta(days=6)
    doctor_id = actor.doctor_id or ""
    appointments = db.scalars(
        select(Appointment)
        .options(*booking.WITH_PEOPLE)
        .where(
            Appointment.doctor_id == doctor_id,
            Appointment.status != AppointmentStatus.cancelled,
            Appointment.starts_at >= booking.day_bounds(date_from)[0],
            Appointment.starts_at < booking.day_bounds(date_to)[1],
        )
        .order_by(Appointment.starts_at)
    ).all()
    by_day: dict[date, list[StaffAppointment]] = defaultdict(list)
    for item in _present(db, actor, appointments, now):
        by_day[clock.to_vn(item.starts_at).date()].append(item)
    return MyWeek(
        from_date=date_from,
        to_date=date_to,
        days=[
            WeekDay(
                date=day.date,
                weekday=day.weekday,
                status=day.status,
                note=day.note,
                appointments=by_day[day.date],
            )
            for day in booking.list_days(db, doctor_id, date_from, date_to)
        ],
        server_now=now,
    )
