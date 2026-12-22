"""이메일 인증번호, 단계별 임시 권한, 누적 실패 및 발송 기록 (0021)."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

# 이후 모델이 바뀌어도 0007은 같은 구조를 만들도록 이 파일 안에서 정의한다.
AUTH_TIME = sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql")


def upgrade():
    # 기존 회원은 NULL(미인증)로 시작한다.
    op.add_column("users", sa.Column("email_verified_at", AUTH_TIME, nullable=True))
    op.create_table(
        "auth_challenges",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("user_id", sa.String(36), nullable=True),
        sa.Column("email", sa.String(254), nullable=True),
        sa.Column("purpose", sa.String(30), nullable=False),
        sa.Column("step", sa.String(30), nullable=False),
        sa.Column("created_at", AUTH_TIME, nullable=False),
        sa.Column("expires_at", AUTH_TIME, nullable=False),
        sa.Column("consumed_at", AUTH_TIME, nullable=True),
        sa.Column("revoked_at", AUTH_TIME, nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_auth_challenges_user", ondelete="CASCADE"),
        sa.UniqueConstraint("token_hash", name="uq_auth_challenges_token_hash"),
        sa.CheckConstraint("user_id IS NOT NULL OR email IS NOT NULL", name="ck_auth_challenges_target"),
    )
    op.create_index("ix_auth_challenges_user_id", "auth_challenges", ["user_id"])
    op.create_index("ix_auth_challenges_expires_at", "auth_challenges", ["expires_at"])

    op.create_table(
        "email_verification_codes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("challenge_id", sa.String(36), nullable=False),
        sa.Column("user_id", sa.String(36), nullable=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("purpose", sa.String(30), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", AUTH_TIME, nullable=False),
        sa.Column("expires_at", AUTH_TIME, nullable=False),
        sa.Column("used_at", AUTH_TIME, nullable=True),
        sa.Column("revoked_at", AUTH_TIME, nullable=True),
        sa.ForeignKeyConstraint(
            ["challenge_id"], ["auth_challenges.id"], name="fk_email_codes_challenge", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_email_codes_user", ondelete="CASCADE"),
    )
    op.create_index("ix_email_verification_codes_challenge_id", "email_verification_codes", ["challenge_id"])
    op.create_index("ix_email_verification_codes_user_id", "email_verification_codes", ["user_id"])
    op.create_index("ix_email_verification_codes_expires_at", "email_verification_codes", ["expires_at"])
    op.create_index("ix_email_codes_email_purpose_created", "email_verification_codes", ["email", "purpose", "created_at"])

    op.create_table(
        "email_verification_failures",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("purpose", sa.String(30), nullable=False),
        sa.Column("failed_attempts", sa.Integer(), nullable=False),
        sa.Column("first_failed_at", AUTH_TIME, nullable=False),
        sa.Column("last_failed_at", AUTH_TIME, nullable=False),
        sa.Column("locked_until", AUTH_TIME, nullable=True),
        sa.UniqueConstraint("email", "purpose", name="uq_email_failures_email_purpose"),
    )
    op.create_index("ix_email_verification_failures_first_failed_at", "email_verification_failures", ["first_failed_at"])

    op.create_table(
        "email_send_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("purpose", sa.String(30), nullable=False),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("delivery_method", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", AUTH_TIME, nullable=False),
        sa.Column("sent_at", AUTH_TIME, nullable=True),
        sa.Column("error_code", sa.String(50), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'sent', 'failed', 'suppressed')", name="ck_email_send_logs_status"),
    )
    op.create_index("ix_email_send_logs_email_created", "email_send_logs", ["email", "created_at"])
    op.create_index("ix_email_send_logs_ip_created", "email_send_logs", ["ip_address", "created_at"])
    op.create_index("ix_email_send_logs_created_at", "email_send_logs", ["created_at"])


def downgrade():
    # 되돌리면 인증 이력은 사라진다. 참조하는 번호를 먼저 지우고 임시 권한을 지운다.
    op.drop_table("email_send_logs")
    op.drop_table("email_verification_failures")
    op.drop_table("email_verification_codes")
    op.drop_table("auth_challenges")
    op.drop_column("users", "email_verified_at")
