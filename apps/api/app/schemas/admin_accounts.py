"""Quản lý tài khoản và nhật ký thao tác (hợp đồng mục 8.5)."""

from typing import Annotated, Any, ClassVar, Literal

from pydantic import StringConstraints

from app.enums import AccountStatus, Role
from app.schemas.base import (
    Email,
    FullName,
    Iso,
    Page,
    PatchModel,
    Phone,
    RequestModel,
    ResponseModel,
)

DoctorId = Annotated[str, StringConstraints(min_length=1, max_length=100)]


class AdminAccount(ResponseModel):
    id: str
    email: str
    full_name: str
    phone_masked: str | None
    role: Role
    doctor_id: str | None
    doctor_name: str | None
    status: AccountStatus
    must_change_password: bool
    booking_locked_until: Iso | None
    # Lịch sắp tới của tài khoản bệnh nhân: khóa tài khoản không tự hủy các lịch này.
    upcoming_count: int
    last_login_at: Iso | None
    created_at: Iso
    is_self: bool


class AdminAccountPage(Page[AdminAccount]):
    pass


class StaffAccountCreate(RequestModel):
    email: Email
    full_name: FullName
    phone: Phone | None = None
    role: Literal["receptionist", "doctor", "admin"]
    doctor_id: DoctorId | None = None


class AccountUpdate(PatchModel):
    nullable: ClassVar[frozenset[str]] = frozenset({"phone"})

    full_name: FullName | None = None
    phone: Phone | None = None


class TemporaryPassword(ResponseModel):
    """Mật khẩu tạm chỉ có trong phản hồi này, máy chủ chỉ giữ bản băm."""

    account: AdminAccount
    temporary_password: str


class AuditItem(ResponseModel):
    id: str
    at: Iso
    actor_id: str
    actor_name: str | None
    actor_role: Role
    action: str
    entity: str
    entity_id: str
    # Tên bác sĩ hoặc nhân viên bị tác động; không bao giờ là tên bệnh nhân.
    target_name: str | None
    # Tên trường và giá trị cũ, mới của cấu hình; không có dữ liệu cá nhân.
    detail: dict[str, Any] | None


class AuditPage(Page[AuditItem]):
    pass
