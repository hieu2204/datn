"""Middleware ASGI thuần: không gom thân phản hồi nên không cản SSE."""

import logging

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings
from app.core.errors import AppError, ErrorCode, error_response

logger = logging.getLogger("antam")

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# Thân lớn nhất hợp lệ là một tài liệu tri thức 100.000 ký tự.
MAX_BODY_BYTES = 1_000_000


class GuardMiddleware:
    """Kiểm CSRF, chặn ký tự NUL trong URL và thân quá lớn, đổi lỗi lạ thành INTERNAL.

    Mọi phản hồi có `nosniff` và, nếu route không tự đặt, `no-store`: phần lớn là dữ liệu cá nhân.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = False
        received = 0

        async def limited_receive() -> Message:
            # Đếm thật vì Content-Length có thể thiếu khi gửi theo từng khúc.
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BODY_BYTES:
                raise AppError(ErrorCode.VALIDATION_ERROR)
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("Cache-Control", "no-store")
            await send(message)

        rejection = check_request(scope)
        if rejection:
            await error_response(rejection)(scope, receive, tracked_send)
            return

        try:
            await self.app(scope, limited_receive, tracked_send)
        except Exception:
            # Không ghi query hay thân yêu cầu, chỉ đường dẫn và vết lỗi.
            logger.exception("Lỗi không lường trước ở %s %s", scope["method"], scope["path"])
            if started:
                # Lỗi gốc đã ghi ở trên; để nó đi tiếp thì uvicorn ghi lại kèm dữ liệu.
                raise RuntimeError("Lỗi sau khi đã bắt đầu trả lời") from None
            await error_response(AppError(ErrorCode.INTERNAL))(scope, receive, tracked_send)


def check_request(scope: Scope) -> AppError | None:
    # PostgreSQL không lưu được ký tự NUL; để lọt sẽ thành lỗi 500.
    if "\x00" in scope["path"] or b"%00" in scope["query_string"]:
        return AppError(ErrorCode.VALIDATION_ERROR)
    if scope["method"] in SAFE_METHODS:
        return None

    headers = Headers(scope=scope)
    if headers.get("origin") != settings.web_origin:
        return AppError(ErrorCode.CSRF_FAILED)
    has_body = headers.get("content-length", "0") != "0" or "transfer-encoding" in headers
    content_type = headers.get("content-type", "").split(";")[0].strip().lower()
    if has_body and content_type != "application/json":
        return AppError(ErrorCode.CSRF_FAILED)
    return None
