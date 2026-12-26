"""Lịch cần xử lý, lịch sử đồng ý, hạn mật khẩu tạm, chi tiết nhật ký, nhịp của tiến trình nền."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0004_care_flow"
down_revision = "0003_account_admin"
branch_labels = None
depends_on = None

MAIL_KINDS = (
    "otp",
    "account_exists",
    "booking_confirmed",
    "booking_rescheduled",
    "booking_cancelled",
    "remind_24h",
    "remind_2h",
)
REASONS = ("doctor_leave", "holiday", "shift_removed", "doctor_inactive")
PURPOSES = ("terms", "health_data", "ai_claude")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


def _set_mail_kinds(values: tuple[str, ...]) -> None:
    op.drop_constraint(op.f("ck_outbox_mailkind"), "outbox", type_="check")
    op.create_check_constraint(op.f("ck_outbox_mailkind"), "outbox", _one_of("kind", values))


def upgrade() -> None:
    op.add_column(
        "appointments", sa.Column("needs_action_reason", sa.String(length=32), nullable=True)
    )
    op.create_check_constraint(
        op.f("ck_appointments_actionreason"),
        "appointments",
        _one_of("needs_action_reason", REASONS),
    )
    op.add_column(
        "appointments", sa.Column("needs_action_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index(
        "ix_appointments_needs_action",
        "appointments",
        ["starts_at"],
        postgresql_where=sa.text("needs_action_reason IS NOT NULL"),
    )
    op.create_index(
        op.f("ix_appointments_patient_id_starts_at"), "appointments", ["patient_id", "starts_at"]
    )
    op.add_column(
        "accounts",
        sa.Column("temporary_password_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "app_clock", sa.Column("worker_seen_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "audit_logs",
        sa.Column("detail", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.create_table(
        "consents",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("account_id", sa.Text(), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(_one_of("purpose", PURPOSES), name=op.f("ck_consents_consentpurpose")),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_consents_account_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_consents")),
    )
    op.create_index(
        op.f("ix_consents_account_id_purpose_created_at"),
        "consents",
        ["account_id", "purpose", "created_at"],
    )
    _set_mail_kinds((*MAIL_KINDS, "booking_affected"))


def downgrade() -> None:
    op.execute("DELETE FROM outbox WHERE kind = 'booking_affected'")
    _set_mail_kinds(MAIL_KINDS)
    op.drop_table("consents")
    op.drop_column("audit_logs", "detail")
    op.drop_column("app_clock", "worker_seen_at")
    op.drop_column("accounts", "temporary_password_expires_at")
    op.drop_index(op.f("ix_appointments_patient_id_starts_at"), table_name="appointments")
    op.drop_index("ix_appointments_needs_action", table_name="appointments")
    op.drop_column("appointments", "needs_action_at")
    op.drop_constraint(op.f("ck_appointments_actionreason"), "appointments", type_="check")
    op.drop_column("appointments", "needs_action_reason")
