"""계정별 학습 기록과 단원 시도 (0024, AI 작성: Claude)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-23

빈 표 두 개만 만든다. 기존 표와 JSON 기록 파일은 건드리지 않는다.
"""
from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "learning_records",
        sa.Column("seq", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("record_id", sa.String(36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("body", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_learning_records_user", ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "record_id", name="uq_learning_records_user_record"),
    )
    op.create_table(
        "lesson_attempts",
        sa.Column("seq", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("attempt_id", sa.String(36), nullable=False),
        sa.Column("body", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_lesson_attempts_user", ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "attempt_id", name="uq_lesson_attempts_user_attempt"),
    )


def downgrade():
    # 주의: 표와 함께 그 안의 학습 기록이 모두 지워진다. 기록이 들어간 뒤에는 내리지 않는다 (0024)
    op.drop_table("lesson_attempts")
    op.drop_table("learning_records")
