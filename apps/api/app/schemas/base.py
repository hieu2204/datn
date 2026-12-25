"""Lớp nền và kiểu trường dùng lại."""

import re
from datetime import date, datetime
from typing import Annotated, Any, ClassVar

from fastapi import Depends, Query
from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    PlainSerializer,
    StringConstraints,
    WithJsonSchema,
    model_validator,
)

from app.core.clock import vn_iso

# Ngoài khoảng này phép cộng ngày có thể tràn số.
MIN_YEAR, MAX_YEAR = 1900, 2100


def _check_year[D: (date, datetime)](value: D) -> D:
    if not MIN_YEAR <= value.year <= MAX_YEAR:
        raise ValueError("Ngày không hợp lệ")
    return value


def _only_iso_datetime(value: Any) -> Any:
    # Pydantic nhận cả số giây; hợp đồng chỉ nhận chuỗi ISO.
    if isinstance(value, datetime) or (isinstance(value, str) and "T" in value):
        return value
    raise ValueError("Thời gian phải ở dạng ISO có múi giờ")


def _only_iso_date(value: Any) -> Any:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return value
    raise ValueError("Ngày phải ở dạng YYYY-MM-DD")


Iso = Annotated[
    AwareDatetime,
    BeforeValidator(_only_iso_datetime),
    AfterValidator(_check_year),
    PlainSerializer(vn_iso, return_type=str, when_used="json"),
    WithJsonSchema(
        {"type": "string", "format": "date-time", "examples": ["2026-12-23T09:00:00+07:00"]}
    ),
]
DateStr = Annotated[date, BeforeValidator(_only_iso_date), AfterValidator(_check_year)]


def _normalize_phone(value: str) -> str:
    digits = re.sub(r"[\s.\-()]", "", value)
    if digits.startswith("+84"):
        digits = "0" + digits[3:]
    if not re.fullmatch(r"0[0-9]{9}", digits):
        raise ValueError("Số điện thoại phải có 10 chữ số, bắt đầu bằng 0")
    return digits


def _normalize_bhyt(value: str) -> str:
    compact = re.sub(r"[\s\-]", "", value).upper()
    if not re.fullmatch(r"[A-Z]{2}[0-9]{13}", compact):
        raise ValueError("Mã thẻ BHYT gồm 2 chữ cái và 13 chữ số")
    return compact


def _check_password(value: str) -> str:
    if not (any(char.isalpha() for char in value) and any(char.isdigit() for char in value)):
        raise ValueError("Mật khẩu cần có cả chữ và số")
    return value


Email = Annotated[EmailStr, AfterValidator(str.lower)]
Phone = Annotated[str, StringConstraints(max_length=20), AfterValidator(_normalize_phone)]
BhytNumber = Annotated[str, StringConstraints(max_length=30), AfterValidator(_normalize_bhyt)]
FullName = Annotated[str, StringConstraints(min_length=2, max_length=100)]
Password = Annotated[
    str,
    StringConstraints(strip_whitespace=False, min_length=1, max_length=128),
]
NewPassword = Annotated[
    str,
    StringConstraints(strip_whitespace=False, min_length=8, max_length=128),
    AfterValidator(_check_password),
]
Reason = Annotated[str, StringConstraints(max_length=500)]
Rating = Annotated[int, Field(ge=1, le=5)]
Weekday = Annotated[int, Field(ge=1, le=7, description="1 = thứ Hai … 7 = Chủ nhật")]


class ResponseModel(BaseModel):
    # defaults_required: trường có mặc định vẫn luôn có mặt trong phản hồi,
    # nên kiểu TypeScript sinh ra không bị thành tùy chọn.
    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        json_schema_serialization_defaults_required=True,
    )


class RequestModel(BaseModel):
    # from_attributes: vài kiểu (Shift, Criteria) còn được lồng trong phản hồi.
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, populate_by_name=True, from_attributes=True
    )

    @model_validator(mode="before")
    @classmethod
    def _reject_nul(cls, data: Any) -> Any:
        # PostgreSQL không lưu được ký tự NUL; để lọt sẽ thành lỗi 500.
        if isinstance(data, dict):
            for name, value in data.items():
                values = value if isinstance(value, list) else [value]
                if any(isinstance(item, str) and "\x00" in item for item in values):
                    raise ValueError(f"{name} có ký tự không hợp lệ")
        return data


class PatchModel(RequestModel):
    """Thân PATCH/PUT từng phần: đọc bằng `body.model_dump(exclude_unset=True)`.

    Gửi null chỉ được với trường nằm trong `nullable` (nghĩa là xóa giá trị).
    """

    nullable: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def _reject_null(self) -> "PatchModel":
        for name in self.model_fields_set - self.nullable:
            if getattr(self, name) is None:
                raise ValueError(f"{name} không được để trống")
        return self


class Page[T](ResponseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class PageParams:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1, le=10_000)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


Paging = Annotated[PageParams, Depends()]
SearchQuery = Annotated[str | None, Query(max_length=100)]
