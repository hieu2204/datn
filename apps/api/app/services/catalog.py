"""Danh mục (gói 1). Tool AI dùng lại các hàm này."""

import json
import re
from collections.abc import Iterable
from datetime import date, timedelta
from functools import lru_cache
from itertools import groupby
from typing import Any

from sqlalchemy import ColumnElement, Select, and_, func, literal, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session, joinedload

from app.core import clock, settings_store
from app.core.config import ROOT_DIR
from app.core.errors import AppError, ErrorCode
from app.core.text import fold
from app.enums import AiUse, DayStatus, KbKind, ReviewStatus, SlotStatus
from app.enums import Session as Shift
from app.models import (
    Department,
    Doctor,
    DoctorShift,
    KbChunk,
    KbDocument,
    Review,
    Service,
)
from app.schemas.base import PageParams
from app.schemas.catalog import (
    ArticleDetail,
    ArticleOut,
    ArticlePage,
    CriteriaAverage,
    DepartmentDetail,
    DepartmentOut,
    DoctorDetail,
    DoctorFilter,
    DoctorPage,
    DoctorSlots,
    DoctorSort,
    FeeBand,
    GuideOut,
    GuideSource,
    HospitalOut,
    HospitalStats,
    ReviewPage,
    ServiceGroup,
    ServiceOut,
    TitleGroup,
)
from app.schemas.common import DayOut, DeptBrief, DoctorBrief, DoctorCard, ReviewOut, SlotRef
from app.services import booking

HOSPITAL_FILE = ROOT_DIR / "an-tam-data" / "seed" / "hospital.json"
NEXT_SLOT_DAYS = 7
MAX_NEXT_SLOTS = 5
MAX_SLOT_RANGE_DAYS = 31
CRITERIA_KEYS = tuple(CriteriaAverage.model_fields)

TITLES = {
    TitleGroup.gs: ("GS.TS.BS", "PGS.TS.BS"),
    TitleGroup.ts: ("TS.BS",),
    TitleGroup.ths: ("ThS.BS",),
    TitleGroup.ck: ("BS.CKI", "BS.CKII"),
    TitleGroup.bs: ("BS",),
}
FEE_BANDS = {
    FeeBand.lt250: Doctor.fee < 250_000,
    FeeBand.from250to400: Doctor.fee.between(250_000, 400_000),
    FeeBand.gt400: Doctor.fee > 400_000,
}


def matches_words(column: InstrumentedAttribute[str], q: str | None) -> list[ColumnElement[bool]]:
    """Mỗi từ khách gõ phải là đầu của một từ trong `search_text` (đã bỏ dấu)."""
    padded = literal(" ").concat(column)
    return [padded.contains(f" {word}", autoescape=True) for word in fold(q or "").split()]


def count_rows(db: Session, statement: Select[Any]) -> int:
    return db.scalar(select(func.count()).select_from(statement.order_by(None).subquery())) or 0


# --- Bệnh viện, khoa ---------------------------------------------------------


@lru_cache(maxsize=1)
def _hospital_info() -> dict[str, Any]:
    return json.loads(HOSPITAL_FILE.read_text(encoding="utf-8"))


def get_hospital(db: Session) -> HospitalOut:
    info = _hospital_info()
    rules = settings_store.get_group(db, "booking")
    doctors, reviews, rating_sum = db.execute(
        select(
            func.count(),
            func.coalesce(func.sum(Doctor.review_count), 0),
            func.coalesce(func.sum(Doctor.rating_sum), 0),
        ).where(Doctor.active)
    ).one()
    return HospitalOut.model_validate(
        {name: info[name] for name in HospitalOut.model_fields if name in info}
        | {
            "policies": rules
            | {
                "no_show_lock": {
                    "count": rules["no_show_lock_count"],
                    "window_days": rules["no_show_lock_window_days"],
                    "lock_days": rules["no_show_lock_days"],
                },
                "max_upcoming_per_account": rules["max_upcoming"],
                "payment": info["policies"]["payment"],
            },
            "stats": HospitalStats(
                doctors=doctors,
                departments=db.scalar(select(func.count()).select_from(Department)) or 0,
                reviews=reviews,
                rating=round(float(rating_sum) / reviews, 1) if reviews else 0,
            ),
            "server_now": clock.now(db),
        }
    )


def _department_fields(department: Department, doctor_count: int) -> dict[str, Any]:
    return {
        "id": department.id,
        "name": department.name,
        "short_name": department.short_name,
        "group": department.group_name,
        "location": department.location,
        "description": department.description,
        "symptoms": department.symptoms,
        "doctor_count": doctor_count,
    }


def _doctor_counts(db: Session) -> dict[str, int]:
    rows = db.execute(
        select(Doctor.department_id, func.count()).where(Doctor.active).group_by("department_id")
    )
    return {department_id: count for department_id, count in rows}


def list_departments(db: Session, q: str | None = None) -> list[DepartmentOut]:
    """Khoa khớp tên đứng trước khoa chỉ khớp mô tả hay triệu chứng."""
    counts = _doctor_counts(db)
    departments = list(
        db.scalars(
            select(Department)
            .where(*matches_words(Department.search_text, q))
            .order_by(Department.sort_order)
        )
    )
    if q:
        phrase = fold(q).removeprefix("khoa ")
        departments.sort(key=lambda item: phrase not in fold(item.name))
    return [
        DepartmentOut(**_department_fields(item, counts.get(item.id, 0))) for item in departments
    ]


def get_department(db: Session, department_id: str) -> DepartmentDetail:
    department = db.get(Department, department_id)
    if department is None:
        raise AppError(ErrorCode.NOT_FOUND)
    doctors = search_doctors(db, DoctorFilter(department_id=department_id, page_size=100))
    return DepartmentDetail(**_department_fields(department, doctors.total), doctors=doctors.items)


# --- Bác sĩ ------------------------------------------------------------------


def _open_slots(days: Iterable[DayOut], doctor_id: str, session: Shift | None) -> list[SlotRef]:
    """Các giờ còn trống của ngày sớm nhất còn chỗ (đúng buổi nếu có `session`)."""
    for day in days:
        if day.status != DayStatus.open:
            continue
        slots = [
            SlotRef(doctor_id=doctor_id, starts_at=slot.starts_at, time=slot.time)
            for slot in day.slots
            if slot.status == SlotStatus.available and session in (None, slot.session)
        ]
        if slots:
            return slots
    return []


def _next_slots(
    db: Session, doctor_ids: list[str], on: date | None = None, session: Shift | None = None
) -> dict[str, list[SlotRef]]:
    if not doctor_ids:
        return {}
    first = on or clock.today(db)
    last = on or first + timedelta(days=NEXT_SLOT_DAYS - 1)
    days = booking.list_days_bulk(db, doctor_ids, first, last)
    return {
        doctor_id: _open_slots(days.get(doctor_id, []), doctor_id, session)
        for doctor_id in doctor_ids
    }


def _card_fields(doctor: Doctor, slots: list[SlotRef]) -> dict[str, Any]:
    card = {
        name: getattr(doctor, name) for name in DoctorCard.model_fields if hasattr(doctor, name)
    }
    return card | {
        "next_slots": slots[:MAX_NEXT_SLOTS],
        "next_slots_date": clock.to_vn(slots[0].starts_at).date() if slots else None,
    }


def search_doctors(db: Session, filters: DoctorFilter) -> DoctorPage:
    conditions = [Doctor.active, *matches_words(Doctor.search_text, filters.q)]
    if filters.department_id:
        conditions.append(Doctor.department_id == filters.department_id)
    if filters.title_group:
        titles = [title for group in filters.title_group for title in TITLES[group]]
        conditions.append(Doctor.title.in_(titles))
    if filters.gender:
        conditions.append(Doctor.gender.in_(filters.gender))
    if filters.fee_band:
        conditions.append(or_(*(FEE_BANDS[band] for band in filters.fee_band)))
    if filters.accepts_bhyt is not None:
        conditions.append(Doctor.accepts_bhyt == filters.accepts_bhyt)
    best_rated = (Doctor.rating.desc(), Doctor.review_count.desc(), Doctor.id)
    order = {
        DoctorSort.earliest: best_rated,
        DoctorSort.rating: best_rated,
        DoctorSort.experience: (Doctor.years_experience.desc(), *best_rated),
        DoctorSort.fee_asc: (Doctor.fee, *best_rated),
    }[filters.sort]
    doctors = list(
        db.scalars(
            select(Doctor)
            .options(joinedload(Doctor.department))
            .where(*conditions)
            .order_by(*order)
        )
    )

    # Lọc hoặc xếp theo giờ trống thì phải tính cho mọi bác sĩ khớp, không chỉ trang đang xem.
    by_time = filters.date or filters.session or filters.sort == DoctorSort.earliest
    start = (filters.page - 1) * filters.page_size
    page = slice(start, start + filters.page_size)
    wanted = doctors if by_time else doctors[page]
    slots = _next_slots(db, [doctor.id for doctor in wanted], filters.date, filters.session)
    if filters.date or filters.session:
        doctors = [doctor for doctor in doctors if slots[doctor.id]]
    if filters.sort == DoctorSort.earliest:
        # sort giữ thứ tự cũ khi bằng nhau, nên cùng giờ thì điểm cao đứng trước.
        doctors.sort(
            key=lambda doctor: (
                (0, slots[doctor.id][0].starts_at.timestamp()) if slots[doctor.id] else (1, 0)
            )
        )
    return DoctorPage(
        items=[DoctorCard(**_card_fields(doctor, slots[doctor.id])) for doctor in doctors[page]],
        total=len(doctors),
        page=filters.page,
        page_size=filters.page_size,
    )


def _active_doctor(db: Session, doctor_id: str) -> Doctor:
    doctor = db.scalar(
        select(Doctor)
        .options(joinedload(Doctor.department))
        .where(Doctor.id == doctor_id, Doctor.active)
    )
    if doctor is None:
        raise AppError(ErrorCode.NOT_FOUND)
    return doctor


def _criteria_average(db: Session, doctor_id: str) -> CriteriaAverage | None:
    averages = db.execute(
        select(*(func.avg(Review.criteria[key].as_integer()) for key in CRITERIA_KEYS)).where(
            Review.doctor_id == doctor_id, Review.status == ReviewStatus.approved
        )
    ).one()
    if averages[0] is None:
        return None
    values = {
        key: round(float(value), 1) for key, value in zip(CRITERIA_KEYS, averages, strict=True)
    }
    return CriteriaAverage(**values)


def get_doctor(db: Session, doctor_id: str) -> DoctorDetail:
    doctor = _active_doctor(db, doctor_id)
    shifts = db.scalars(
        select(DoctorShift)
        .where(DoctorShift.doctor_id == doctor_id)
        # morning đứng sau afternoon theo bảng chữ cái nên xếp giảm dần.
        .order_by(DoctorShift.weekday, DoctorShift.session.desc())
    )
    colleagues = db.scalars(
        select(Doctor)
        .options(joinedload(Doctor.department))
        .where(Doctor.department_id == doctor.department_id, Doctor.id != doctor_id, Doctor.active)
        .order_by(Doctor.rating.desc(), Doctor.review_count.desc())
    )
    return DoctorDetail(
        **_card_fields(doctor, _next_slots(db, [doctor_id])[doctor_id]),
        bio=doctor.bio,
        career=doctor.career,
        education=doctor.education,
        rating_distribution=doctor.rating_distribution,
        criteria_avg=_criteria_average(db, doctor_id),
        shifts=list(shifts),
        same_department=[DoctorBrief.model_validate(item) for item in colleagues],
    )


def get_doctor_slots(
    db: Session,
    doctor_id: str,
    date_from: date | None,
    date_to: date | None,
    account_id: str | None,
) -> DoctorSlots:
    doctor = _active_doctor(db, doctor_id)
    today = clock.today(db)
    first = date_from or today
    last = date_to or first + timedelta(days=NEXT_SLOT_DAYS - 1)
    if last < first:
        raise invalid("to", "Ngày kết thúc phải từ ngày bắt đầu trở đi")
    if (last - first).days >= MAX_SLOT_RANGE_DAYS:
        raise invalid("to", f"Chỉ xem được tối đa {MAX_SLOT_RANGE_DAYS} ngày mỗi lần")
    return DoctorSlots(
        doctor=DoctorBrief.model_validate(doctor),
        slot_minutes=settings_store.SLOT_MINUTES,
        book_until=today + timedelta(days=settings_store.get(db, "booking.book_ahead_days")),
        days=booking.list_days(db, doctor_id, first, last, account_id),
        server_now=clock.now(db),
    )


def invalid(field: str, message: str) -> AppError:
    """VALIDATION_ERROR cho luật chỉ kiểm được sau khi đọc CSDL."""
    return AppError(ErrorCode.VALIDATION_ERROR, details={"fields": {field: message}})


def list_doctor_reviews(
    db: Session, doctor_id: str, rating: int | None, paging: PageParams
) -> ReviewPage:
    _active_doctor(db, doctor_id)
    statement = select(Review).where(
        Review.doctor_id == doctor_id, Review.status == ReviewStatus.approved
    )
    if rating:
        statement = statement.where(Review.rating == rating)
    rows = db.scalars(
        statement.order_by(Review.visit_date.desc(), Review.created_at.desc(), Review.id)
        .offset(paging.offset)
        .limit(paging.page_size)
    )
    return ReviewPage(
        items=[ReviewOut.model_validate(row) for row in rows],
        total=count_rows(db, statement),
        page=paging.page,
        page_size=paging.page_size,
    )


# --- Bảng giá ----------------------------------------------------------------


def _find_services(db: Session, q: str | None) -> list[Service]:
    services = db.scalars(select(Service).order_by(Service.sort_order))
    words = fold(q or "").split()

    def text_of(service: Service) -> str:
        return " " + fold(f"{service.name} {service.group_name} {service.code}")

    return [item for item in services if all(f" {word}" in text_of(item) for word in words)]


def search_services(db: Session, q: str | None) -> list[ServiceOut]:
    return [ServiceOut.model_validate(item) for item in _find_services(db, q)]


def list_service_groups(db: Session, q: str | None) -> list[ServiceGroup]:
    return [
        ServiceGroup(name=name, items=[ServiceOut.model_validate(item) for item in items])
        for name, items in groupby(_find_services(db, q), key=lambda item: item.group_name)
    ]


# --- Cẩm nang, hướng dẫn -----------------------------------------------------


def _article_fields(document: KbDocument, departments: dict[str, Department]) -> dict[str, Any]:
    department = departments.get(document.department_id or "")
    return {
        "slug": document.slug,
        "title": document.title,
        "summary": document.summary,
        "image_url": document.image_url,
        "department": DeptBrief.model_validate(department) if department else None,
        "read_minutes": document.read_minutes,
        "updated_at": document.updated_at,
        "review_status": document.status,
    }


def _departments_by_id(db: Session) -> dict[str, Department]:
    return {item.id: item for item in db.scalars(select(Department))}


_is_article = and_(KbDocument.kind == KbKind.article, KbDocument.slug.is_not(None))


def list_articles(db: Session, department_id: str | None, paging: PageParams) -> ArticlePage:
    statement = select(KbDocument).where(_is_article)
    if department_id:
        statement = statement.where(KbDocument.department_id == department_id)
    rows = db.scalars(
        statement.order_by(KbDocument.updated_at.desc(), KbDocument.id)
        .offset(paging.offset)
        .limit(paging.page_size)
    )
    departments = _departments_by_id(db)
    return ArticlePage(
        items=[ArticleOut(**_article_fields(row, departments)) for row in rows],
        total=count_rows(db, statement),
        page=paging.page,
        page_size=paging.page_size,
    )


def _guide_sources(document: KbDocument) -> list[GuideSource]:
    """Bài viết ghi nguồn bằng một câu, quy định ghi tên kèm đường dẫn."""
    return [
        GuideSource(title=item["title"], ref=item.get("ref"))
        if isinstance(item, dict)
        else GuideSource(title=str(item), ref=None)
        for item in document.sources
    ]


def get_article(db: Session, slug: str) -> ArticleDetail:
    document = db.scalar(select(KbDocument).where(_is_article, KbDocument.slug == slug))
    if document is None:
        raise AppError(ErrorCode.NOT_FOUND)
    return ArticleDetail(
        **_article_fields(document, _departments_by_id(db)),
        body_md=document.body_md,
        sources=[source.title for source in _guide_sources(document)],
    )


def without_sections(body_md: str, headings: set[str]) -> str:
    """Bỏ các mục có tiêu đề nằm trong `headings`, kể cả mục con của chúng."""
    kept, skipping_level = [], 0
    for line in body_md.splitlines():
        heading = re.match(r"(#{1,6})\s+(.*?)\s*#*$", line)
        if heading:
            level = len(heading[1])
            if skipping_level and level <= skipping_level:
                skipping_level = 0
            if not skipping_level and fold(heading[2]) in headings:
                skipping_level = level
        if not skipping_level:
            kept.append(line)
    return "\n".join(kept).strip()


def get_guide(db: Session, guide_id: str) -> GuideOut:
    document = db.get(KbDocument, guide_id)
    if document is None or document.ai_use == AiUse.none:
        raise AppError(ErrorCode.NOT_FOUND)
    hidden = db.scalars(
        select(KbChunk.heading).where(KbChunk.document_id == guide_id, KbChunk.ai_use == AiUse.none)
    )
    return GuideOut(
        id=document.id,
        title=document.title,
        body_md=without_sections(document.body_md, {fold(heading) for heading in hidden}),
        status=document.status,
        sources=_guide_sources(document),
        updated_at=document.updated_at,
    )
