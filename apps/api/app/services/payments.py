"""Dịch vụ đã làm và phiếu thu.

Các hàm nhận `db` chưa mở giao dịch (`create_receipt`, `cancel_qr`, `refresh`) tự mở nhiều giao
dịch ngắn: không được gọi payOS khi đang giữ khóa dòng. Hàm còn lại không commit.
"""

import logging
import random
from collections import defaultdict
from collections.abc import Sequence
from datetime import timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import payos
from app.core import audit, clock
from app.core.config import settings
from app.core.errors import AppError, ErrorCode
from app.core.security import Actor
from app.enums import AppointmentStatus, PaymentMethod, PaymentStatus
from app.models import Appointment, AppointmentService, Payment, Service, new_id
from app.schemas.payment import (
    PaymentIn,
    PaymentOut,
    PaymentQr,
    PaymentView,
    ServiceItemIn,
    ServiceLine,
)
from app.services import notifications

logger = logging.getLogger("antam.payments")

# Phí khám đã lấy từ lịch hẹn, không cho bác sĩ chọn lại nhóm này.
EXAM_GROUP = "Khám bệnh"
FEE_NAME = "Phí khám"
QR_LIFETIME = timedelta(minutes=15)
CHECK_EVERY = timedelta(seconds=5)
# Quá lâu mà chưa có liên kết payOS thì coi như lần tạo đã hỏng giữa chừng.
CREATE_TIMEOUT = timedelta(minutes=1)
ACTIVE = (PaymentStatus.pending, PaymentStatus.paid)


def _invalid(field: str, message: str) -> AppError:
    return AppError(ErrorCode.VALIDATION_ERROR, message, {"fields": {field: message}})


# --- Đọc ---------------------------------------------------------------------


def service_lines(db: Session, appointment_ids: Sequence[str]) -> dict[str, list[ServiceLine]]:
    """Dịch vụ bác sĩ đã ghi, theo từng lịch."""
    rows = db.execute(
        select(AppointmentService, Service.price_from)
        .outerjoin(Service, Service.code == AppointmentService.service_code)
        .where(AppointmentService.appointment_id.in_(appointment_ids))
        .order_by(AppointmentService.name)
    )
    found: dict[str, list[ServiceLine]] = defaultdict(list)
    for row, price_from in rows:
        found[row.appointment_id].append(
            ServiceLine(
                service_code=row.service_code,
                name=row.name,
                price=row.price,
                quantity=row.quantity,
                price_from=bool(price_from),
            )
        )
    return found


def latest(db: Session, appointment_ids: Sequence[str]) -> dict[str, Payment]:
    """Phiếu đang hiệu lực của từng lịch; không có thì phiếu mới nhất."""
    rows = db.scalars(
        select(Payment)
        .where(Payment.appointment_id.in_(appointment_ids))
        .order_by(Payment.status.in_(ACTIVE), Payment.created_at, Payment.id)
    )
    return {row.appointment_id: row for row in rows}


def _fee_line(appointment: Appointment) -> ServiceLine:
    return ServiceLine(
        service_code=None, name=FEE_NAME, price=appointment.fee, quantity=1, price_from=False
    )


def total(lines: Sequence[ServiceLine]) -> int:
    return sum(line.price * line.quantity for line in lines)


def payment_out(payment: Payment) -> PaymentOut:
    qr = None
    if payment.status == PaymentStatus.pending and payment.qr_code:
        left = (payment.expires_at - clock.real_now()).total_seconds()
        qr = PaymentQr(
            qr_code=payment.qr_code,
            bin=payment.bin,
            account_number=payment.account_number,
            account_name=payment.account_name,
            description=payment.description,
            amount=payment.charge_amount,
            seconds_left=max(0, int(left)),
        )
    return PaymentOut(
        status=payment.status,
        method=payment.method,
        amount=payment.amount,
        note=payment.note,
        created_at=payment.created_at,
        paid_at=payment.paid_at,
        qr=qr,
    )


def view(db: Session, appointment: Appointment, *, for_patient: bool = False) -> PaymentView:
    payment = latest(db, [appointment.id]).get(appointment.id)
    if payment and payment.status in ACTIVE:
        lines = [ServiceLine(**item) for item in payment.items]
        amount = payment.amount
    elif for_patient:
        # Chưa lập phiếu thì người bệnh chưa thấy gì.
        lines, amount = [], 0
    else:
        lines = [_fee_line(appointment), *service_lines(db, [appointment.id])[appointment.id]]
        amount = total(lines)
    return PaymentView(
        code=appointment.code,
        patient_name=appointment.patient.full_name,
        use_bhyt=appointment.use_bhyt,
        lines=lines,
        amount=amount,
        payment=payment_out(payment) if payment else None,
        qr_enabled=settings.payos_enabled,
        can_void=not for_patient and _can_void(db, payment),
    )


def _can_void(db: Session, payment: Payment | None) -> bool:
    return bool(
        payment
        and payment.status == PaymentStatus.paid
        and payment.method == PaymentMethod.cash
        and clock.to_vn(payment.paid_at).date() == clock.today(db)
    )


def _notify(db: Session, appointment: Appointment, payment: Payment, event: str) -> None:
    """Báo người bệnh có tài khoản; mỗi sự việc của một phiếu chỉ báo một lần."""
    if not appointment.account_id:
        return
    money = f"{payment.amount:,}".replace(",", ".") + "đ"
    title, body = {
        "pending": ("Có phiếu thu chờ thanh toán", f"Lịch {appointment.code}: {money}."),
        "paid": ("Đã nhận thanh toán", f"Lịch {appointment.code}: đã thu {money}."),
        "void": ("Phiếu thu đã được hủy", f"Lịch {appointment.code}: phiếu {money} đã hủy."),
    }[event]
    notifications.notify(
        db,
        appointment.account_id,
        "payment",
        title,
        body,
        f"/tai-khoan/lich-hen/{appointment.code}",
        f"payment:{payment.id}:{event}",
    )


def void_cash(db: Session, actor: Actor, appointment: Appointment, reason: str) -> PaymentView:
    """Hủy phiếu tiền mặt bấm nhầm. Nơi gọi đã khóa lịch."""
    payment = latest(db, [appointment.id]).get(appointment.id)
    if not _can_void(db, payment):
        raise AppError(ErrorCode.INVALID_STATE, details={"status": payment and payment.status})
    payment.status = PaymentStatus.cancelled
    note = f"Hủy phiếu đã thu: {reason}"
    payment.note = f"{payment.note} · {note}" if payment.note else note
    audit.log(db, actor, "void_payment", "appointment", appointment.id)
    db.flush()
    _notify(db, appointment, payment, "void")
    return view(db, appointment)


# --- Bác sĩ ghi dịch vụ ------------------------------------------------------


def can_edit_services(appointment: Appointment, payment: Payment | None) -> bool:
    open_states = (AppointmentStatus.in_progress, AppointmentStatus.completed)
    return appointment.status in open_states and (not payment or payment.status not in ACTIVE)


def record_services(
    db: Session, actor: Actor, appointment: Appointment, items: Sequence[ServiceItemIn]
) -> None:
    """Thay toàn bộ danh sách. Nơi gọi đã khóa lịch."""
    payment = latest(db, [appointment.id]).get(appointment.id)
    if not can_edit_services(appointment, payment):
        raise AppError(ErrorCode.INVALID_STATE, details={"status": appointment.status})
    codes = [item.service_code for item in items]
    if len(set(codes)) != len(codes):
        raise _invalid("items", "Một dịch vụ bị chọn hai lần")
    services = {row.code: row for row in db.scalars(select(Service).where(Service.code.in_(codes)))}
    if any(code not in services or services[code].group_name == EXAM_GROUP for code in codes):
        raise _invalid("items", "Có dịch vụ không chọn được")
    db.execute(
        delete(AppointmentService).where(AppointmentService.appointment_id == appointment.id)
    )
    now = clock.now(db)
    db.add_all(
        AppointmentService(
            id=new_id(),
            appointment_id=appointment.id,
            service_code=item.service_code,
            name=services[item.service_code].name,
            price=services[item.service_code].price,
            quantity=item.quantity,
            created_by=actor.id,
            created_at=now,
        )
        for item in items
    )
    audit.log(db, actor, "record_services", "appointment", appointment.id)
    db.flush()


# --- Lập, hủy, đối soát phiếu ------------------------------------------------


def _priced_lines(
    db: Session, appointment: Appointment, prices: dict[str, int]
) -> list[ServiceLine]:
    lines = [_fee_line(appointment), *service_lines(db, [appointment.id])[appointment.id]]
    wrong = set(prices)
    for line in lines:
        if line.service_code in prices:
            price = prices[line.service_code]
            if not line.price_from or price < line.price:
                raise _invalid("prices", f"Giá của {line.name} không hợp lệ")
            line.price = price
            wrong.discard(line.service_code)
    if wrong:
        raise _invalid("prices", "Có dịch vụ không nằm trong phiếu")
    return lines


def _new_order_code() -> int:
    # Theo giờ thật nên không lặp lại sau demo-reset; payOS từ chối mã đã dùng.
    return int(clock.real_now().timestamp() * 1000) * 100 + random.randrange(100)


def _new_receipt(db: Session, actor: Actor, appointment: Appointment, body: PaymentIn) -> Payment:
    if appointment.status != AppointmentStatus.completed:
        raise AppError(ErrorCode.INVALID_STATE, details={"status": appointment.status})
    lines = _priced_lines(db, appointment, body.prices)
    amount = total(lines)
    note = (body.note or "").strip() or None
    if appointment.use_bhyt:
        if body.bhyt_amount is None or not note:
            raise _invalid("bhyt_amount", "Lịch BHYT cần số tiền người bệnh trả và ghi chú")
        amount = body.bhyt_amount
    elif body.bhyt_amount is not None:
        raise _invalid("bhyt_amount", "Lịch này không dùng BHYT")
    now = clock.now(db)
    cash = body.method == PaymentMethod.cash
    payment = Payment(
        id=new_id(),
        appointment_id=appointment.id,
        items=[line.model_dump() for line in lines],
        amount=amount,
        charge_amount=amount,
        method=body.method,
        status=PaymentStatus.paid if cash else PaymentStatus.pending,
        note=note,
        paid_at=now if cash else None,
        created_by=actor.id,
        created_at=now,
    )
    if not cash:
        if not settings.payos_enabled:
            raise _invalid("method", "Chưa cấu hình thanh toán QR")
        if amount <= 0:
            raise _invalid("method", "Số tiền bằng 0 thì không tạo được mã QR")
        payment.charge_amount = settings.payos_test_amount or amount
        payment.order_code = _new_order_code()
        payment.description = f"AT{payment.order_code % 10_000_000:07d}"
        payment.expires_at = clock.real_now() + QR_LIFETIME
    db.add(payment)
    db.flush()
    audit.log(db, actor, "create_payment", "appointment", appointment.id)
    _notify(db, appointment, payment, "paid" if cash else "pending")
    return payment


def create_receipt(db: Session, actor: Actor, find: Any, body: PaymentIn) -> PaymentView:
    """`find(db)` khóa và trả lịch hẹn. Đang có QR chờ mà xin QR nữa thì trả lại phiếu cũ."""
    with db.begin():
        appointment = find(db)
        current = latest(db, [appointment.id]).get(appointment.id)
        if current and current.status in ACTIVE:
            if current.status == PaymentStatus.pending and body.method == PaymentMethod.qr:
                return view(db, appointment)
            raise AppError(ErrorCode.INVALID_STATE, details={"status": current.status})
        payment = _new_receipt(db, actor, appointment, body)
        if payment.method == PaymentMethod.cash:
            return view(db, appointment)
        payment_id, order_code = payment.id, payment.order_code
        amount, description = payment.charge_amount, payment.description
        expires_at, code = int(payment.expires_at.timestamp()), appointment.code

    try:
        link = payos.create_link(
            order_code,
            amount,
            description,
            f"{settings.web_origin}/tai-khoan/lich-hen/{code}",
            expires_at,
        )
    except payos.PayosError as error:
        logger.warning("Không tạo được liên kết payOS: %s", error)
        with db.begin():
            _lock(db, payment_id).status = PaymentStatus.cancelled
        raise AppError(ErrorCode.PAYMENT_UNAVAILABLE) from error

    with db.begin():
        payment = _lock(db, payment_id)
        payment.payment_link_id = link.get("paymentLinkId")
        payment.qr_code = link.get("qrCode")
        payment.bin = link.get("bin")
        payment.account_number = link.get("accountNumber")
        payment.account_name = link.get("accountName")
        payment.description = link.get("description") or payment.description
        db.flush()
        return view(db, find(db))


def _lock(db: Session, payment_id: str) -> Payment:
    return db.scalars(
        select(Payment)
        .where(Payment.id == payment_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def _settle(db: Session, payment_id: str, link: dict[str, Any]) -> None:
    """Ghi trạng thái payOS trả về. Gọi lại nhiều lần không đổi kết quả."""
    payment = _lock(db, payment_id)
    if payment.status != PaymentStatus.pending:
        return
    status = link.get("status")
    if status == "PAID" and link.get("amountPaid", 0) >= payment.charge_amount:
        payment.status = PaymentStatus.paid
        payment.paid_at = clock.now(db)
        _notify(db, db.get_one(Appointment, payment.appointment_id), payment, "paid")
    elif status == "CANCELLED":
        payment.status = PaymentStatus.cancelled
    elif status == "EXPIRED" or payment.expires_at <= clock.real_now():
        payment.status = PaymentStatus.expired
        if received := link.get("amountPaid"):
            logger.warning("Phiếu %s hết hạn nhưng đã nhận %s đồng", payment.id, received)


def refresh(db: Session, payment_id: str, *, force: bool = False) -> None:
    """Hỏi payOS về một phiếu QR đang chờ, tối đa 5 giây một lần. Lỗi mạng thì để lần sau."""
    with db.begin():
        payment = _lock(db, payment_id)
        now = clock.real_now()
        if payment.status != PaymentStatus.pending:
            return
        if not payment.qr_code:
            if payment.expires_at - QR_LIFETIME + CREATE_TIMEOUT <= now:
                payment.status = PaymentStatus.cancelled
            return
        if not force and payment.checked_at and now - payment.checked_at < CHECK_EVERY:
            return
        payment.checked_at = now
        order_code = payment.order_code

    if not settings.payos_enabled:
        return
    try:
        link = payos.get_link(order_code)
    except payos.PayosError as error:
        logger.warning("Không đọc được trạng thái payOS: %s", error)
        return
    with db.begin():
        _settle(db, payment_id, link)


def pending_id(db: Session, appointment_id: str) -> str | None:
    return db.scalar(
        select(Payment.id).where(
            Payment.appointment_id == appointment_id, Payment.status == PaymentStatus.pending
        )
    )


def refresh_appointment(db: Session, find: Any) -> None:
    with db.begin():
        payment_id = pending_id(db, find(db).id)
    if payment_id:
        refresh(db, payment_id)


def cancel_qr(db: Session, actor: Actor, find: Any) -> PaymentView:
    """Hủy mã QR đang chờ. payOS báo đã trả thì ghi đã thu, không hủy."""
    with db.begin():
        appointment = find(db)
        payment_id = pending_id(db, appointment.id)
        if payment_id is None:
            return view(db, appointment)
        payment = db.get_one(Payment, payment_id)
        order_code, has_link = payment.order_code, payment.qr_code is not None

    link = None
    if has_link:
        try:
            link = payos.get_link(order_code)
            if link.get("status") == "PENDING":
                link = payos.cancel_link(order_code)
        except payos.PayosError as error:
            logger.warning("Không hủy được liên kết payOS: %s", error)
            raise AppError(ErrorCode.PAYMENT_UNAVAILABLE) from error

    with db.begin():
        if link:
            _settle(db, payment_id, link)
        payment = _lock(db, payment_id)
        if payment.status == PaymentStatus.pending:
            payment.status = PaymentStatus.cancelled
        appointment = find(db)
        audit.log(db, actor, "cancel_payment", "appointment", appointment.id)
        db.flush()
        return view(db, appointment)


def pending_qr(db: Session, limit: int) -> Sequence[str]:
    """Phiếu QR đang chờ, để worker đối soát."""
    return db.scalars(
        select(Payment.id)
        .where(Payment.status == PaymentStatus.pending)
        .order_by(Payment.checked_at.nulls_first())
        .limit(limit)
    ).all()
