"""Kết nối CSDL.

Hàm trong services/ không commit. Route ghi dữ liệu dùng `with db.begin():`,
nơi không có request (tool AI, worker) dùng `with SessionLocal.begin() as db:`.
"""

import inspect
from collections.abc import Callable, Iterator
from functools import wraps
from typing import Annotated, Any

from fastapi import Depends
from fastapi.routing import APIRoute
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.database_url.get_secret_value(),
    pool_size=10,
    max_overflow=10,
    pool_pre_ping=True,
    # Tham số câu lệnh có thể chứa lý do khám, số điện thoại: không đưa vào lỗi hay log.
    hide_parameters=True,
    connect_args={"options": "-c timezone=UTC", "connect_timeout": 5},
)

SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db


Db = Annotated[Session, Depends(get_db)]


def _release_after(endpoint: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(endpoint)
    def run(*args: Any, **kwargs: Any) -> Any:
        try:
            return endpoint(*args, **kwargs)
        finally:
            for value in kwargs.values():
                if isinstance(value, Session):
                    value.close()

    return run


class DbRoute(APIRoute):
    """Trả kết nối ngay khi hàm route xong, không đợi FastAPI dọn `get_db`.

    Giữa hai lúc đó FastAPI còn cần một luồng để dựng JSON. Khi đông, mọi luồng đều đang chờ kết nối
    nên yêu cầu đã xong không có luồng để trả kết nối: cả hệ thống đứng 30 giây rồi báo lỗi 500.
    Vì vậy hàm route phải trả về schema đã dựng xong, không trả đối tượng ORM.
    """

    def __init__(self, path: str, endpoint: Callable[..., Any], **options: Any) -> None:
        if not inspect.iscoroutinefunction(endpoint):
            endpoint = _release_after(endpoint)
        super().__init__(path, endpoint, **options)
