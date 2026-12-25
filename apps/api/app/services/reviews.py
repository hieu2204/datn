"""Đánh giá bác sĩ sau lượt khám và kiểm duyệt."""

from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core import audit, clock, settings_store
from app.core.errors import AppError, ErrorCode
from app.core.security import Actor
from app.enums import AppointmentStatus, Gender, Relation, ReviewStatus
from app.models import Appointment, Doctor, Patient, Review, new_id
from app.schemas.admin import AdminReview, AdminReviewPage
from app.schemas.base import PageParams
from app.schemas.booking import ReviewIn
from app.schemas.common import ReviewOut
from app.services.catalog import count_rows
from app.services.patients import age_on


def blocked_reason(
    appointment: Appointment, *, has_review: bool, now: datetime, window_days: int
) -> str | None:
    """Vì sao chưa gửi được đánh giá; None là gửi được. Hạn tính tới hết ngày, giờ Việt Nam."""
    if appointment.status != AppointmentStatus.completed or appointment.completed_at is None:
        return "not_completed"
    if has_review:
        return "already"
    last_day = clock.to_vn(appointment.completed_at).date() + timedelta(days=window_days)
    return "expired" if clock.to_vn(now).date() > last_day else None


def _author_label(patient: Patient, now: datetime) -> str:
    """Nhãn công khai: không nêu tên đầy đủ của ai."""
    age = age_on(patient.dob, clock.to_vn(now).date())
    if patient.relation == Relation.child:
        return f"Phụ huynh bé {age} tuổi" if age > 0 else "Phụ huynh bé dưới 1 tuổi"
    if patient.relation != Relation.self:
        return f"Người nhà bệnh nhân {age} tuổi"
    prefix = {Gender.male: "Anh ", Gender.female: "Chị "}.get(patient.gender, "")
    return f"{prefix}{patient.full_name.split()[-1][0].upper()}., {age} tuổi"


def create_review(db: Session, actor: Actor, code: str, body: ReviewIn) -> ReviewOut:
    appointment = db.scalar(
        select(Appointment)
        .where(Appointment.code == code, Appointment.account_id == actor.id)
        .with_for_update()
    )
    if appointment is None:
        raise AppError(ErrorCode.NOT_FOUND)
    now = clock.now(db)
    existing = db.scalar(select(Review.id).where(Review.appointment_id == appointment.id))
    reason = blocked_reason(
        appointment,
        has_review=existing is not None,
        now=now,
        window_days=settings_store.get(db, "booking.review_window_days"),
    )
    if reason:
        raise AppError(ErrorCode.REVIEW_NOT_ALLOWED, details={"reason": reason})
    review = Review(
        id=new_id(),
        doctor_id=appointment.doctor_id,
        appointment_id=appointment.id,
        account_id=actor.id,
        rating=body.rating,
        criteria=body.criteria.model_dump(),
        comment=body.comment,
        author_label=_author_label(appointment.patient, now),
        visit_date=clock.to_vn(appointment.starts_at).date(),
        status=ReviewStatus.pending,
        created_at=now,
    )
    db.add(review)
    db.flush()
    return ReviewOut.model_validate(review)


# --- Kiểm duyệt --------------------------------------------------------------

_with_doctor = joinedload(Review.doctor).joinedload(Doctor.department)


def list_for_admin(db: Session, status: ReviewStatus, paging: PageParams) -> AdminReviewPage:
    statement = select(Review).where(Review.status == status)
    rows = db.scalars(
        statement.options(_with_doctor)
        .order_by(Review.created_at.desc(), Review.id)
        .offset(paging.offset)
        .limit(paging.page_size)
    )
    return AdminReviewPage(
        items=[AdminReview.model_validate(row) for row in rows],
        total=count_rows(db, statement),
        page=paging.page,
        page_size=paging.page_size,
    )


def _apply_to_doctor(doctor: Doctor, stars: int, delta: int) -> None:
    doctor.review_count += delta
    doctor.rating_sum += delta * stars
    # Gán dict mới: SQLAlchemy không theo dõi thay đổi bên trong cột JSONB.
    distribution = dict(doctor.rating_distribution)
    distribution[str(stars)] = distribution.get(str(stars), 0) + delta
    doctor.rating_distribution = distribution
    average = doctor.rating_sum / doctor.review_count if doctor.review_count else Decimal(0)
    doctor.rating = average.quantize(Decimal("0.1"), ROUND_HALF_UP)


def moderate(db: Session, actor: Actor, review_id: str, status: ReviewStatus) -> AdminReview:
    review = db.scalar(select(Review).where(Review.id == review_id).with_for_update())
    if review is None:
        raise AppError(ErrorCode.NOT_FOUND)
    if review.status != status:
        doctor = db.scalar(select(Doctor).where(Doctor.id == review.doctor_id).with_for_update())
        if status == ReviewStatus.approved:
            _apply_to_doctor(doctor, review.rating, 1)
        elif review.status == ReviewStatus.approved:
            _apply_to_doctor(doctor, review.rating, -1)
        review.status = status
        review.moderated_by = actor.id
        review.moderated_at = clock.now(db)
        audit.log(db, actor, f"review.{status.value}", "review", review.id)
        db.flush()
    return AdminReview.model_validate(
        db.scalar(select(Review).options(_with_doctor).where(Review.id == review_id))
    )
