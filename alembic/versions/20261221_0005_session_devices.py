"""로그인한 기기 목록용 칸 (DB 8단계, AI 작성: Claude)

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-21

user_sessions에 public_id(화면용 번호), user_agent(브라우저 이름표), last_seen_at(마지막 사용 시각) 추가.

이미 있는 로그인 줄은 지운다 → 로그인해 있던 기기는 한 번 다시 로그인하면 된다.
지우는 이유: public_id는 줄마다 다른 값이어야 해서 SQL 한 줄로 채우기 어렵다.
세션은 "지금 로그인해 있다"는 상태일 뿐이라, 지워도 계정·비밀번호·기록은 그대로다.
(이렇게 하면 alembic upgrade --sql로 미리 보기도 그대로 된다)
"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("DELETE FROM user_sessions")  # 모든 기기 로그아웃 (위 설명 참고)
    with op.batch_alter_table("user_sessions") as batch:
        batch.add_column(sa.Column("public_id", sa.String(36), nullable=False))
        batch.add_column(sa.Column("user_agent", sa.String(255), nullable=True))
        batch.add_column(sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_unique_constraint("uq_user_sessions_public_id", ["public_id"])


def downgrade():
    with op.batch_alter_table("user_sessions") as batch:
        batch.drop_constraint("uq_user_sessions_public_id", type_="unique")
        batch.drop_column("last_seen_at")
        batch.drop_column("user_agent")
        batch.drop_column("public_id")
