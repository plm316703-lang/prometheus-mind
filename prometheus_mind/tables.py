# ============================================================
# DB 표 설계도 (DB 3·4단계, AI 작성: Claude)
#
# 이 파일은 "표가 어떻게 생겼는지"를 파이썬 클래스로 적어 둔 설계도다.
#   클래스 하나 = 표 하나, 클래스 안의 칸(mapped_column) 하나 = 표의 열 하나
#
# 주의: 이 파일을 고친다고 DB의 표가 바로 바뀌지 않는다.
#   실제 표를 만들고 바꾸는 일은 alembic/versions/의 마이그레이션 파일이 한다.
#   설계도(이 파일)와 마이그레이션이 같은 모양인지는 tests/test_migrations.py가 확인한다.
#
# 구조 (4단계, 마이그레이션 0002):
#   users            = 사람 한 명
#   auth_identities  = 그 사람의 "열쇠"(로그인 방법). 비밀번호 열쇠, 구글 열쇠(7단계)...
#   한 사람이 열쇠를 여러 개 가질 수 있어서 표를 나눈다.
#
# 이름이 models.py가 아닌 이유: models.py는 이미 API 요청·응답 모양(Pydantic)에 쓰고 있다.
# ============================================================

import uuid  # 겹치지 않는 ID를 만드는 도구 (0001: 기록 ID는 UUID)
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import JSON, String, DateTime, Boolean, Integer, ForeignKey, UniqueConstraint, CheckConstraint, Index, true
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


# 모든 표 클래스의 부모. SQLAlchemy가 이 부모를 보고 "이 프로젝트의 표 목록"을 모은다 (Base.metadata)
class Base(DeclarativeBase):
    pass


# 새 ID를 만든다. 문자열로 저장하는 이유: MySQL·SQLite 어디서나 같은 모양(36글자)으로 보이게
def _new_id():
    return str(uuid.uuid4())


# 지금 시각(UTC 기준). 서버가 어느 나라에 있든 같은 기준으로 저장하고, 보여 줄 때 한국 시간으로 바꾼다
# (주의: MySQL의 DATETIME은 시간대를 함께 저장하지 않는다. 그래서 읽어 오면 시간대 없는 시각이 되고, 그 값은 UTC로 해석한다)
def _utc_now():
    return datetime.now(timezone.utc)


# 인증 단계의 만료와 사용 시각은 UTC로 기록하고 MySQL에서도 마이크로초를 보존한다.
_AUTH_TIME = DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql")


# ------------------------------------------------------------
# users: 사람 한 명. 로그인 방법(비밀번호·구글)은 여기 두지 않는다 → auth_identities
# ------------------------------------------------------------
class User(Base):
    __tablename__ = "users"  # DB에 생기는 실제 표 이름
    # 같은 이메일로 두 번 가입할 수 없다 (DB가 직접 막아 준다). 마이그레이션 0001과 같은 이름을 붙인다
    __table_args__ = (UniqueConstraint("email", name="uq_users_email"),)

    # Mapped[str]: 파이썬에서는 str로 다룬다 / String(36): DB에서는 최대 36글자 문자열 칸
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)  # primary_key: 행마다 다른 값, 이 값으로 행을 찾는다

    # 254: 이메일 주소의 표준 최대 길이 / nullable=False: 빈칸(NULL) 금지
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    # 기존 회원은 인증 이력이 없으므로 가입 시각으로 채우지 않는다.
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(_AUTH_TIME)

    # 화면에 보일 이름. 처음엔 비어 있어도 된다 (Optional = 없을 수도 있음 = NULL 허용)
    display_name: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # 정지·탈퇴한 사람은 False. 행을 지우지 않고 표시만 바꿔서, 그 사람의 기록과 연결이 끊기지 않게 한다
    # server_default=true(): 기존 행이나 DB에 직접 넣은 행도 기본값 True (마이그레이션 0002에서 기존 행을 채울 때 필요)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    # 마지막으로 바뀐 시각. onupdate: 이 행을 고쳐 저장할 때마다 자동으로 지금 시각으로 바뀐다
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now)

    # 역할 (8단계, 0019 4항): "user"(일반) 또는 "admin"(좁은 관리자). API로는 바꿀 수 없고 서버 명령으로만 바꾼다
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="user", server_default="user")

    # 탈퇴를 요청한 시각 (7단계, 0019 3항). 비어 있으면 탈퇴 요청 없음
    # 이 시각부터 7일 안에 다시 로그인하면 복구, 7일이 지나면 purge_deleted_users()가 완전히 지운다
    # is_active와 따로 두는 이유: is_active=False는 "관리자 정지", 이 칸은 "본인이 떠나는 중"이라 뜻과 처리가 다르다
    deletion_requested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # 개인정보처리방침에 동의한 시각과 그때의 판 (0026). 이 기능 전에 가입한 회원은 비어 있다
    policy_agreed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    policy_version: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    # print(user) 했을 때 보이는 모양
    def __repr__(self):
        return f"User(id={self.id!r}, email={self.email!r})"


# ------------------------------------------------------------
# auth_identities: 사람의 열쇠 하나 = 로그인 방법 하나
#   비밀번호 열쇠: provider="password", provider_uid=그 사람의 users.id, password_hash=Argon2 해시
#   구글 열쇠(7단계): provider="google", provider_uid=구글이 주는 고유번호(sub), password_hash=비움
# ------------------------------------------------------------
class AuthIdentity(Base):
    __tablename__ = "auth_identities"
    __table_args__ = (
        # 같은 회사(provider)의 같은 고유번호는 한 번만: 구글 계정 하나가 두 사람에게 연결되는 사고를 막는다
        UniqueConstraint("provider", "provider_uid", name="uq_auth_identities_provider_uid"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)

    # ForeignKey: "이 값은 반드시 users 표에 있는 id여야 한다"는 연결 규칙 (없는 사람의 열쇠를 막는다)
    # ondelete="CASCADE": 사람 행을 지우면 그 사람의 열쇠도 같이 지운다
    # index=True: user_id로 찾는 일이 많아서 찾기 빠르게 색인을 만든다
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", name="fk_auth_identities_user_id", ondelete="CASCADE"), nullable=False, index=True
    )

    provider: Mapped[str] = mapped_column(String(20), nullable=False)       # "password" 또는 "google"
    provider_uid: Mapped[str] = mapped_column(String(255), nullable=False)  # 그 회사 안에서 이 사람을 가리키는 번호

    # 비밀번호 열쇠일 때만 채운다. 원문이 아니라 해시 (prometheus_mind/passwords.py)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    # 해시는 일부러 빼 둔다 (print나 로그에 남지 않게)
    def __repr__(self):
        return f"AuthIdentity(provider={self.provider!r}, user_id={self.user_id!r})"


# ------------------------------------------------------------
# user_sessions: 로그인 유지 (6단계, 마이그레이션 0003)
#   로그인에 성공하면 긴 무작위 "출입증 번호"(토큰)를 만들어 브라우저 쿠키에 준다.
#   DB에는 토큰 원문이 아니라 해시(SHA-256)만 저장한다 → DB가 유출돼도 그 값으로 로그인할 수 없다.
#   요청이 오면 쿠키의 토큰을 같은 방식으로 해시해서 이 표에서 찾는다.
#   이름이 sessions가 아닌 이유: SQLAlchemy의 Session(DB 대화 창구)과 헷갈리지 않게
# ------------------------------------------------------------
class UserSession(Base):
    __tablename__ = "user_sessions"
    __table_args__ = (UniqueConstraint("public_id", name="uq_user_sessions_public_id"),)

    # 토큰의 SHA-256 해시(16진수 64글자). 이 값 자체가 행을 찾는 열쇠라서 primary_key
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", name="fk_user_sessions_user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)  # 이 시각이 지나면 출입증 무효

    # ---- 로그인한 기기 목록용 (8단계, 마이그레이션 0005) ----
    # 화면에 보여 줄 번호. id(토큰 해시)를 밖에 보이지 않으려고 따로 둔다 ("이 기기 로그아웃" 버튼이 이 번호를 쓴다)
    public_id: Mapped[str] = mapped_column(String(36), nullable=False, default=_new_id)
    # 브라우저가 스스로 밝히는 이름표 (예: "Mozilla/5.0 (Windows NT 10.0...) Chrome/...") → "Windows의 Chrome"처럼 알아보는 데 쓴다
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # 마지막으로 이 밴드로 요청한 시각 (요청마다 쓰면 DB가 바빠서 5분에 한 번만 고친다)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    # 이 기기에서 현재 비밀번호 재확인을 틀린 횟수 (0021 4항, 마이그레이션 0008). 새로 로그인하면 새 줄이라 0부터 센다
    password_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")

    def __repr__(self):  # 토큰 해시도 로그에 남기지 않는다
        return f"UserSession(user_id={self.user_id!r}, expires_at={self.expires_at!r})"


# ------------------------------------------------------------
# login_failures: 로그인 시도 제한 (7단계, 마이그레이션 0004)
#   이메일마다 "최근에 몇 번 틀렸는지"를 센다. 15분 안에 5번 틀리면 15분 동안 그 이메일 로그인을 막는다.
#   가입하지 않은 이메일도 똑같이 센다 → 잠금 여부로 "가입된 이메일인지" 알아낼 수 없다.
#   로그인에 성공하면 그 이메일 줄을 지운다.
# ------------------------------------------------------------
class LoginFailure(Base):
    __tablename__ = "login_failures"

    email: Mapped[str] = mapped_column(String(254), primary_key=True)        # 정리된(소문자) 이메일
    fail_count: Mapped[int] = mapped_column(Integer, nullable=False)          # 이번 15분 창 안에서 틀린 횟수
    first_failed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)  # 15분 창이 시작된 시각
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)  # 이 시각까지 잠금


# ------------------------------------------------------------
# audit_logs: 관리자(와 서버 명령)가 한 일의 기록 (8단계, 0019 4항)
#   누가(actor), 언제(created_at), 누구에게(target), 무엇을(action), 왜(reason)
#   이 표에는 "추가"만 한다. 고치거나 지우는 코드를 만들지 않는다 (관리자도 자기 기록을 지울 수 없게)
#   외래 키를 걸지 않는 이유: 탈퇴한 사람의 행이 지워져도 "그때 그 일이 있었다"는 기록은 남아야 해서
#   대신 이메일은 남기지 않는다 (탈퇴 뒤 개인정보가 기록에 남지 않게, id만 남김)
# ------------------------------------------------------------
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    # 감사 로그는 "순서"가 중요하다. MySQL의 기본 DATETIME은 초 단위까지만 저장해서 같은 초에 생긴 기록의 순서가 섞일 수 있다
    # → MySQL에서는 마이크로초(fsp=6)까지 저장한다. with_variant: "MySQL일 때만 이 모양으로"
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql"), nullable=False, default=_utc_now, index=True
    )
    actor_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)   # 한 사람 (서버 명령이면 비움)
    actor_kind: Mapped[str] = mapped_column(String(20), nullable=False)                 # "admin" 또는 "cli"(서버 명령)
    action: Mapped[str] = mapped_column(String(50), nullable=False)                     # 예: "user.suspend"
    target_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)  # 대상 사람 (없으면 비움)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)                    # 왜 했는지 (빈칸 금지)


# 0021: 정식 로그인 세션과 분리한 단계별 임시 권한. 가입 전에는 회원 ID가 없다.
class AuthChallenge(Base):
    __tablename__ = "auth_challenges"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_auth_challenges_token_hash"),
        CheckConstraint("user_id IS NOT NULL OR email IS NOT NULL", name="ck_auth_challenges_target"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    token_hash: Mapped[str] = mapped_column(String(64))
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", name="fk_auth_challenges_user", ondelete="CASCADE"), index=True
    )
    email: Mapped[Optional[str]] = mapped_column(String(254))
    purpose: Mapped[str] = mapped_column(String(30))
    step: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(_AUTH_TIME, default=_utc_now)
    expires_at: Mapped[datetime] = mapped_column(_AUTH_TIME, index=True)
    consumed_at: Mapped[Optional[datetime]] = mapped_column(_AUTH_TIME)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(_AUTH_TIME)


# 재발송마다 새 행을 만든다. 같은 임시 권한에 속한 번호도 사용·무효화 시각을 따로 둔다.
class EmailVerificationCode(Base):
    __tablename__ = "email_verification_codes"
    __table_args__ = (
        Index("ix_email_codes_email_purpose_created", "email", "purpose", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    challenge_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("auth_challenges.id", name="fk_email_codes_challenge", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", name="fk_email_codes_user", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(254))
    purpose: Mapped[str] = mapped_column(String(30))
    code_hash: Mapped[str] = mapped_column(String(64))  # 인증번호 원문 대신 HMAC 결과만 저장
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(_AUTH_TIME, default=_utc_now)
    expires_at: Mapped[datetime] = mapped_column(_AUTH_TIME, index=True)
    used_at: Mapped[Optional[datetime]] = mapped_column(_AUTH_TIME)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(_AUTH_TIME)


# 번호를 다시 받거나 임시 권한이 바뀌어도 이메일·용도별 집계는 이어진다.
class EmailVerificationFailure(Base):
    __tablename__ = "email_verification_failures"
    __table_args__ = (
        UniqueConstraint("email", "purpose", name="uq_email_failures_email_purpose"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    email: Mapped[str] = mapped_column(String(254))
    purpose: Mapped[str] = mapped_column(String(30))
    failed_attempts: Mapped[int] = mapped_column(Integer)
    first_failed_at: Mapped[datetime] = mapped_column(_AUTH_TIME, index=True)
    last_failed_at: Mapped[datetime] = mapped_column(_AUTH_TIME)
    locked_until: Mapped[Optional[datetime]] = mapped_column(_AUTH_TIME)


# 발송을 생략한 요청도 제한 계산에 필요하다. 본문과 SMTP 오류 원문은 저장하지 않는다.
class EmailSendLog(Base):
    __tablename__ = "email_send_logs"
    __table_args__ = (
        Index("ix_email_send_logs_email_created", "email", "created_at"),
        Index("ix_email_send_logs_ip_created", "ip_address", "created_at"),
        CheckConstraint("status IN ('pending', 'sent', 'failed', 'suppressed')", name="ck_email_send_logs_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    email: Mapped[str] = mapped_column(String(254))
    purpose: Mapped[str] = mapped_column(String(30))
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    delivery_method: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(_AUTH_TIME, default=_utc_now, index=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(_AUTH_TIME)
    error_code: Mapped[Optional[str]] = mapped_column(String(50))


# ------------------------------------------------------------
# learning_records: 사례로 공부한 기록 한 건 (0024, AI 작성: Claude)
#   내용은 원래 모양 그대로 body에 넣는다. 옛 형식(schema_version 1~3)도 바꾸지 않고 담기 위해서다
#   id만이 아니라 "주인 + id"로 중복을 막는다. 남의 id를 넣어도 그 기록이 있는지 알 수 없게 한다
# ------------------------------------------------------------
class LearningRecord(Base):
    __tablename__ = "learning_records"
    __table_args__ = (UniqueConstraint("user_id", "record_id", name="uq_learning_records_user_record"),)

    seq: Mapped[int] = mapped_column(Integer, primary_key=True)  # 저장한 순서. DB가 자동으로 1씩 늘린다
    user_id: Mapped[str] = mapped_column(  # 주인. 계정 행을 지우면 이 줄도 지워진다
        String(36), ForeignKey("users.id", name="fk_learning_records_user", ondelete="CASCADE")
    )
    record_id: Mapped[str] = mapped_column(String(36))  # 기록의 UUID (body의 id와 같은 값)
    revision: Mapped[int] = mapped_column(Integer)      # 수정 번호의 유일한 기준 (0011). body에는 넣지 않는다
    body: Mapped[dict] = mapped_column(JSON)            # 기록 내용. created_at도 시간대가 붙은 글자 그대로 둔다


# lesson_attempts: 단원 학습 시도 한 건 (0024). 저장한 뒤 고치지 않으므로 수정 번호가 없다
class LessonAttempt(Base):
    __tablename__ = "lesson_attempts"
    __table_args__ = (UniqueConstraint("user_id", "attempt_id", name="uq_lesson_attempts_user_attempt"),)

    seq: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", name="fk_lesson_attempts_user", ondelete="CASCADE")
    )
    attempt_id: Mapped[str] = mapped_column(String(36))  # 브라우저가 만든 UUID (body의 id와 같은 값)
    body: Mapped[dict] = mapped_column(JSON)
