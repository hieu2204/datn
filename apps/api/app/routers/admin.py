"""Quản trị vận hành (gói 1)."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.db import Db, DbRoute
from app.core.permissions import AdminActor
from app.enums import ReviewStatus
from app.schemas.admin import (
    AdminDoctor,
    AdminDoctorPage,
    AdminReview,
    AdminReviewPage,
    AdminService,
    AdminServiceList,
    DepartmentCreate,
    DepartmentUpdate,
    DoctorCreate,
    DoctorUpdate,
    HolidayCreated,
    HolidayIn,
    HolidayList,
    LeaveCreate,
    LeavePreviewIn,
    LeavePreviewOut,
    ModerateReviewIn,
    OutboxPage,
    OverviewOut,
    PhotoUpload,
    RevenueOut,
    ServiceCreate,
    ServiceUpdate,
    SettingsOut,
    SettingsUpdate,
    ShiftsUpdate,
)
from app.schemas.base import DateStr, Paging, SearchQuery
from app.schemas.catalog import DepartmentOut
from app.schemas.common import LeaveOut
from app.services import admin as service
from app.services import photos, reviews
from app.services.booking import run_transaction

router = APIRouter(prefix="/admin", tags=["admin"], route_class=DbRoute)


@router.get("/overview")
def get_overview(
    actor: AdminActor, db: Db, days: Annotated[int, Query(ge=1, le=90)] = 7
) -> OverviewOut:
    return service.get_overview(db, days)


@router.get("/revenue")
def get_revenue(
    actor: AdminActor, db: Db, days: Annotated[int, Query(ge=1, le=90)] = 7
) -> RevenueOut:
    return service.get_revenue(db, days)


@router.get("/settings")
def get_settings(actor: AdminActor, db: Db) -> SettingsOut:
    return service.get_settings(db)


@router.put("/settings")
def update_settings(actor: AdminActor, db: Db, body: SettingsUpdate) -> SettingsOut:
    with db.begin():
        return service.update_settings(db, actor, body)


@router.get("/reviews")
def list_reviews(
    actor: AdminActor, db: Db, paging: Paging, status: ReviewStatus = ReviewStatus.pending
) -> AdminReviewPage:
    return reviews.list_for_admin(db, status, paging)


@router.patch("/reviews/{review_id}")
def moderate_review(
    actor: AdminActor, db: Db, review_id: str, body: ModerateReviewIn
) -> AdminReview:
    with db.begin():
        return reviews.moderate(db, actor, review_id, ReviewStatus(body.status))


@router.get("/doctors")
def list_admin_doctors(
    actor: AdminActor,
    db: Db,
    paging: Paging,
    q: SearchQuery = None,
    department_id: str | None = None,
) -> AdminDoctorPage:
    return service.list_doctors(db, q, department_id, paging)


@router.post("/departments", status_code=201)
def create_department(actor: AdminActor, db: Db, body: DepartmentCreate) -> DepartmentOut:
    with db.begin():
        return service.create_department(db, actor, body)


@router.patch("/departments/{department_id}")
def update_department(
    actor: AdminActor, db: Db, department_id: str, body: DepartmentUpdate
) -> DepartmentOut:
    with db.begin():
        return service.update_department(db, actor, department_id, body)


@router.post("/doctors", status_code=201)
def create_doctor(actor: AdminActor, db: Db, body: DoctorCreate) -> AdminDoctor:
    with db.begin():
        return service.create_doctor(db, actor, body)


@router.patch("/doctors/{doctor_id}")
def update_doctor(actor: AdminActor, db: Db, doctor_id: str, body: DoctorUpdate) -> AdminDoctor:
    return run_transaction(db, lambda: service.update_doctor(db, actor, doctor_id, body))


@router.put("/doctors/{doctor_id}/photo")
def update_photo(actor: AdminActor, db: Db, doctor_id: str, body: PhotoUpload) -> AdminDoctor:
    url = photos.save(body.image)
    try:
        with db.begin():
            doctor, old = service.set_doctor_photo(db, actor, doctor_id, url)
    except Exception:
        photos.remove(url)
        raise
    photos.remove(old)
    return doctor


@router.put("/doctors/{doctor_id}/shifts")
def update_shifts(actor: AdminActor, db: Db, doctor_id: str, body: ShiftsUpdate) -> AdminDoctor:
    return run_transaction(db, lambda: service.update_shifts(db, actor, doctor_id, body))


@router.post("/doctors/{doctor_id}/leaves/preview")
def preview_leave(
    actor: AdminActor, db: Db, doctor_id: str, body: LeavePreviewIn
) -> LeavePreviewOut:
    affected = service.leave_affects(db, doctor_id, body.date, body.session)
    return LeavePreviewOut(affected=affected)


@router.post("/doctors/{doctor_id}/leaves", status_code=201)
def create_leave(actor: AdminActor, db: Db, doctor_id: str, body: LeaveCreate) -> LeaveOut:
    return run_transaction(db, lambda: service.create_leave(db, actor, doctor_id, body))


@router.delete("/doctors/{doctor_id}/leaves/{leave_id}", status_code=204)
def delete_leave(actor: AdminActor, db: Db, doctor_id: str, leave_id: str) -> None:
    run_transaction(db, lambda: service.delete_leave(db, actor, doctor_id, leave_id))


@router.get("/services")
def list_admin_services(actor: AdminActor, db: Db) -> AdminServiceList:
    return service.list_services(db)


@router.post("/services", status_code=201)
def create_service(actor: AdminActor, db: Db, body: ServiceCreate) -> AdminService:
    with db.begin():
        return service.create_service(db, actor, body)


@router.patch("/services/{code}")
def update_service(actor: AdminActor, db: Db, code: str, body: ServiceUpdate) -> AdminService:
    with db.begin():
        return service.update_service(db, actor, code, body)


@router.delete("/services/{code}", status_code=204)
def delete_service(actor: AdminActor, db: Db, code: str) -> None:
    with db.begin():
        service.delete_service(db, actor, code)


@router.get("/holidays")
def list_holidays(actor: AdminActor, db: Db) -> HolidayList:
    return service.list_holidays(db)


@router.post("/holidays", status_code=201)
def create_holiday(actor: AdminActor, db: Db, body: HolidayIn) -> HolidayCreated:
    return run_transaction(db, lambda: service.create_holiday(db, actor, body))


@router.delete("/holidays/{date}", status_code=204)
def delete_holiday(actor: AdminActor, db: Db, date: DateStr) -> None:
    run_transaction(db, lambda: service.delete_holiday(db, actor, date))


@router.get("/outbox")
def list_outbox(actor: AdminActor, db: Db, paging: Paging) -> OutboxPage:
    return service.list_outbox(db, paging)
