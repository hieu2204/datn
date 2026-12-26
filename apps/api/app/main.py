"""Ứng dụng FastAPI: gom router, middleware, xử lý lỗi, tài liệu OpenAPI."""

import importlib
import pkgutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, FastAPI
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select

from app import routers
from app.core import safe_logs
from app.core.config import settings
from app.core.db import SessionLocal, engine
from app.core.errors import register_error_handlers
from app.core.middleware import GuardMiddleware
from app.mail import outbox
from app.models import Account
from app.schemas.common import ErrorOut

API_PREFIX = "/api/v1"
DEV_ONLY = {"dev"}

safe_logs.install()
safe_logs.add_time()


def reject_demo_accounts() -> None:
    with SessionLocal() as db:
        if db.scalar(select(Account.id).where(Account.is_demo).limit(1)):
            raise RuntimeError("production không được khởi động khi còn tài khoản mẫu")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if settings.app_env == "production":
        await run_in_threadpool(reject_demo_accounts)
        outbox.warn_if_not_sending()
    yield
    engine.dispose()


def collect_routers(app_env: str) -> list[APIRouter]:
    names = sorted(module.name for module in pkgutil.iter_modules(routers.__path__))
    return [
        importlib.import_module(f"app.routers.{name}").router
        for name in names
        if name not in DEV_ONLY or app_env == "dev"
    ]


def create_app(app_env: str | None = None) -> FastAPI:
    app_env = app_env or settings.app_env
    show_docs = app_env != "production"
    app = FastAPI(
        title="An Tâm API",
        version="1.0.0",
        lifespan=lifespan,
        openapi_url=f"{API_PREFIX}/openapi.json" if show_docs else None,
        docs_url=f"{API_PREFIX}/docs" if show_docs else None,
        redoc_url=None,
    )
    for router in collect_routers(app_env):
        app.include_router(
            router,
            prefix=API_PREFIX,
            responses={"default": {"model": ErrorOut, "description": "Lỗi, xem ErrorOut"}},
        )
    register_error_handlers(app)
    app.add_middleware(GuardMiddleware)
    _drop_default_422(app)
    return app


def _drop_default_422(app: FastAPI) -> None:
    """Lỗi dữ liệu của ta là 400 với ErrorOut, nên bỏ mô tả 422 FastAPI tự thêm."""
    build = app.openapi

    def openapi() -> dict[str, Any]:
        schema = build()
        for operations in schema["paths"].values():
            for operation in operations.values():
                operation["responses"].pop("422", None)
        for name in ("HTTPValidationError", "ValidationError"):
            schema["components"]["schemas"].pop(name, None)
        return schema

    app.openapi = openapi


app = create_app()
