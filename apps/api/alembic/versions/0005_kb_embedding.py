"""Vector của từng đoạn tri thức, dùng pgvector.

Revision ID: 0005_kb_embedding
Revises: 0004_care_flow
"""

from alembic import op

revision = "0005_kb_embedding"
down_revision = "0004_care_flow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    # Để trống khi máy chưa có mô hình; tìm kiếm khi đó chỉ dùng từ khóa.
    op.execute("ALTER TABLE kb_chunks ADD COLUMN embedding vector(384)")


def downgrade() -> None:
    op.execute("ALTER TABLE kb_chunks DROP COLUMN embedding")
