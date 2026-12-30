"""Tính lại vector cho mọi tài liệu đang có, ví dụ sau khi mới tải mô hình.

python -m app.ai.embed_index
"""

from sqlalchemy import select

from app.ai import embed, kb
from app.core.db import SessionLocal
from app.models import KbDocument


def main() -> None:
    if not embed.available():
        raise SystemExit("Chưa có mô hình. Chạy: python -m app.ai.fetch_model")
    with SessionLocal.begin() as db:
        total = sum(kb.embed_chunks(db, item) for item in db.scalars(select(KbDocument)).all())
    print(f"Đã tính vector cho {total} đoạn")


if __name__ == "__main__":
    main()
