"""C2: 30 kết nối ghi thẳng cùng một giờ, không qua code ứng dụng."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import NullPool

from app.core.db import engine

# Bể kết nối của ứng dụng nhỏ hơn 30, nên mỗi luồng tự mở kết nối riêng.
direct = create_engine(engine.url, poolclass=NullPool)
ROUNDS, WRITERS = 20, 30


def _write_together(table: str, doctor_id: str, minutes: int) -> int:
    """Số kết nối ghi thành công."""
    barrier = Barrier(WRITERS)
    insert = text(
        f"INSERT INTO {table} (doctor_id, starts_at, hold_id, created_at) VALUES "
        "(:doctor, timestamptz '2027-03-01 00:00Z' + make_interval(mins => :minutes), :hold, now())"
    )

    def write(number: int) -> bool:
        with direct.connect() as connection:
            barrier.wait(30)
            try:
                connection.execute(
                    insert,
                    {
                        "doctor": doctor_id,
                        "minutes": minutes,
                        "hold": f"{table}-{minutes}-{number}",
                    },
                )
                connection.commit()
                return True
            except IntegrityError:
                return False

    with ThreadPoolExecutor(WRITERS) as pool:
        return sum(pool.map(write, range(WRITERS)))


@pytest.fixture
def unguarded(db):
    """Bản sao của slot_claims nhưng không có khóa hay ràng buộc trùng."""
    db.execute(text("CREATE TABLE claims_unguarded (LIKE slot_claims)"))
    db.commit()
    yield "claims_unguarded"
    db.rollback()
    db.execute(text("DROP TABLE claims_unguarded"))
    db.commit()


def test_c2_database_alone_rejects_double_booking(db, make_doctor):
    doctor = make_doctor()
    wins = [_write_together("slot_claims", doctor.id, 15 * index) for index in range(ROUNDS)]
    assert wins == [1] * ROUNDS


def test_c2_without_the_constraint_everyone_wins(unguarded, make_doctor):
    """Chứng minh phép thử trên bắt được lỗi: gỡ ràng buộc thì trùng ngay."""
    assert _write_together(unguarded, make_doctor().id, 0) == WRITERS
