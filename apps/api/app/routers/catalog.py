"""Danh mục công khai (gói 1)."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.exc import SQLAlchemyError

from app.core import clock, heartbeat
from app.core.db import Db, DbRoute
from app.core.permissions import MaybeActor, public
from app.core.security import Actor
from app.schemas.base import DateStr, Paging, SearchQuery
from app.schemas.catalog import (
    ArticleDetail,
    ArticlePage,
    DepartmentDetail,
    DepartmentList,
    DoctorDetail,
    DoctorFilter,
    DoctorPage,
    DoctorSlots,
    GuideId,
    GuideOut,
    HealthOut,
    HospitalOut,
    ReviewPage,
    ServiceList,
)
from app.services import catalog

logger = logging.getLogger("antam")
router = APIRouter(tags=["catalog"], route_class=DbRoute)


@router.get("/health")
def get_health(
    actor: Annotated[Actor | None, Depends(public(read_session=False))], db: Db, response: Response
) -> HealthOut:
    try:
        worker = heartbeat.is_alive(db)
        now = clock.now(db)
    except SQLAlchemyError as error:
        logger.error("Không kết nối được CSDL: %s", type(error).__name__)
        # Công cụ giám sát thường chỉ xem mã HTTP.
        response.status_code = 503
        return HealthOut(status="degraded", db=False, worker=False, server_now=clock.real_now())
    return HealthOut(status="ok" if worker else "degraded", db=True, worker=worker, server_now=now)


@router.get("/hospital")
def get_hospital(actor: MaybeActor, db: Db) -> HospitalOut:
    return catalog.get_hospital(db)


@router.get("/departments")
def list_departments(actor: MaybeActor, db: Db, q: SearchQuery = None) -> DepartmentList:
    return DepartmentList(items=catalog.list_departments(db, q))


@router.get("/departments/{department_id}")
def get_department(actor: MaybeActor, db: Db, department_id: str) -> DepartmentDetail:
    return catalog.get_department(db, department_id)


@router.get("/doctors")
def list_doctors(
    actor: MaybeActor, db: Db, filters: Annotated[DoctorFilter, Query()]
) -> DoctorPage:
    return catalog.search_doctors(db, filters)


@router.get("/doctors/{doctor_id}")
def get_doctor(actor: MaybeActor, db: Db, doctor_id: str) -> DoctorDetail:
    return catalog.get_doctor(db, doctor_id)


@router.get("/doctors/{doctor_id}/slots")
def get_doctor_slots(
    actor: MaybeActor,
    db: Db,
    doctor_id: str,
    date_from: Annotated[DateStr | None, Query(alias="from")] = None,
    date_to: Annotated[DateStr | None, Query(alias="to")] = None,
) -> DoctorSlots:
    account_id = actor.id if actor else None
    return catalog.get_doctor_slots(db, doctor_id, date_from, date_to, account_id)


@router.get("/doctors/{doctor_id}/reviews")
def list_doctor_reviews(
    actor: MaybeActor,
    db: Db,
    doctor_id: str,
    paging: Paging,
    rating: Annotated[int | None, Query(ge=1, le=5)] = None,
) -> ReviewPage:
    return catalog.list_doctor_reviews(db, doctor_id, rating, paging)


@router.get("/services")
def list_services(actor: MaybeActor, db: Db, q: SearchQuery = None) -> ServiceList:
    return ServiceList(groups=catalog.list_service_groups(db, q))


@router.get("/articles")
def list_articles(
    actor: MaybeActor, db: Db, paging: Paging, department_id: str | None = None
) -> ArticlePage:
    return catalog.list_articles(db, department_id, paging)


@router.get("/articles/{slug}")
def get_article(actor: MaybeActor, db: Db, slug: str) -> ArticleDetail:
    return catalog.get_article(db, slug)


@router.get("/guides/{guide_id}")
def get_guide(actor: MaybeActor, db: Db, guide_id: GuideId) -> GuideOut:
    return catalog.get_guide(db, guide_id)
