"""탈퇴 유예 칸과 로그인 시도 제한 표 (DB 7단계, AI 작성: Claude)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-21

users.deletion_requested_at : 탈퇴 요청 시각 (7일 유예, 0019 3항)
login_failures              : 이메일별 로그인 실패 횟수와 잠금 시각
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("deletion_requested_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "login_failures",
        sa.Column("email", sa.String(254), primary_key=True),
        sa.Column("fail_count", sa.Integer(), nullable=False),
        sa.Column("first_failed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade():
    op.drop_table("login_failures")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("deletion_requested_at")
