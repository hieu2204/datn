"""Tạo lại CSDL test: python -m app.testdb antam_test_<tên>"""

import re
import sys
from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.engine import URL

from alembic import command
from app.core.config import settings

API_DIR = Path(__file__).resolve().parents[1]
NAME_PATTERN = re.compile(r"antam_test_[a-z0-9_]{1,40}")


def url_for(name: str) -> URL:
    return make_url(settings.database_url.get_secret_value()).set(database=name)


def alembic_config(name: str) -> Config:
    config = Config(API_DIR / "alembic.ini")
    config.attributes["url"] = url_for(name)
    return config


def create_empty(name: str) -> None:
    """Xóa rồi tạo CSDL trống. Từ chối mọi tên không phải CSDL test."""
    if not NAME_PATTERN.fullmatch(name):
        raise ValueError(f"Chỉ tạo lại CSDL có tên antam_test_..., không phải {name!r}")
    admin = create_engine(url_for("postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
            connection.execute(text(f"CREATE DATABASE {name}"))
            # Dữ liệu test mất cũng không sao, đổi lấy tốc độ.
            connection.execute(text(f"ALTER DATABASE {name} SET synchronous_commit = off"))
    finally:
        admin.dispose()


def recreate(name: str) -> None:
    create_empty(name)
    command.upgrade(alembic_config(name), "head")


def main() -> int:
    if len(sys.argv) != 2:
        print("Dùng: python -m app.testdb antam_test_<tên>", file=sys.stderr)
        return 2
    try:
        recreate(sys.argv[1])
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    print(f"Đã tạo lại {sys.argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
