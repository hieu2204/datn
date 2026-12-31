"""Dịch vụ đã làm và phiếu thu.

Revision ID: 0006_payments
Revises: 0005_kb_embedding
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0006_payments"
down_revision = "0005_kb_embedding"
branch_labels = None
depends_on = None


def _enum(name: str, *values: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


def _time(name: str, nullable: bool = True) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def upgrade() -> None:
    op.create_table(
        "appointment_services",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "appointment_id",
            sa.Text(),
            sa.ForeignKey("appointments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("service_code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Text(), sa.ForeignKey("accounts.id", ondelete="SET NULL")),
        _time("created_at", False),
        sa.UniqueConstraint("appointment_id", "service_code"),
        sa.CheckConstraint("price >= 0", name="price_not_negative"),
        sa.CheckConstraint("quantity > 0", name="quantity_positive"),
    )
    op.create_index(
        "ix_appointment_services_appointment_id", "appointment_services", ["appointment_id"]
    )
    op.create_table(
        "payments",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "appointment_id",
            sa.Text(),
            sa.ForeignKey("appointments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("items", postgresql.JSONB(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("charge_amount", sa.Integer(), nullable=False),
        sa.Column("method", _enum("paymentmethod", "cash", "qr"), nullable=False),
        sa.Column(
            "status",
            _enum("paymentstatus", "pending", "paid", "cancelled", "expired"),
            nullable=False,
        ),
        sa.Column("note", sa.Text()),
        sa.Column("order_code", sa.BigInteger(), unique=True),
        sa.Column("payment_link_id", sa.Text()),
        sa.Column("qr_code", sa.Text()),
        sa.Column("bin", sa.Text()),
        sa.Column("account_number", sa.Text()),
        sa.Column("account_name", sa.Text()),
        sa.Column("description", sa.Text()),
        _time("expires_at"),
        _time("checked_at"),
        _time("paid_at"),
        sa.Column("created_by", sa.Text(), sa.ForeignKey("accounts.id", ondelete="SET NULL")),
        _time("created_at", False),
        sa.CheckConstraint("amount >= 0", name="amount_not_negative"),
    )
    op.create_index("ix_payments_appointment_id", "payments", ["appointment_id"])
    op.create_index(
        "uq_payments_one_active",
        "payments",
        ["appointment_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'paid')"),
    )


def downgrade() -> None:
    op.drop_table("payments")
    op.drop_table("appointment_services")
