"""Mỗi route khai đúng một quyền và ứng dụng khớp bảng endpoint của hợp đồng."""

from typing import Annotated

import pytest
from fastapi import Depends, FastAPI

from app.core.permissions import AnyActor, public, require
from app.enums import Role
from app.main import create_app
from tests.contract import api_routes, differences, from_contract, permission_markers


def undeclared(app) -> list[str]:
    return [
        f"{method} {path}"
        for method, path, route in api_routes(app)
        if len(permission_markers(route.dependant)) != 1
    ]


def test_every_route_declares_one_permission():
    app = create_app("dev")
    assert len(api_routes(app)) >= 83
    assert undeclared(app) == []


def test_checker_catches_missing_and_double_permission():
    app = FastAPI()

    @app.get("/none")
    def no_permission(): ...

    @app.get("/two")
    def two_permissions(a: AnyActor, b: Annotated[None, Depends(public())]): ...

    assert undeclared(app) == ["GET /none", "GET /two"]


def test_app_matches_contract():
    assert len(from_contract()) == 127
    assert differences(create_app("dev")) == []


@pytest.mark.parametrize("app_env", ["test", "production"])
def test_dev_routes_only_in_dev(app_env):
    assert not [path for _, path, _ in api_routes(create_app(app_env)) if "/dev/" in path]


def test_require_needs_a_role():
    with pytest.raises(ValueError):
        require()


@pytest.mark.parametrize("role", list(Role))
def test_role_matrix_on_real_routes(login, role):
    """Mỗi vai trò gọi một route của từng nhóm; đúng quyền thì tới được thân hàm."""
    client = login(role.value)
    reached = {
        path: client.get(f"/api/v1{path}").status_code not in (401, 403)
        for path in ("/patients", "/staff/queue", "/staff/my-week", "/admin/settings")
    }
    assert reached == {
        "/patients": role == Role.patient,
        "/staff/queue": role == Role.receptionist,
        "/staff/my-week": role == Role.doctor,
        "/admin/settings": role == Role.admin,
    }
    chat = client.post(
        "/api/v1/chat/messages",
        json={"conversation_id": None, "client_message_id": "12345678-abcd", "text": "Xin chào"},
    )
    assert (chat.status_code == 403) == (role != Role.patient)


def test_guest_gets_unauthenticated(client):
    response = client.get("/api/v1/patients")
    assert (response.status_code, response.json()["code"]) == (401, "UNAUTHENTICATED")
