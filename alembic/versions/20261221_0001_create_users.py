"""users 표 만들기 (DB 3단계, AI 작성: Claude)

Revision ID: 0001
Revises: (없음, 첫 마이그레이션)
Create Date: 2026-12-21

마이그레이션 파일 하나 = 표 구조를 "한 걸음" 바꾸는 기록.
  upgrade()   : 앞으로 한 걸음 (표 만들기)
  downgrade() : 뒤로 한 걸음 (upgrade를 정확히 되돌리기)
이 파일은 한 번 main에 들어간 뒤에는 고치지 않는다. 바꿀 게 생기면 0002 파일을 새로 만든다.
(이미 0001을 적용한 다른 컴퓨터의 DB는 이 파일이 바뀐 것을 모르기 때문)
"""
from alembic import op  # op: 표 만들기·지우기 같은 "DB 작업" 명령 모음
import sqlalchemy as sa

revision = "0001"        # 이 파일의 번호
down_revision = None     # 바로 앞 번호. 첫 파일이라 없음
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        # 같은 이메일 두 번 가입 막기. 이름을 직접 붙여 두면 오류 메시지에서 어떤 규칙에 걸렸는지 바로 보인다
        sa.UniqueConstraint("email", name="uq_users_email"),
    )


def downgrade():
    op.drop_table("users")  # upgrade에서 만든 것을 그대로 지운다
