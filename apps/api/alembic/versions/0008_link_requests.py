"""Yêu cầu nối hồ sơ chờ duyệt và gỡ lần vắng mặt đánh nhầm.

Revision ID: 0008_link_requests
Revises: 0007_visits
"""

import sqlalchemy as sa

from alembic import op

revision = "0008_link_requests"
down_revision = "0007_visits"
branch_labels = None
depends_on = None


def _account(name: str) -> sa.Column:
    return sa.Column(name, sa.Text(), sa.ForeignKey("accounts.id", ondelete="SET NULL"))


def upgrade() -> None:
    op.create_table(
        "link_requests",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Text(),
            sa.ForeignKey("patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "account_id",
            sa.Text(),
            sa.ForeignKey("accounts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "approved",
                "rejected",
                name="linkrequeststatus",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        _account("requested_by"),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        _account("decided_by"),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("reject_reason", sa.Text()),
    )
    op.create_index(
        "ix_link_requests_status_requested_at", "link_requests", ["status", "requested_at"]
    )
    op.create_index(
        "uq_link_requests_one_pending",
        "link_requests",
        ["patient_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.add_column("appointments", sa.Column("no_show_excused_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("appointments", "no_show_excused_at")
    op.drop_table("link_requests")
