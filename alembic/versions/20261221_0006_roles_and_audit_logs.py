"""관리자 역할과 감사 로그 (DB 8단계, AI 작성: Claude)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-21

users.role  : "user" | "admin". 기존 사람은 모두 "user"로 채워진다 (server_default)
audit_logs  : 관리자·서버 명령이 한 일의 기록 (추가만 한다)
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("role", sa.String(20), nullable=False, server_default="user"))
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        # MySQL에서는 마이크로초까지 저장 (같은 초에 생긴 기록의 순서를 지키려고, tables.py 참고)
        sa.Column("created_at", sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql"), nullable=False),
        sa.Column("actor_user_id", sa.String(36), nullable=True),
        sa.Column("actor_kind", sa.String(20), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("target_user_id", sa.String(36), nullable=True),
        sa.Column("reason", sa.String(500), nullable=False),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade():
    op.drop_table("audit_logs")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("role")
