"""로그인 유지용 user_sessions 표 (DB 6단계, AI 작성: Claude)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-21

로그인한 브라우저마다 한 줄. 토큰 원문은 저장하지 않고 SHA-256 해시만 id로 저장한다.
로그아웃하면 그 줄을 지우고, 사람 행을 지우면(탈퇴 완료) 그 사람의 줄도 함께 지워진다(CASCADE).
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_user_sessions_user_id", ondelete="CASCADE"),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])


def downgrade():
    # 색인은 표와 함께 사라진다 (0002와 같은 이유로 따로 지우지 않는다)
    op.drop_table("user_sessions")
