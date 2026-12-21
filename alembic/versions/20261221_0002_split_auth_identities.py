"""users 보강 + 로그인 방법(auth_identities) 표 분리 (DB 4단계, AI 작성: Claude)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-21

0001을 고치지 않고 0002를 새로 만든 이유:
  학원 PC의 DB에는 이미 0001이 적용돼 있다. 0001 파일을 고치면 그 DB는 바뀐 걸 모른다.
  그래서 "0001 다음에 할 일"로 0002를 추가한다 → 어느 DB든 upgrade head 한 줄로 같은 모양이 된다.

바뀌는 것:
  users: display_name, is_active, updated_at 추가 / password_hash 제거 (→ auth_identities로 이사)
  auth_identities: 새 표 (사람 한 명의 로그인 방법들)

batch_alter_table을 쓰는 이유:
  SQLite(테스트용)는 "열 지우기" 같은 표 수정을 직접 못 한다. batch는 SQLite에서는
  "새 표를 만들어 옮겨 담기"로, MySQL에서는 보통의 ALTER TABLE로 알아서 바꿔 실행한다.
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"   # 0001 다음에 실행된다
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("display_name", sa.String(50), nullable=True))
        # 이미 있는 행에도 값이 들어가야 해서 server_default를 준다 (NOT NULL 칸을 빈 채로 추가할 수 없다)
        batch.add_column(sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))

    # 기존 행의 updated_at은 created_at으로 채운 뒤 NOT NULL로 바꾼다 (지금은 개발용이라 행이 없겠지만, 있어도 안전하게)
    op.execute("UPDATE users SET updated_at = created_at")
    with op.batch_alter_table("users") as batch:
        batch.alter_column("updated_at", existing_type=sa.DateTime(timezone=True), nullable=False)
        # 비밀번호는 auth_identities로 이사. 개발 DB에는 진짜 회원이 없으므로 옮기지 않고 지운다
        batch.drop_column("password_hash")

    op.create_table(
        "auth_identities",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("provider_uid", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_auth_identities_user_id", ondelete="CASCADE"),
        sa.UniqueConstraint("provider", "provider_uid", name="uq_auth_identities_provider_uid"),
    )
    op.create_index("ix_auth_identities_user_id", "auth_identities", ["user_id"])


def downgrade():
    # upgrade의 반대 순서로 되돌린다
    # 색인(ix_auth_identities_user_id)은 따로 지우지 않는다: MySQL은 외래 키가 쓰는 색인을 먼저 지우면 거부하고,
    # 표를 지우면 그 표의 색인도 함께 사라진다
    op.drop_table("auth_identities")
    with op.batch_alter_table("users") as batch:
        # 0001 모양으로 되돌리기. password_hash는 NOT NULL이었으므로 기존 행용 빈 기본값을 잠시 준다
        batch.add_column(sa.Column("password_hash", sa.String(255), nullable=False, server_default=""))
        batch.drop_column("updated_at")
        batch.drop_column("is_active")
        batch.drop_column("display_name")
    with op.batch_alter_table("users") as batch:
        batch.alter_column("password_hash", existing_type=sa.String(255), server_default=None)
