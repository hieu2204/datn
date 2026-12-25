"""Migration chạy được từ CSDL trống, theo cả hai chiều, và khớp models.py."""

import pytest
from sqlalchemy import create_engine, inspect

from alembic import command
from app import testdb
from app.models import Base

NAME = "antam_test_migration"


def table_names(engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def test_up_down_up_and_no_drift():
    testdb.create_empty(NAME)
    config = testdb.alembic_config(NAME)
    engine = create_engine(testdb.url_for(NAME))
    expected = set(Base.metadata.tables) | {"alembic_version"}
    try:
        assert table_names(engine) == set()
        command.upgrade(config, "head")
        assert table_names(engine) == expected
        command.downgrade(config, "base")
        assert table_names(engine) == {"alembic_version"}
        command.upgrade(config, "head")
        assert table_names(engine) == expected
        # Ném lỗi nếu models.py và migration lệch nhau.
        command.check(config)
    finally:
        engine.dispose()


@pytest.mark.parametrize("name", ["antam", "postgres", "antam_test_", 'antam_test_a"; DROP', "x"])
def test_refuses_non_test_database(name):
    with pytest.raises(ValueError, match="antam_test_"):
        testdb.create_empty(name)
