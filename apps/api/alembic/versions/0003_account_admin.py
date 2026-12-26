"""Quản lý tài khoản: mật khẩu tạm, lần đăng nhập gần nhất, mỗi bác sĩ một tài khoản."""

import sqlalchemy as sa

from alembic import op

revision = "0003_account_admin"
down_revision = "0002_google_sub"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "accounts",
        sa.Column(
            "must_change_password", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
    )
    op.add_column("accounts", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint(op.f("uq_accounts_doctor_id"), "accounts", ["doctor_id"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_accounts_doctor_id"), "accounts", type_="unique")
    op.drop_column("accounts", "last_login_at")
    op.drop_column("accounts", "must_change_password")
