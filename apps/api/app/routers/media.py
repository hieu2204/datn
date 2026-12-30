"""Trả ảnh đã tải lên."""

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.core.db import DbRoute
from app.core.errors import AppError, ErrorCode
from app.core.permissions import public
from app.services import photos

router = APIRouter(prefix="/media", tags=["media"], route_class=DbRoute)


# Tên tệp đổi mỗi lần tải lên nên trình duyệt được giữ lâu.
@router.get("/doctors/{file_name}", response_class=FileResponse, dependencies=[Depends(public())])
def doctor_photo(file_name: str) -> FileResponse:
    path = photos.path_of(file_name)
    if path is None:
        raise AppError(ErrorCode.NOT_FOUND)
    return FileResponse(
        path,
        media_type="image/webp",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )
