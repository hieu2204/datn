"""Đưa CSDL về trạng thái đầu buổi demo (hợp đồng mục 12)."""

from datetime import date, datetime, time, timedelta
from math import ceil

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.settings_store import SLOT_MINUTES
from app.enums import (
    AppointmentStatus,
    Channel,
    EventType,
    PaymentMethod,
    PaymentStatus,
    Role,
)
from app.models import (
    Account,
    AiUsage,
    Appointment,
    AppointmentEvent,
    AppointmentService,
    Base,
    BookingCounter,
    Doctor,
    DoctorLeave,
    Patient,
    Payment,
    Service,
    SlotClaim,
    VisitResult,
    new_id,
)
from app.schemas.payment import ServiceLine
from app.seed import loader
from app.seed.timeline import VN_TZ, Calendar, Plan, Planned, build
from app.services import payments

SLOT = timedelta(minutes=SLOT_MINUTES)
NO_SHOW_AFTER = timedelta(minutes=30)
LOCK = timedelta(days=30)

# Lượt khám có kết quả và phiếu thu để demo. Dữ liệu giả, không phải bệnh án thật.
# (người khám, bác sĩ, giờ, cách trả, lý do, chẩn đoán, dặn dò, dịch vụ, thuốc)
DEMO_VISITS = (
    (
        "p-du", "le-minh", "08:15", "cash", "Đau đầu, chóng mặt",
        "Tăng huyết áp độ 1", "Giảm muối, đo huyết áp mỗi sáng, tái khám sau 1 tháng.",
        ("XN-CTM", "XN-GLU"), (("Amlodipin 5mg", "1 viên buổi sáng", "30 viên"),),
    ),
    (
        "p-khoa", "le-minh", "08:45", "qr", "Mệt mỏi, khát nước nhiều",
        "Theo dõi rối loạn đường huyết", "Nhịn ăn sáng để xét nghiệm lại sau 2 tuần.",
        ("XN-GLU", "XN-HBA1C"), (),
    ),
    (
        "p-du-con", "nguyen-lan", "14:15", "cash", "Bé sốt, ho 2 ngày",
        "Viêm mũi họng cấp", "Cho bé uống nhiều nước, khám lại nếu sốt quá 3 ngày.",
        ("XN-CTM",), (("Paracetamol 250mg", "1 gói khi sốt trên 38,5 độ", "10 gói"),),
    ),
    (
        "p-khoa", "le-minh", "09:15", "cash", "Tái khám huyết áp",
        "Huyết áp ổn định", "Tiếp tục đơn cũ, tập thể dục đều.",
        (), (("Amlodipin 5mg", "1 viên buổi sáng", "30 viên"),),
    ),
    (
        "p-du-con", "nguyen-lan", "15:15", "qr", "Bé biếng ăn",
        "Rối loạn tiêu hóa nhẹ", "Chia nhỏ bữa ăn, theo dõi cân nặng hằng tuần.",
        (), (("Men vi sinh", "1 gói mỗi ngày", "14 gói"),),
    ),
)  # fmt: skip
# Lịch đã khám sẵn của hồ sơ p-hoa (tài khoản An) cũng có kết quả và phiếu để xem.
HOA_VISIT = (
    "p-hoa", "pham-quang", None, "qr", None,
    "Viêm dạ dày", "Ăn đúng bữa, hạn chế đồ chua cay.",
    (), (("Omeprazol 20mg", "1 viên trước ăn sáng", "14 viên"),),
)  # fmt: skip
DOCTOR_ACCOUNTS = {"le-minh": "acc-bs-minh", "nguyen-lan": "acc-bs-lan"}


def reset(db: Session, real_now: datetime | None = None) -> Plan:
    """Xóa sạch rồi nạp lại trong giao dịch hiện tại. `real_now` để test giả ngày chạy."""
    for table in reversed(Base.metadata.sorted_tables):
        # Tiền đã trả cho Claude là thật, xóa đi thì ngân sách tháng sai.
        if table is not AiUsage.__table__:
            db.execute(delete(table))
    plan = build(clock.to_vn(real_now or clock.real_now()).date())
    clock.set_offset(db, ceil((plan.now - clock.real_now()).total_seconds()))
    loader.load(db)
    _leaves(db, plan)
    visits = _visits(plan)
    _appointments(db, plan)
    _records(db, visits)
    db.execute(
        insert(BookingCounter),
        [{"date": day, "last_no": last_no} for day, last_no in plan.counters.items()],
    )
    return plan


def _leaves(db: Session, plan: Plan) -> None:
    db.add_all(
        DoctorLeave(**leave, created_by="acc-admin", created_at=plan.now) for leave in plan.leaves
    )


def _recent_day(calendar: Calendar, doctor_id: str, demo_day: date, turn: int) -> date:
    """Một ngày bác sĩ có ca trong 6 ngày trước ngày demo, rải theo `turn`."""
    session = "morning" if doctor_id == "le-minh" else "afternoon"
    days = [
        day
        for day in (demo_day - timedelta(days=back) for back in range(1, 7))
        if calendar.works(doctor_id, day, session)
    ]
    if not days:
        return calendar.find(doctor_id, demo_day - timedelta(days=1), session, -1)
    return days[turn % len(days)]


def _visits(plan: Plan) -> list[tuple[Planned, tuple]]:
    """Thêm các lượt khám demo vào kế hoạch; trả kèm nội dung để ghi kết quả và phiếu."""
    calendar, demo_day = Calendar.from_seed(), plan.now.date()
    hoa = next(item for item in plan.appointments if item.patient_id == HOA_VISIT[0])
    visits = [(hoa, HOA_VISIT)]
    for turn, spec in enumerate(DEMO_VISITS):
        patient_id, doctor_id, clock_time, _, reason, *_ = spec
        day = _recent_day(calendar, doctor_id, demo_day, turn)
        starts_at = datetime.combine(day, time.fromisoformat(clock_time), VN_TZ)
        item = Planned(
            patient_id=patient_id,
            doctor_id=doctor_id,
            starts_at=starts_at,
            status="completed",
            channel="web",
            # Dải số riêng, không đụng số của lịch mẫu và lịch sử.
            no=70 + turn,
            created_at=starts_at - timedelta(days=2),
            reason=reason,
        )
        plan.appointments.append(item)
        plan.counters[day] = max(plan.counters.get(day, 0), item.no)
        visits.append((item, spec))
    return visits


def _records(db: Session, visits: list[tuple[Planned, tuple]]) -> None:
    """Dịch vụ, kết quả khám và phiếu đã thu của các lượt khám demo."""
    for item, (*_, method, _reason, diagnosis, advice, codes, medicines) in visits:
        appointment = db.scalars(select(Appointment).where(Appointment.code == item.code)).one()
        done = appointment.completed_at
        doctor_account = DOCTOR_ACCOUNTS.get(item.doctor_id)
        for code in codes:
            service = db.get_one(Service, code)
            db.add(
                AppointmentService(
                    id=new_id(),
                    appointment_id=appointment.id,
                    service_code=code,
                    name=service.name,
                    price=service.price,
                    quantity=1,
                    created_by=doctor_account,
                    created_at=done,
                )
            )
        prescription = [
            {"name": name, "dose": dose, "quantity": quantity, "instruction": ""}
            for name, dose, quantity in medicines
        ]
        db.add(
            VisitResult(
                appointment_id=appointment.id,
                diagnosis=f"{diagnosis} (dữ liệu demo)",
                advice=advice,
                prescription=prescription,
                updated_by=doctor_account,
                updated_at=done,
            )
        )
        db.flush()
        fee = ServiceLine(
            service_code=None,
            name=payments.FEE_NAME,
            price=appointment.fee,
            quantity=1,
            price_from=False,
        )
        lines = [fee, *payments.service_lines(db, [appointment.id])[appointment.id]]
        amount, note = payments.total(lines), "Phiếu demo"
        if appointment.use_bhyt:
            amount, note = amount // 5, "Phiếu demo, người bệnh trả 20% sau BHYT"
        paid_at = done + timedelta(minutes=10)
        db.add(
            Payment(
                id=new_id(),
                appointment_id=appointment.id,
                items=[line.model_dump() for line in lines],
                amount=amount,
                charge_amount=amount,
                method=PaymentMethod(method),
                status=PaymentStatus.paid,
                note=note,
                paid_at=paid_at,
                created_by="acc-letan",
                created_at=paid_at,
            )
        )
    db.flush()


def _appointments(db: Session, plan: Plan) -> None:
    lock_from: dict[str, datetime] = {}
    for item in plan.appointments:
        patient = db.get_one(Patient, item.patient_id)
        doctor = db.get_one(Doctor, item.doctor_id)
        appointment = _appointment(item, patient, doctor)
        db.add(appointment)
        db.flush()
        db.add_all(_events(item, appointment))
        if appointment.status != AppointmentStatus.cancelled:
            db.add(
                SlotClaim(
                    doctor_id=doctor.id,
                    starts_at=appointment.starts_at,
                    hold_id=appointment.hold_id or new_id(),
                    account_id=appointment.account_id,
                    appointment_id=appointment.id,
                    expires_at=None,
                    created_at=appointment.scheduled_at,
                )
            )
        if appointment.status == AppointmentStatus.no_show and patient.account_id:
            marked_at = item.starts_at + NO_SHOW_AFTER + timedelta(minutes=1)
            latest = lock_from.get(patient.account_id, marked_at)
            lock_from[patient.account_id] = max(latest, marked_at)
    # Chỉ acc-khoa có lịch vắng (validate_seed kiểm đúng 3 lần trong 90 ngày).
    for account_id, marked_at in lock_from.items():
        db.get_one(Account, account_id).booking_locked_until = marked_at + LOCK
    db.flush()


def _appointment(item: Planned, patient: Patient, doctor: Doctor) -> Appointment:
    start = item.starts_at
    status = AppointmentStatus(item.status)
    arrived = status in (AppointmentStatus.completed, AppointmentStatus.checked_in)
    done = status == AppointmentStatus.completed
    cancelled_at = None
    if status == AppointmentStatus.cancelled:
        cancelled_at = item.created_at + (start - item.created_at) / 3
    scheduled_at = item.created_at + timedelta(days=1) if item.moved_from else item.created_at
    return Appointment(
        id=new_id(),
        code=item.code,
        hold_id=None if item.channel == Channel.counter else new_id(),
        patient_id=patient.id,
        account_id=patient.account_id,
        doctor_id=doctor.id,
        department_id=doctor.department_id,
        starts_at=start,
        ends_at=start + SLOT,
        status=status,
        channel=Channel(item.channel),
        reason=item.reason,
        use_bhyt=bool(patient.bhyt_masked) and doctor.accepts_bhyt,
        fee=doctor.fee,
        reschedule_count=1 if item.moved_from else 0,
        remind_email=patient.account_id is not None,
        qr_token=new_id(),
        doctor_note=item.doctor_note,
        cancel_reason=item.cancel_reason,
        created_by="acc-letan" if item.channel == Channel.counter else patient.account_id,
        created_at=item.created_at,
        updated_at=scheduled_at,
        scheduled_at=scheduled_at,
        checked_in_at=start - timedelta(minutes=22) if arrived else None,
        started_at=start + timedelta(minutes=1) if done else None,
        completed_at=start + timedelta(minutes=13) if done else None,
        cancelled_at=cancelled_at,
    )


def _events(item: Planned, appointment: Appointment) -> list[AppointmentEvent]:
    booker = (
        ("acc-letan", Role.receptionist)
        if appointment.channel == Channel.counter
        else (appointment.account_id, Role.patient)
    )
    front_desk = ("acc-letan", Role.receptionist)
    # Chỉ hai bác sĩ có tài khoản mẫu; lịch của bác sĩ khác để trống người thao tác.
    doctor = (DOCTOR_ACCOUNTS.get(appointment.doctor_id), Role.doctor)
    confirmed, checked_in = AppointmentStatus.confirmed, AppointmentStatus.checked_in
    in_progress = AppointmentStatus.in_progress

    steps = [(EventType.created, None, confirmed, booker, item.created_at, {})]
    if item.moved_from:
        moved = {
            "old_starts_at": clock.vn_iso(item.moved_from),
            "new_starts_at": clock.vn_iso(item.starts_at),
        }
        steps.append(
            (EventType.rescheduled, confirmed, confirmed, booker, appointment.scheduled_at, moved)
        )
    if appointment.checked_in_at:
        steps.append(
            (EventType.checked_in, confirmed, checked_in, front_desk, appointment.checked_in_at, {})
        )
    if appointment.completed_at:
        completed = AppointmentStatus.completed
        steps += [
            (EventType.started, checked_in, in_progress, doctor, appointment.started_at, {}),
            (EventType.completed, in_progress, completed, doctor, appointment.completed_at, {}),
        ]
    if appointment.cancelled_at:
        cancelled = AppointmentStatus.cancelled
        steps.append(
            (EventType.cancelled, confirmed, cancelled, booker, appointment.cancelled_at, {})
        )
    if appointment.status == AppointmentStatus.no_show:
        at = item.starts_at + NO_SHOW_AFTER + timedelta(minutes=1)
        steps.append(
            (EventType.no_show, confirmed, AppointmentStatus.no_show, (None, None), at, {})
        )
    return [
        AppointmentEvent(
            appointment_id=appointment.id,
            type=kind,
            from_status=before,
            to_status=after,
            actor_id=actor[0],
            actor_role=actor[1],
            data=data,
            at=at,
        )
        for kind, before, after, actor, at, data in steps
    ]
