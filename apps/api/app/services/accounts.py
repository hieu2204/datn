"""Quản trị tài khoản: tạo nhân viên, khóa, mở, cấp mật khẩu tạm và đọc nhật ký thao tác."""

import secrets
from collections.abc import Sequence
from datetime import timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core import audit, clock, rate_limit
from app.core.errors import AppError, ErrorCode
from app.core.masking import mask_phone
from app.core.security import Actor, hash_password, revoke_sessions
from app.core.text import fold
from app.enums import AccountStatus, AppointmentStatus, Role
from app.models import Account, Appointment, AuditLog, Doctor, SlotClaim, new_id
from app.schemas.admin_accounts import (
    AccountUpdate,
    AdminAccount,
    AdminAccountPage,
    AuditItem,
    AuditPage,
    StaffAccountCreate,
    TemporaryPassword,
)
from app.schemas.base import PageParams
from app.services.account_removal import REMOVED_DOMAIN
from app.services.auth import LOGIN_WINDOW, login_key
from app.services.catalog import count_rows, invalid
from app.services.staff import folded_sql

# Bỏ các ký tự dễ đọc nhầm (0/O, 1/l/I) vì mật khẩu tạm thường được đọc hoặc chép tay.
LETTERS, DIGITS = "abcdefghjkmnpqrstuvwxyz", "23456789"
# Mật khẩu tạm hay được gửi qua tin nhắn; để lâu thì ai đọc lại tin cũng vào được.
TEMPORARY_PASSWORD_TTL = timedelta(hours=72)


def new_temporary_password() -> str:
    """Ba nhóm bốn ký tự, luôn có cả chữ và số."""
    while True:
        groups = ["".join(secrets.choice(LETTERS + DIGITS) for _ in range(4)) for _ in range(3)]
        password = "-".join(groups)
        if any(char in DIGITS for char in password) and any(char in LETTERS for char in password):
            return password


# --- Đọc ----------------------------------------------------------------------


def _present(db: Session, actor: Actor, accounts: Sequence[Account]) -> list[AdminAccount]:
    now = clock.now(db)
    doctor_names = dict(
        db.execute(
            select(Doctor.id, Doctor.display_name).where(
                Doctor.id.in_({item.doctor_id for item in accounts if item.doctor_id})
            )
        ).all()
    )
    upcoming = dict(
        db.execute(
            select(Appointment.account_id, func.count())
            .where(
                Appointment.account_id.in_([item.id for item in accounts]),
                Appointment.status == AppointmentStatus.confirmed,
                Appointment.starts_at > now,
            )
            .group_by(Appointment.account_id)
        ).all()
    )
    return [
        AdminAccount(
            id=item.id,
            email=item.email,
            full_name=item.full_name,
            phone_masked=mask_phone(item.phone),
            role=item.role,
            doctor_id=item.doctor_id,
            doctor_name=doctor_names.get(item.doctor_id),
            status=item.status,
            must_change_password=item.must_change_password,
            booking_locked_until=(
                item.booking_locked_until
                if item.booking_locked_until and item.booking_locked_until > now
                else None
            ),
            upcoming_count=upcoming.get(item.id, 0),
            last_login_at=item.last_login_at,
            created_at=item.created_at,
            is_self=item.id == actor.id,
        )
        for item in accounts
    ]


def list_accounts(
    db: Session,
    actor: Actor,
    q: str | None,
    role: Role | None,
    status: AccountStatus | None,
    paging: PageParams,
) -> AdminAccountPage:
    statement = select(Account)
    if q and (words := q.strip().lower()):
        statement = statement.where(
            or_(
                Account.email.contains(words, autoescape=True),
                folded_sql(Account.full_name).contains(fold(words), autoescape=True),
            )
        )
    if role:
        statement = statement.where(Account.role == role)
    if status:
        statement = statement.where(Account.status == status)
    accounts = db.scalars(
        statement.order_by(Account.role, Account.full_name, Account.id)
        .offset(paging.offset)
        .limit(paging.page_size)
    ).all()
    return AdminAccountPage(
        items=_present(db, actor, accounts),
        total=count_rows(db, statement),
        page=paging.page,
        page_size=paging.page_size,
    )


# --- Ghi ----------------------------------------------------------------------


def _lock(db: Session, account_id: str) -> Account:
    account = db.scalar(select(Account).where(Account.id == account_id).with_for_update())
    if account is None:
        raise AppError(ErrorCode.NOT_FOUND)
    return account


def _one(db: Session, actor: Actor, account: Account) -> AdminAccount:
    db.flush()
    return _present(db, actor, [account])[0]


def _check_doctor(db: Session, role: Role, doctor_id: str | None) -> None:
    if role != Role.doctor:
        if doctor_id:
            raise invalid("doctor_id", "Chỉ tài khoản bác sĩ mới gắn với hồ sơ bác sĩ")
        return
    if not doctor_id:
        raise invalid("doctor_id", "Hãy chọn hồ sơ bác sĩ")
    # Khóa hồ sơ bác sĩ để hai quản trị viên không cùng gắn một bác sĩ.
    if db.scalar(select(Doctor.id).where(Doctor.id == doctor_id).with_for_update()) is None:
        raise invalid("doctor_id", "Không tìm thấy bác sĩ này")
    if db.scalar(select(Account.id).where(Account.doctor_id == doctor_id)):
        raise invalid("doctor_id", "Bác sĩ này đã có tài khoản")


def create_staff(db: Session, actor: Actor | None, body: StaffAccountCreate) -> tuple[Account, str]:
    """`actor` là None khi tạo quản trị viên đầu tiên bằng dòng lệnh."""
    role = Role(body.role)
    # Cùng khóa với đăng ký và gửi mã, để email không bị hai nơi tạo cùng lúc.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"otp:{body.email}", 0))))
    if db.scalar(select(Account.id).where(Account.email == body.email)):
        raise invalid("email", "Email này đã có tài khoản")
    _check_doctor(db, role, body.doctor_id)
    password = new_temporary_password()
    now = clock.now(db)
    account = Account(
        id=new_id(),
        email=body.email,
        password_hash=hash_password(password),
        full_name=body.full_name,
        phone=body.phone,
        role=role,
        doctor_id=body.doctor_id,
        status=AccountStatus.active,
        email_verified_at=now,
        must_change_password=True,
        temporary_password_expires_at=clock.real_now() + TEMPORARY_PASSWORD_TTL,
        created_at=now,
    )
    db.add(account)
    db.flush()
    audit.log(db, actor or Actor.of(account), "account.create", "account", account.id)
    return account, password


def create_account(db: Session, actor: Actor, body: StaffAccountCreate) -> TemporaryPassword:
    account, password = create_staff(db, actor, body)
    return TemporaryPassword(account=_one(db, actor, account), temporary_password=password)


def update_account(db: Session, actor: Actor, account_id: str, body: AccountUpdate) -> AdminAccount:
    account = _lock(db, account_id)
    for name, value in body.model_dump(exclude_unset=True).items():
        setattr(account, name, value)
    audit.log(db, actor, "account.update", "account", account.id)
    return _one(db, actor, account)


def disable_account(db: Session, actor: Actor, account_id: str) -> AdminAccount:
    if account_id == actor.id:
        raise AppError(ErrorCode.FORBIDDEN, "Bạn không thể tự khóa tài khoản của mình.")
    # Khóa mọi quản trị viên theo thứ tự rồi xem lại người gọi: hai người khóa lẫn nhau cùng lúc
    # thì người sau bị từ chối, nên luôn còn ít nhất một quản trị viên hoạt động.
    admins = db.scalars(
        select(Account)
        .where(or_(Account.role == Role.admin, Account.id == account_id))
        .order_by(Account.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    by_id = {item.id: item for item in admins}
    if actor.id not in by_id or by_id[actor.id].status != AccountStatus.active:
        raise AppError(ErrorCode.FORBIDDEN)
    account = by_id.get(account_id)
    if account is None:
        raise AppError(ErrorCode.NOT_FOUND)
    if account.status != AccountStatus.disabled:
        account.status = AccountStatus.disabled
        # Không xóa phiên thì lúc mở khóa các phiên cũ sống lại.
        revoke_sessions(db, account.id)
        db.execute(
            delete(SlotClaim).where(
                SlotClaim.account_id == account.id, SlotClaim.expires_at.is_not(None)
            )
        )
        audit.log(db, actor, "account.disable", "account", account.id)
    return _one(db, actor, account)


def enable_account(db: Session, actor: Actor, account_id: str) -> AdminAccount:
    account = _lock(db, account_id)
    if account.email.endswith(REMOVED_DOMAIN):
        raise AppError(ErrorCode.INVALID_STATE, "Tài khoản này đã được chủ xóa, không mở lại được.")
    if account.status == AccountStatus.disabled:
        # Chưa từng xác thực email thì quay về bước chờ xác thực, không được bỏ qua.
        verified = account.email_verified_at is not None
        account.status = AccountStatus.active if verified else AccountStatus.pending
        audit.log(db, actor, "account.enable", "account", account.id)
    return _one(db, actor, account)


def reset_staff_password(db: Session, actor: Actor, account_id: str) -> TemporaryPassword:
    account = _lock(db, account_id)
    if account.role == Role.patient:
        raise AppError(ErrorCode.FORBIDDEN, "Bệnh nhân tự đặt lại mật khẩu bằng mã gửi qua email.")
    if account.id == actor.id:
        raise AppError(ErrorCode.FORBIDDEN, "Hãy dùng trang Đổi mật khẩu cho tài khoản của bạn.")
    password = new_temporary_password()
    account.password_hash = hash_password(password)
    account.must_change_password = True
    account.temporary_password_expires_at = clock.real_now() + TEMPORARY_PASSWORD_TTL
    revoke_sessions(db, account.id)
    rate_limit.clear(db, login_key(account.email), LOGIN_WINDOW)
    audit.log(db, actor, "account.reset_password", "account", account.id)
    return TemporaryPassword(account=_one(db, actor, account), temporary_password=password)


def unlock_booking(db: Session, actor: Actor, account_id: str) -> AdminAccount:
    account = _lock(db, account_id)
    if account.booking_locked_until:
        account.booking_locked_until = None
        audit.log(db, actor, "account.unlock_booking", "account", account.id)
    return _one(db, actor, account)


# --- Nhật ký thao tác ---------------------------------------------------------


def list_audit(
    db: Session, entity: str | None, actor_id: str | None, days: int, paging: PageParams
) -> AuditPage:
    since = clock.real_now() - timedelta(days=days)
    statement = select(AuditLog).where(AuditLog.created_at >= since)
    if entity:
        statement = statement.where(AuditLog.entity == entity)
    if actor_id:
        statement = statement.where(AuditLog.actor_id == actor_id)
    logs = db.scalars(
        statement.order_by(AuditLog.created_at.desc(), AuditLog.id)
        .offset(paging.offset)
        .limit(paging.page_size)
    ).all()
    wanted = {log.actor_id for log in logs}
    wanted |= {log.entity_id for log in logs if log.entity == "account"}
    people = {
        item.id: item
        for item in db.scalars(select(Account).where(Account.id.in_(wanted)))
        if item.role != Role.patient
    }
    doctor_ids = {log.entity_id for log in logs if log.entity == "doctor"}
    doctors = dict(
        db.execute(select(Doctor.id, Doctor.display_name).where(Doctor.id.in_(doctor_ids))).all()
    )

    def target(log: AuditLog) -> str | None:
        if log.entity == "account":
            return people[log.entity_id].full_name if log.entity_id in people else None
        return doctors.get(log.entity_id) if log.entity == "doctor" else None

    return AuditPage(
        items=[
            AuditItem(
                id=log.id,
                at=log.created_at,
                actor_id=log.actor_id,
                actor_name=people[log.actor_id].full_name if log.actor_id in people else None,
                actor_role=log.actor_role,
                action=log.action,
                entity=log.entity,
                entity_id=log.entity_id,
                target_name=target(log),
                detail=log.detail,
            )
            for log in logs
        ],
        total=count_rows(db, statement),
        page=paging.page,
        page_size=paging.page_size,
    )
