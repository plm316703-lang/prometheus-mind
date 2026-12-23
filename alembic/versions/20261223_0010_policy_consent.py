"""개인정보처리방침에 동의한 시각과 판 (0026, AI 작성: Claude)

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-23

기존 회원은 동의한 적이 없으므로 비워 둔다.
"""
from alembic import op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("policy_agreed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("policy_version", sa.String(20), nullable=True))


def downgrade():
    with op.batch_alter_table("users") as table:
        table.drop_column("policy_version")
        table.drop_column("policy_agreed_at")
