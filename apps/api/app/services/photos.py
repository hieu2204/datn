"""Ảnh bác sĩ quản trị viên tải lên: kiểm, nén lại thành WebP và lưu trên máy chủ."""

import base64
import binascii
import io
import re
import uuid
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings
from app.services.catalog import invalid

URL_PREFIX = "/api/v1/media/doctors/"
_NAME = re.compile(r"[0-9a-f]{32}\.webp")
_FORMATS = ("JPEG", "PNG", "WEBP")
_MAX_PIXELS = 30_000_000
_MAX_SIDE = 900


def _folder() -> Path:
    return settings.upload_dir / "doctors"


def path_of(name: str) -> Path | None:
    """Chỉ nhận đúng tên do máy chủ đặt, nên không đi ra ngoài thư mục ảnh được."""
    if not _NAME.fullmatch(name):
        return None
    path = _folder() / name
    return path if path.is_file() else None


def save(data: str) -> str:
    """Trả địa chỉ công khai của ảnh. Vẽ lại ảnh nên bỏ luôn thông tin ẩn như vị trí chụp."""
    wrong = invalid("image", "Chọn ảnh JPG, PNG hoặc WebP")
    try:
        raw = base64.b64decode(data, validate=True)
        with Image.open(io.BytesIO(raw), formats=_FORMATS) as source:
            # Kiểm kích thước trước khi giải nén để tệp nhỏ không chiếm hết RAM.
            if source.width * source.height > _MAX_PIXELS:
                raise invalid("image", "Ảnh quá lớn")
            picture = ImageOps.exif_transpose(source).convert("RGB")
    except (binascii.Error, UnidentifiedImageError, OSError, ValueError) as error:
        raise wrong from error
    picture.thumbnail((_MAX_SIDE, _MAX_SIDE))
    name = f"{uuid.uuid4().hex}.webp"
    _folder().mkdir(parents=True, exist_ok=True)
    picture.save(_folder() / name, "WEBP", quality=82)
    return URL_PREFIX + name


def remove(url: str | None) -> None:
    """Xóa ảnh đã tải lên; ảnh có sẵn của web thì để yên."""
    if url and url.startswith(URL_PREFIX) and (path := path_of(url.removeprefix(URL_PREFIX))):
        path.unlink(missing_ok=True)
