"""Kết quả khám, đơn thuốc và nhắc khi có giờ sớm hơn.

Revision ID: 0007_visits
Revises: 0006_payments
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0007_visits"
down_revision = "0006_payments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "visit_results",
        sa.Column(
            "appointment_id",
            sa.Text(),
            sa.ForeignKey("appointments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("diagnosis", sa.Text(), nullable=False),
        sa.Column("advice", sa.Text(), nullable=False),
        sa.Column("prescription", postgresql.JSONB(), nullable=False),
        sa.Column("updated_by", sa.Text(), sa.ForeignKey("accounts.id", ondelete="SET NULL")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("appointment_id", name="pk_visit_results"),
    )
    op.add_column(
        "appointments",
        sa.Column("notify_earlier", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    op.drop_column("appointments", "notify_earlier")
    op.drop_table("visit_results")
