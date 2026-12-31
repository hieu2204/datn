"""Mã lỗi, AppError và cách đổi mọi lỗi về một thân JSON (hợp đồng mục 6)."""

from datetime import datetime
from enum import StrEnum
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.clock import vn_iso
from app.core.emergency import CALL_EMERGENCY


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "VALIDATION_ERROR"
    OTP_INVALID = "OTP_INVALID"
    OTP_EXPIRED = "OTP_EXPIRED"
    OTP_LOCKED = "OTP_LOCKED"
    RESET_TOKEN_INVALID = "RESET_TOKEN_INVALID"
    GOOGLE_EXPIRED = "GOOGLE_EXPIRED"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    SESSION_EXPIRED = "SESSION_EXPIRED"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    FORBIDDEN = "FORBIDDEN"
    PASSWORD_CHANGE_REQUIRED = "PASSWORD_CHANGE_REQUIRED"
    CSRF_FAILED = "CSRF_FAILED"
    ACCOUNT_LOCKED = "ACCOUNT_LOCKED"
    NOT_FOUND = "NOT_FOUND"
    SLOT_TAKEN = "SLOT_TAKEN"
    SLOT_UNAVAILABLE = "SLOT_UNAVAILABLE"
    HOLD_EXISTS = "HOLD_EXISTS"
    HOLD_EXPIRED = "HOLD_EXPIRED"
    LIMIT_UPCOMING = "LIMIT_UPCOMING"
    LIMIT_PROFILES = "LIMIT_PROFILES"
    PATIENT_BUSY = "PATIENT_BUSY"
    PATIENT_IN_USE = "PATIENT_IN_USE"
    TOO_LATE = "TOO_LATE"
    MAX_RESCHEDULES = "MAX_RESCHEDULES"
    INVALID_STATE = "INVALID_STATE"
    DOCTOR_BUSY = "DOCTOR_BUSY"
    CHECKIN_WRONG_DAY = "CHECKIN_WRONG_DAY"
    CHECKIN_TOO_LATE = "CHECKIN_TOO_LATE"
    REVIEW_NOT_ALLOWED = "REVIEW_NOT_ALLOWED"
    LEAVE_CONFLICT = "LEAVE_CONFLICT"
    CONVERSATION_LOCKED = "CONVERSATION_LOCKED"
    CHAT_GUEST_DISABLED = "CHAT_GUEST_DISABLED"
    RATE_LIMITED = "RATE_LIMITED"
    PAYMENT_UNAVAILABLE = "PAYMENT_UNAVAILABLE"
    INTERNAL = "INTERNAL"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"


# Mã → (HTTP, câu mặc định cho người dùng).
CATALOG: dict[ErrorCode, tuple[int, str]] = {
    ErrorCode.PAYMENT_UNAVAILABLE: (
        502,
        "Chưa kết nối được cổng thanh toán. Hãy thu tiền mặt hoặc thử lại.",
    ),
    ErrorCode.VALIDATION_ERROR: (400, "Thông tin chưa hợp lệ. Vui lòng kiểm tra lại."),
    ErrorCode.OTP_INVALID: (400, "Mã xác thực không đúng."),
    ErrorCode.OTP_EXPIRED: (400, "Mã xác thực đã hết hạn. Vui lòng lấy mã mới."),
    ErrorCode.OTP_LOCKED: (429, "Bạn đã nhập sai quá nhiều lần. Vui lòng thử lại sau."),
    ErrorCode.RESET_TOKEN_INVALID: (400, "Yêu cầu đặt lại mật khẩu đã hết hạn hoặc không đúng."),
    ErrorCode.GOOGLE_EXPIRED: (400, "Lượt đăng nhập bằng Google đã hết hạn. Vui lòng thử lại."),
    ErrorCode.UNAUTHENTICATED: (401, "Vui lòng đăng nhập để tiếp tục."),
    ErrorCode.SESSION_EXPIRED: (401, "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."),
    ErrorCode.INVALID_CREDENTIALS: (401, "Email hoặc mật khẩu không đúng."),
    ErrorCode.FORBIDDEN: (403, "Bạn không có quyền thực hiện thao tác này."),
    ErrorCode.PASSWORD_CHANGE_REQUIRED: (403, "Hãy đổi mật khẩu tạm trước khi tiếp tục."),
    ErrorCode.CSRF_FAILED: (403, "Yêu cầu không hợp lệ. Vui lòng tải lại trang."),
    ErrorCode.ACCOUNT_LOCKED: (403, "Tài khoản đang tạm khóa đặt lịch do vắng mặt nhiều lần."),
    ErrorCode.NOT_FOUND: (404, "Không tìm thấy nội dung bạn cần."),
    ErrorCode.SLOT_TAKEN: (409, "Giờ này vừa có người chọn. Vui lòng chọn giờ khác."),
    ErrorCode.SLOT_UNAVAILABLE: (409, "Không thể đặt giờ này. Vui lòng chọn giờ khác."),
    ErrorCode.HOLD_EXISTS: (409, "Bạn đang giữ một giờ khám khác."),
    ErrorCode.HOLD_EXPIRED: (409, "Thời gian giữ chỗ đã hết. Vui lòng chọn lại giờ khám."),
    ErrorCode.LIMIT_UPCOMING: (409, "Bạn đã đạt số lịch hẹn sắp tới tối đa."),
    ErrorCode.LIMIT_PROFILES: (409, "Bạn đã đạt số hồ sơ người khám tối đa."),
    ErrorCode.PATIENT_BUSY: (409, "Người khám đã có lịch khác vào giờ này."),
    ErrorCode.PATIENT_IN_USE: (409, "Hồ sơ này còn lịch hẹn sắp tới nên chưa thể xóa."),
    ErrorCode.TOO_LATE: (409, "Đã quá hạn đổi hoặc hủy lịch hẹn này."),
    ErrorCode.MAX_RESCHEDULES: (409, "Lịch hẹn này đã đổi đủ số lần cho phép."),
    ErrorCode.INVALID_STATE: (409, "Trạng thái hiện tại không cho phép thao tác này."),
    ErrorCode.DOCTOR_BUSY: (409, "Bác sĩ đang khám một người bệnh khác."),
    ErrorCode.CHECKIN_WRONG_DAY: (409, "Lịch hẹn không phải ngày hôm nay."),
    ErrorCode.CHECKIN_TOO_LATE: (409, "Đã quá giờ tiếp nhận của lịch hẹn này."),
    ErrorCode.REVIEW_NOT_ALLOWED: (409, "Lịch hẹn này không thể gửi đánh giá."),
    ErrorCode.LEAVE_CONFLICT: (409, "Thay đổi này ảnh hưởng tới lịch hẹn đã đặt."),
    ErrorCode.CONVERSATION_LOCKED: (
        409,
        "Cuộc trò chuyện có dấu hiệu khẩn cấp nên không thể đặt lịch. "
        f"Hãy gọi {CALL_EMERGENCY} nếu nguy cấp.",
    ),
    ErrorCode.CHAT_GUEST_DISABLED: (403, "Vui lòng đăng nhập để dùng trợ lý AI."),
    ErrorCode.RATE_LIMITED: (429, "Bạn thao tác quá nhanh. Vui lòng thử lại sau ít phút."),
    ErrorCode.INTERNAL: (500, "Hệ thống đang gặp sự cố. Vui lòng thử lại sau."),
    ErrorCode.NOT_IMPLEMENTED: (501, "Chức năng này chưa sẵn sàng."),
}


class AppError(Exception):
    """Lỗi nghiệp vụ. Ném trong `with db.begin():` thì giao dịch được hoàn lại."""

    def __init__(
        self,
        code: ErrorCode | str,
        message: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.code = ErrorCode(code)
        self.status, default_message = CATALOG[self.code]
        self.message = message or default_message
        self.details = details or {}
        super().__init__(self.code.value)

    def body(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "message": self.message,
            "details": jsonable_encoder(self.details, custom_encoder={datetime: vn_iso}),
        }


def error_response(error: AppError) -> JSONResponse:
    headers = {}
    if "retry_after" in error.details:
        headers["Retry-After"] = str(error.details["retry_after"])
    return JSONResponse(error.body(), status_code=error.status, headers=headers)


# Loại lỗi của Pydantic → câu tiếng Việt. Validator tự viết ném ValueError("câu tiếng Việt").
_VALIDATION_MESSAGES = {
    "missing": "Bắt buộc nhập",
    "string_type": "Phải là chữ",
    "string_too_short": "Tối thiểu {min_length} ký tự",
    "string_too_long": "Tối đa {max_length} ký tự",
    "string_pattern_mismatch": "Không đúng định dạng",
    "enum": "Giá trị không nằm trong danh sách cho phép",
    "literal_error": "Giá trị không nằm trong danh sách cho phép",
    "union_tag_invalid": "Giá trị không nằm trong danh sách cho phép",
    "union_tag_not_found": "Bắt buộc nhập",
    "greater_than_equal": "Phải từ {ge} trở lên",
    "less_than_equal": "Không được quá {le}",
    "greater_than": "Phải lớn hơn {gt}",
    "less_than": "Phải nhỏ hơn {lt}",
    "timezone_aware": "Thời gian phải có múi giờ",
    "too_long": "Tối đa {max_length} mục",
    "too_short": "Tối thiểu {min_length} mục",
    "extra_forbidden": "Trường này không được phép gửi",
    "json_invalid": "Nội dung gửi lên không phải JSON hợp lệ",
}


def _validation_message(error: dict[str, Any]) -> str:
    context = error.get("ctx") or {}
    if error["type"] == "value_error":
        cause = context.get("error")
        # Chỉ câu do ta viết mới là ValueError thuần; thư viện dùng lớp con hoặc câu tiếng Anh.
        return str(cause) if type(cause) is ValueError else "Không đúng định dạng"
    template = _VALIDATION_MESSAGES.get(error["type"])
    return template.format(**context) if template else "Giá trị không hợp lệ"


def validation_error(errors: list[dict[str, Any]]) -> AppError:
    fields: dict[str, str] = {}
    for error in errors:
        location = [str(part) for part in error["loc"]]
        if location and location[0] in {"body", "query", "path", "header", "cookie"}:
            location = location[1:]
        # json_invalid có vị trí là số ký tự, không phải tên trường.
        name = "body" if error["type"] == "json_invalid" else ".".join(location) or "body"
        fields.setdefault(name, _validation_message(error))
    return AppError(ErrorCode.VALIDATION_ERROR, details={"fields": fields})


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, error: AppError) -> JSONResponse:
        return error_response(error)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_: Request, error: RequestValidationError) -> JSONResponse:
        return error_response(validation_error(list(error.errors())))

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(_: Request, error: StarletteHTTPException) -> JSONResponse:
        if error.status_code in (404, 405):
            return error_response(AppError(ErrorCode.NOT_FOUND))
        if error.status_code < 500:
            return error_response(AppError(ErrorCode.VALIDATION_ERROR))
        return error_response(AppError(ErrorCode.INTERNAL))

    @app.exception_handler(NotImplementedError)
    async def handle_not_implemented(_: Request, __: NotImplementedError) -> JSONResponse:
        return error_response(AppError(ErrorCode.NOT_IMPLEMENTED))
