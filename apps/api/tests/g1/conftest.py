from collections.abc import Callable, Iterator
from typing import Any

import pytest


@pytest.fixture(scope="module")
def seeded(wipe_db: Callable[[], None]) -> Iterator[Any]:
    """CSDL đã demo-reset, giả như chạy lúc 15:00 thứ Tư 23/12/2026. Dùng với marker keep_db."""
    from app.core.db import SessionLocal
    from app.seed import demo
    from tests.g1.helpers import vn

    wipe_db()
    with SessionLocal.begin() as db:
        plan = demo.reset(db, vn("2026-12-23 15:00"))
    yield plan
    wipe_db()
