"""Đọc bảng endpoint từ docs/HOP-DONG-KY-THUAT.md rồi đối chiếu với ứng dụng.

Chạy: python -m tests.contract
"""

import re
import sys
from pathlib import Path
from typing import Any, NamedTuple

from fastapi.routing import iter_route_contexts

from app.core.permissions import MARKER
from app.enums import Role
from app.main import API_PREFIX, create_app

CONTRACT = Path(__file__).resolve().parents[3] / "docs" / "HOP-DONG-KY-THUAT.md"
ROW = re.compile(r"^\| (GET|POST|PUT|PATCH|DELETE) \| `([^`?]+)(\?[^`]*)?` \| ([^|]+?) \| (.*)\|$")

ALL = frozenset(Role)
PERMISSIONS = {
    "K": (True, frozenset()),
    "K, BN": (True, frozenset({Role.patient})),
    "TK": (False, ALL),
    "BN": (False, frozenset({Role.patient})),
    "LT": (False, frozenset({Role.receptionist})),
    "BS": (False, frozenset({Role.doctor})),
    "LT, BS": (False, frozenset({Role.receptionist, Role.doctor})),
    "AD": (False, frozenset({Role.admin})),
}


class Endpoint(NamedTuple):
    public: bool
    roles: frozenset[Role]
    status: int
    query: frozenset[str]


def _shape(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{}", path)


def from_contract() -> dict[tuple[str, str], Endpoint]:
    endpoints = {}
    for line in CONTRACT.read_text(encoding="utf-8").splitlines():
        if match := ROW.match(line):
            method, path, query, permission, answer = match.groups()
            public, roles = PERMISSIONS[permission]
            status = re.search(r"→ (20[0-9]|302)\b", answer)
            endpoints[method, _shape(path)] = Endpoint(
                public,
                roles,
                int(status.group(1)) if status else 200,
                frozenset(re.findall(r"([a-z_]+)=", query or "")),
            )
    return endpoints


def permission_markers(dependant: Any) -> list[dict[str, Any]]:
    found = [getattr(dependant.call, MARKER)] if hasattr(dependant.call, MARKER) else []
    for child in dependant.dependencies:
        found += permission_markers(child)
    return found


def from_app(app: Any) -> dict[tuple[str, str], Endpoint]:
    """Đọc từ OpenAPI (đường dẫn, mã, query) và từ khai báo quyền của route."""
    endpoints = {}
    for method, path, route in api_routes(app):
        operation = app.openapi()["paths"][path][method.lower()]
        (permission,) = permission_markers(route.dependant)
        endpoints[method, _shape(path.removeprefix(API_PREFIX))] = Endpoint(
            permission["public"],
            frozenset(permission["roles"]),
            route.status_code or 200,
            frozenset(p["name"] for p in operation.get("parameters", []) if p["in"] == "query"),
        )
    return endpoints


def api_routes(app: Any) -> list[tuple[str, str, Any]]:
    return [
        (method, route.path, route)
        for route in iter_route_contexts(app.routes)
        # /docs và /openapi.json là route Starlette thuần, không có dependant.
        if getattr(route, "dependant", None) is not None
        for method in sorted(route.methods)
    ]


def differences(app: Any) -> list[str]:
    expected, actual = from_contract(), from_app(app)
    problems = [f"thiếu {method} {path}" for method, path in expected.keys() - actual.keys()]
    problems += [f"thừa {method} {path}" for method, path in actual.keys() - expected.keys()]
    for key in expected.keys() & actual.keys():
        want, have = expected[key], actual[key]
        # So phần quyền và mã trả về; query trong hợp đồng phải nằm trong ứng dụng.
        if want[:3] != have[:3]:
            problems.append(f"lệch {key}: hợp đồng {want[:3]}, ứng dụng {have[:3]}")
        if missing := want.query - have.query:
            problems.append(f"thiếu query {sorted(missing)} ở {key}")
    return sorted(problems)


def main() -> int:
    app = create_app("dev")
    problems = differences(app)
    print(f"Hợp đồng: {len(from_contract())} endpoint. Ứng dụng: {len(from_app(app))}.")
    print("\n".join(problems) or "Khớp hoàn toàn.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
