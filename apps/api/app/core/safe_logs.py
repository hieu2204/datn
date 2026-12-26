"""Vết lỗi trong log chỉ có loại lỗi và vị trí mã, không có nội dung lỗi.

PostgreSQL chép cả dòng dữ liệu vào câu báo lỗi ("Failing row contains ..."), Pydantic chép giá trị
bị từ chối. Cả hai có thể là lý do khám, số điện thoại hay nội dung chat.
"""

import logging
import traceback

# Có múi giờ vì container chạy giờ UTC còn máy cá nhân chạy giờ Việt Nam.
LINE_FORMAT = logging.Formatter(
    "%(asctime)s %(levelname)s %(name)s %(message)s", "%Y-%m-%dT%H:%M:%S%z"
)

LOGGERS = ("antam", "antam.ai", "antam.mail", "antam.worker")


def describe(error: BaseException) -> str:
    blocks = []
    current: BaseException | None = error
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        name = f"{type(current).__module__}.{type(current).__qualname__}"
        # Tên ràng buộc là của lược đồ, không phải dữ liệu, và đủ để biết hỏng luật nào.
        constraint = getattr(getattr(current, "diag", None), "constraint_name", None)
        frames = "".join(traceback.format_tb(current.__traceback__))
        blocks.append(f"{name}{f' ({constraint})' if constraint else ''}\n{frames}".rstrip())
        hidden = current.__suppress_context__
        current = current.__cause__ or (None if hidden else current.__context__)
    return "\nGây ra bởi: ".join(blocks)


class _HideErrorText(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if record.exc_info and record.exc_info[1] is not None:
            record.exc_text = describe(record.exc_info[1])
            record.exc_info = None
        return True


def install() -> None:
    """Gắn vào từng logger: bộ lọc của logger cha không chạy cho dòng log của logger con."""
    for name in LOGGERS:
        logger = logging.getLogger(name)
        if not any(isinstance(item, _HideErrorText) for item in logger.filters):
            logger.addFilter(_HideErrorText())


def add_time() -> None:
    """Thêm giờ vào log của API. Uvicorn đã gắn handler của nó trước khi nạp ứng dụng."""
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(LINE_FORMAT)
        root.addHandler(handler)
    for handler in logging.getLogger("uvicorn").handlers:
        handler.setFormatter(LINE_FORMAT)
