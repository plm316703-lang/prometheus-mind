"""기기별 비밀번호 재확인 실패 횟수 (0021 4항, AI 작성: Claude)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-22

user_sessions에 password_failures 추가. 이미 로그인한 기기는 0부터 세고 로그인을 유지한다.
"""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("user_sessions") as batch:
        batch.add_column(sa.Column("password_failures", sa.Integer(), nullable=False, server_default="0"))


def downgrade():
    with op.batch_alter_table("user_sessions") as batch:
        batch.drop_column("password_failures")
