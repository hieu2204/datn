"""Khai báo quyền. Mỗi route có đúng một `require(...)` hoặc `public(...)`.

    actor: Annotated[Actor, Depends(require(Role.patient))]
    actor: Annotated[Actor | None, Depends(public())]

tests/g0/test_permissions.py duyệt mọi route; thiếu khai báo thì đỏ.
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request

from app.core.errors import AppError, ErrorCode
from app.core.security import SESSION_COOKIE, Actor, resolve_session
from app.enums import Role

ANY_ROLE = tuple(Role)
MARKER = "antam_permission"
# Web gửi "1" khi màn hình tự làm mới mà không có ai thao tác. Bỏ header này đi chỉ làm phiên của
# chính mình sống lâu như trước, không cho thêm quyền gì.
IDLE_HEADER = "X-User-Idle"


def _actor_from(request: Request, token: str) -> Actor | None:
    return resolve_session(token, touch=request.headers.get(IDLE_HEADER) != "1")


def require(*roles: Role, temporary_password: bool = False) -> Callable[[Request], Actor]:
    """Bắt buộc đăng nhập và thuộc một trong các vai trò. Mọi vai trò: `require(*ANY_ROLE)`.

    `temporary_password`: cho cả người còn dùng mật khẩu tạm (chỉ dành cho việc đổi mật khẩu).
    """
    if not roles:
        raise ValueError("require() cần ít nhất một vai trò; mọi vai trò dùng ANY_ROLE")

    def dependency(request: Request) -> Actor:
        token = request.cookies.get(SESSION_COOKIE)
        if not token:
            raise AppError(ErrorCode.UNAUTHENTICATED)
        actor = _actor_from(request, token)
        if actor is None:
            raise AppError(ErrorCode.SESSION_EXPIRED)
        if actor.role not in roles:
            raise AppError(ErrorCode.FORBIDDEN)
        if actor.must_change_password and not temporary_password:
            raise AppError(ErrorCode.PASSWORD_CHANGE_REQUIRED)
        return actor

    setattr(dependency, MARKER, {"public": False, "roles": roles})
    return dependency


def public(*roles: Role, read_session: bool = True) -> Callable[[Request], Actor | None]:
    """Khách vào được (nhận None). Có `roles`: người đã đăng nhập phải thuộc vai trò đó.

    Phiên hết hạn coi như khách. `read_session=False`: ai cũng là khách, không đụng CSDL; dành cho
    route phải trả lời được cả khi CSDL hỏng.
    """

    def dependency(request: Request) -> Actor | None:
        token = request.cookies.get(SESSION_COOKIE)
        actor = _actor_from(request, token) if token and read_session else None
        if actor and roles and actor.role not in roles:
            raise AppError(ErrorCode.FORBIDDEN)
        return actor

    setattr(dependency, MARKER, {"public": True, "roles": roles})
    return dependency


# Kiểu tham số dùng lại trong router.
MaybeActor = Annotated[Actor | None, Depends(public())]
GuestOrPatient = Annotated[Actor | None, Depends(public(Role.patient))]
AnyActor = Annotated[Actor, Depends(require(*ANY_ROLE))]
PasswordActor = Annotated[Actor, Depends(require(*ANY_ROLE, temporary_password=True))]
PatientActor = Annotated[Actor, Depends(require(Role.patient))]
ReceptionistActor = Annotated[Actor, Depends(require(Role.receptionist))]
DoctorActor = Annotated[Actor, Depends(require(Role.doctor))]
StaffActor = Annotated[Actor, Depends(require(Role.receptionist, Role.doctor))]
AdminActor = Annotated[Actor, Depends(require(Role.admin))]
