"""Bệnh nhân gửi đánh giá (gói 1)."""

from fastapi import APIRouter

from app.core.db import Db, DbRoute
from app.core.permissions import PatientActor
from app.schemas.booking import ReviewIn
from app.schemas.common import ReviewOut
from app.services import reviews

router = APIRouter(tags=["reviews"], route_class=DbRoute)


@router.post("/appointments/{code}/review", status_code=201)
def create_review(actor: PatientActor, db: Db, code: str, body: ReviewIn) -> ReviewOut:
    with db.begin():
        return reviews.create_review(db, actor, code, body)
