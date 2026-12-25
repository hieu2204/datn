"""Khung nghiệm thu: uvicorn thật ở cổng riêng, CSDL test, giới hạn tần suất bật như bản chạy.

Không import `app` ở đầu tệp: conftest được nạp trước khi pytest_configure chọn CSDL test.
"""

import asyncio
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

API_DIR = Path(__file__).resolve().parents[2]
ORIGIN = "http://localhost:3100"


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture(scope="session")
def server(database, tmp_path_factory):
    """Địa chỉ của uvicorn thật, 1 worker như start.ps1."""
    port = _free_port()
    log_path = tmp_path_factory.mktemp("uvicorn") / "api.log"
    command = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1"]
    with log_path.open("wb") as log:
        process = subprocess.Popen(
            [*command, "--port", str(port), "--no-access-log"],
            cwd=API_DIR,
            env=os.environ | {"RATE_LIMIT_ENABLED": "true"},
            stdout=log,
            stderr=log,
        )
        url = f"http://127.0.0.1:{port}/api/v1"
        try:
            for _ in range(120):
                try:
                    if httpx.get(f"{url}/health", timeout=5).json()["db"]:
                        break
                except httpx.TransportError:
                    assert process.poll() is None, log_path.read_text("utf-8", "replace")
                    time.sleep(0.5)
            else:
                pytest.fail("uvicorn không sẵn sàng sau 60 giây")
            yield url
        finally:
            process.terminate()
            process.wait(10)


@pytest.fixture
def token(db):
    """token(account) → giá trị cookie phiên."""
    from app.core.security import create_session

    def create(account):
        value = create_session(db, account)
        db.commit()
        return value

    return create


@pytest.fixture
def fire(server):
    """fire([(cookie, method, path, body), ...]) gửi mọi yêu cầu cùng lúc, trả phản hồi theo thứ tự.

    Phần tử cũng có thể là hàm async nhận `call` để nối nhiều bước thành một chuỗi.
    """
    from app.core.security import SESSION_COOKIE

    def run(jobs):
        async def main():
            limits = httpx.Limits(max_connections=None)
            async with httpx.AsyncClient(limits=limits, timeout=90) as client:

                async def call(cookie, method, path, body=None):
                    headers = {"Origin": ORIGIN}
                    if cookie:
                        headers["Cookie"] = f"{SESSION_COOKIE}={cookie}"
                    return await client.request(method, server + path, json=body, headers=headers)

                return await asyncio.gather(
                    *(job(call) if callable(job) else call(*job) for job in jobs)
                )

        return asyncio.run(main())

    return run


@pytest.fixture
def reset_limits(db):
    from app.models import RateLimit

    def reset():
        db.query(RateLimit).delete()
        db.commit()

    return reset
