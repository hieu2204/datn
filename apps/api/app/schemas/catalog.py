"""Danh mục công khai (hợp đồng mục 8.1)."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.enums import BhytCoverage, Gender, KbStatus, Session
from app.schemas.base import DateStr, Iso, Page, ResponseModel
from app.schemas.common import (
    DayOut,
    DeptBrief,
    DoctorBrief,
    DoctorCard,
    ReviewOut,
    Shift,
)


class HealthOut(ResponseModel):
    status: Literal["ok", "degraded"]
    db: bool
    worker: bool
    server_now: Iso


class HospitalHours(ResponseModel):
    weekday: str
    saturday: str
    sunday: str
    emergency: str


class NoShowLock(ResponseModel):
    count: int
    window_days: int
    lock_days: int


class HospitalPolicies(ResponseModel):
    hold_minutes: int
    book_ahead_days: int
    max_reschedules: int
    change_cancel_min_hours: int
    no_show_after_minutes: int
    no_show_lock: NoShowLock
    max_upcoming_per_account: int
    max_patient_profiles: int
    review_window_days: int
    payment: str


class HospitalStats(ResponseModel):
    doctors: int
    departments: int
    reviews: int
    rating: float


class HospitalOut(ResponseModel):
    name: str
    type: str
    address: str
    hotline: str
    emergency: str
    email: str
    hours: HospitalHours
    note: str
    policies: HospitalPolicies
    stats: HospitalStats
    server_now: Iso


class DepartmentOut(ResponseModel):
    id: str
    name: str
    short_name: str
    group: str
    location: str
    description: str
    symptoms: list[str]
    doctor_count: int


class DepartmentList(ResponseModel):
    items: list[DepartmentOut]


class DepartmentDetail(DepartmentOut):
    doctors: list[DoctorCard]


class TitleGroup(StrEnum):
    gs = "gs"
    ts = "ts"
    ths = "ths"
    ck = "ck"
    bs = "bs"


class FeeBand(StrEnum):
    lt250 = "lt250"
    from250to400 = "250to400"
    gt400 = "gt400"


class DoctorSort(StrEnum):
    earliest = "earliest"
    rating = "rating"
    experience = "experience"
    fee_asc = "fee_asc"


class DoctorFilter(BaseModel):
    """Tham số GET /doctors, cũng là đối số của catalog.search_doctors."""

    q: Annotated[str, Field(max_length=100)] | None = None
    department_id: str | None = None
    date: DateStr | None = None
    session: Session | None = None
    title_group: list[TitleGroup] = []
    gender: list[Gender] = []
    fee_band: list[FeeBand] = []
    accepts_bhyt: bool | None = None
    sort: DoctorSort = DoctorSort.earliest
    page: int = Field(1, ge=1, le=10_000)
    page_size: int = Field(20, ge=1, le=100)


class DoctorPage(Page[DoctorCard]):
    pass


class CareerItem(ResponseModel):
    from_year: int = Field(alias="from")
    to_year: int | None = Field(alias="to")
    title: str


class EducationItem(ResponseModel):
    year: int
    degree: str
    school: str


class CriteriaAverage(ResponseModel):
    chuyen_mon: float
    thai_do: float
    giai_thich: float
    thoi_gian_cho: float


class DoctorDetail(DoctorCard):
    bio: str
    career: list[CareerItem]
    education: list[EducationItem]
    rating_distribution: dict[Literal["1", "2", "3", "4", "5"], int]
    criteria_avg: CriteriaAverage | None
    shifts: list[Shift]
    same_department: list[DoctorBrief]


class DoctorSlots(ResponseModel):
    doctor: DoctorBrief
    slot_minutes: int
    book_until: DateStr
    days: list[DayOut]
    server_now: Iso


class ReviewPage(Page[ReviewOut]):
    pass


class ServiceOut(ResponseModel):
    code: str
    name: str
    price: int
    price_from: bool
    note: str | None
    bhyt: BhytCoverage


class ServiceGroup(ResponseModel):
    name: str
    items: list[ServiceOut]


class ServiceList(ResponseModel):
    groups: list[ServiceGroup]


class ArticleOut(ResponseModel):
    slug: str
    title: str
    summary: str
    image_url: str | None
    department: DeptBrief | None
    read_minutes: int | None
    updated_at: Iso
    review_status: KbStatus


class ArticlePage(Page[ArticleOut]):
    pass


class GuideSource(ResponseModel):
    title: str
    ref: str | None


class ArticleDetail(ArticleOut):
    body_md: str
    sources: list[GuideSource]


class GuideId(StrEnum):
    bhyt_2025 = "bhyt-2025"
    quy_trinh_kham = "quy-trinh-kham"
    chinh_sach_an_tam = "chinh-sach-an-tam"


class GuideOut(ResponseModel):
    id: str
    title: str
    body_md: str
    status: KbStatus
    sources: list[GuideSource]
    updated_at: Iso
