"""Kết quả khám, đơn thuốc, lần khám trước và vài thao tác nhỏ đi kèm."""

from typing import Annotated

from pydantic import Field, StringConstraints

from app.schemas.base import Iso, RequestModel, ResponseModel
from app.schemas.payment import ServiceLine

_Short = Annotated[str, StringConstraints(min_length=1, max_length=120)]
_Long = Annotated[str, StringConstraints(max_length=2000)]


class PrescriptionItem(RequestModel):
    name: _Short
    dose: _Short
    quantity: Annotated[str, StringConstraints(min_length=1, max_length=40)]
    instruction: Annotated[str, StringConstraints(max_length=200)] = ""


class ResultIn(RequestModel):
    diagnosis: _Long = ""
    advice: _Long = ""
    prescription: Annotated[list[PrescriptionItem], Field(max_length=30)] = Field(
        default_factory=list
    )


class VisitResultOut(ResponseModel):
    diagnosis: str
    advice: str
    prescription: list[PrescriptionItem]
    updated_at: Iso


class StaffResult(ResponseModel):
    result: VisitResultOut | None
    can_edit: bool


class PatientResult(ResponseModel):
    result: VisitResultOut | None


class PastVisit(ResponseModel):
    code: str
    starts_at: Iso
    reason: str | None
    doctor_note: str | None
    services: list[ServiceLine]
    result: VisitResultOut | None


class PastVisitList(ResponseModel):
    items: list[PastVisit]


class NotifyEarlierIn(RequestModel):
    enabled: bool


class AccountHolder(ResponseModel):
    full_name: str


class LinkAccountIn(RequestModel):
    email: Annotated[str, StringConstraints(min_length=3, max_length=254, to_lower=True)]
