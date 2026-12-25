"""Thêm mã người dùng Google vào tài khoản."""

import sqlalchemy as sa

from alembic import op

revision = "0002_google_sub"
down_revision = "0001_init"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("google_sub", sa.Text(), nullable=True))
    op.create_unique_constraint(op.f("uq_accounts_google_sub"), "accounts", ["google_sub"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_accounts_google_sub"), "accounts", type_="unique")
    op.drop_column("accounts", "google_sub")
