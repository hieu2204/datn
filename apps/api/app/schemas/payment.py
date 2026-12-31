"""Dịch vụ đã làm và phiếu thu."""

from typing import Annotated

from pydantic import Field, StringConstraints

from app.enums import PaymentMethod, PaymentStatus
from app.schemas.base import Iso, RequestModel, ResponseModel

Money = Annotated[int, Field(ge=0, le=1_000_000_000)]


class ServiceLine(ResponseModel):
    # None là dòng phí khám.
    service_code: str | None
    name: str
    price: int
    quantity: int
    price_from: bool


class ServiceItemIn(RequestModel):
    service_code: Annotated[str, StringConstraints(min_length=1, max_length=50)]
    quantity: Annotated[int, Field(ge=1, le=20)]


class ServicesIn(RequestModel):
    items: Annotated[list[ServiceItemIn], Field(max_length=30)]


class PaymentQr(ResponseModel):
    qr_code: str
    bin: str
    account_number: str
    account_name: str
    description: str
    amount: int
    seconds_left: int


class PaymentOut(ResponseModel):
    status: PaymentStatus
    method: PaymentMethod
    amount: int
    note: str | None
    created_at: Iso
    paid_at: Iso | None
    qr: PaymentQr | None


class PaymentView(ResponseModel):
    code: str
    patient_name: str
    use_bhyt: bool
    lines: list[ServiceLine]
    amount: int
    payment: PaymentOut | None
    qr_enabled: bool
    # Phiếu tiền mặt thu trong ngày còn hủy được khi bấm nhầm.
    can_void: bool
    # Tiền QR đã nhận nhưng chưa thành phiếu "đã thu", cần đối soát. Người bệnh luôn thấy 0.
    amount_received: int


class VoidIn(RequestModel):
    reason: Annotated[str, StringConstraints(min_length=3, max_length=300)]


class PaymentIn(RequestModel):
    method: PaymentMethod
    # Giá thực tế của dịch vụ "giá từ": mã dịch vụ → giá.
    prices: dict[str, Money] = Field(default_factory=dict)
    bhyt_amount: Money | None = None
    note: Annotated[str, StringConstraints(max_length=300)] | None = None
