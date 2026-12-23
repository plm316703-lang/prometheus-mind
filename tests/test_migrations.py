# 마이그레이션 테스트 (DB 3·4단계, AI 작성: Claude)
# 진짜 MySQL 대신 임시 폴더(tmp_path)의 SQLite 파일에 마이그레이션을 실제로 적용해 본다.
# 진짜 .env는 읽지 않는다: 주소를 config.attributes로 직접 넘긴다 (alembic/env.py 참고)

from datetime import datetime, timezone
from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from prometheus_mind.db import make_engine
from prometheus_mind.tables import (
    Base, User, AuthIdentity, AuthChallenge, EmailVerificationCode, EmailVerificationFailure, EmailSendLog,
    LearningRecord, LessonAttempt,
)

ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"  # 실행 위치와 관계없이 저장소의 설정 파일


@pytest.fixture
def db(tmp_path):
    # 테스트마다 새 SQLite 파일 주소와, 그 주소를 쓰는 alembic 설정을 만든다
    url = f"sqlite:///{tmp_path / 'test.db'}"
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = url
    return url, config


def _columns(url, table):
    return {c["name"] for c in inspect(make_engine(url)).get_columns(table)}


def test_upgrade_head_creates_users_and_auth_identities(db):
    url, config = db
    command.upgrade(config, "head")  # 터미널의 "alembic upgrade head"와 같다
    # 0002 이후: 비밀번호는 users에 없고 auth_identities에 있다 / 0004: 탈퇴 요청 시각 / 0006: 역할
    assert _columns(url, "users") == {"id", "email", "display_name", "is_active", "created_at", "updated_at", "deletion_requested_at", "role", "email_verified_at",
                                      "policy_agreed_at", "policy_version"}
    assert _columns(url, "auth_identities") == {"id", "user_id", "provider", "provider_uid", "password_hash", "created_at"}


def test_upgrade_0001_then_head_keeps_existing_user(db):
    # 학원 PC처럼 0001까지만 적용된 DB에 회원이 있어도 0002가 그 행을 지우지 않고 새 칸을 채워야 한다
    url, config = db
    command.upgrade(config, "0001")
    with make_engine(url).begin() as conn:  # begin(): 블록이 끝나면 자동으로 저장(commit)
        conn.exec_driver_sql(
            "INSERT INTO users (id, email, password_hash, created_at) VALUES ('u1', 'old@example.com', 'h', '2026-12-21 00:00:00')"
        )
    command.upgrade(config, "head")
    with make_engine(url).connect() as conn:
        row = conn.exec_driver_sql("SELECT email, is_active, updated_at, email_verified_at FROM users").one()
    assert row[0] == "old@example.com"
    assert row[1] in (1, True)          # 기존 행도 is_active 기본값 True
    assert row[3] is None  # 0007: 기존 계정의 이메일 인증 시각은 비어 있어야 한다
    assert row[2] is not None           # updated_at은 created_at으로 채워졌다


def test_downgrade_to_0001_restores_old_users_shape(db):
    url, config = db
    command.upgrade(config, "head")
    command.downgrade(config, "0001")  # 0002만 되돌리기
    assert _columns(url, "users") == {"id", "email", "password_hash", "created_at"}
    assert "auth_identities" not in inspect(make_engine(url)).get_table_names()


def test_downgrade_base_removes_users_table(db):
    url, config = db
    command.upgrade(config, "head")
    command.downgrade(config, "base")  # 맨 처음(표 없음)으로 되돌리기
    tables = inspect(make_engine(url)).get_table_names()
    assert "users" not in tables and "auth_identities" not in tables


def test_tables_py_matches_migrations(db):
    # 설계도(tables.py)를 고치고 마이그레이션을 안 만들면(또는 그 반대) 여기서 걸린다
    url, config = db
    command.upgrade(config, "head")
    with make_engine(url).connect() as conn:
        differences = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert differences == []


def test_same_email_twice_is_rejected(db):
    # unique 규칙이 진짜 DB에서 동작하는지: 같은 이메일 두 번째 저장은 DB가 거부해야 한다
    url, config = db
    command.upgrade(config, "head")
    engine = make_engine(url)
    with Session(engine) as session:
        session.add(User(email="min@example.com"))
        session.commit()
    with Session(engine) as session:
        session.add(User(email="min@example.com"))
        with pytest.raises(IntegrityError):  # IntegrityError: DB 규칙(unique 등)을 어겼을 때 나는 오류
            session.commit()


def test_new_user_gets_id_and_created_at(db):
    # id·created_at은 저장할 때 서버(코드)가 채운다. 사람이 넣지 않아도 비어 있으면 안 된다
    url, config = db
    command.upgrade(config, "head")
    with Session(make_engine(url)) as session:
        user = User(email="a@example.com")
        session.add(user)
        session.commit()
        assert len(user.id) == 36
        assert user.created_at is not None
        assert user.updated_at is not None
        assert user.is_active is True


def test_same_provider_uid_twice_is_rejected(db):
    # 구글 계정 하나(같은 provider + 같은 고유번호)가 두 사람에게 연결되면 안 된다
    url, config = db
    command.upgrade(config, "head")
    engine = make_engine(url)
    with Session(engine) as session:
        a, b = User(email="a@example.com"), User(email="b@example.com")
        session.add_all([a, b])
        session.flush()  # flush: 아직 저장 확정(commit)은 안 하고 DB에 보내서 id를 받아 둔다
        session.add(AuthIdentity(user_id=a.id, provider="google", provider_uid="sub-123"))
        session.commit()
        session.add(AuthIdentity(user_id=b.id, provider="google", provider_uid="sub-123"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_one_user_can_have_password_and_google_identity(db):
    # 사람 한 명 = 열쇠 여러 개: 비밀번호 열쇠와 구글 열쇠를 함께 가질 수 있다
    url, config = db
    command.upgrade(config, "head")
    with Session(make_engine(url)) as session:
        user = User(email="a@example.com")
        session.add(user)
        session.flush()
        session.add_all([
            AuthIdentity(user_id=user.id, provider="password", provider_uid=user.id, password_hash="h"),
            AuthIdentity(user_id=user.id, provider="google", provider_uid="sub-1"),
        ])
        session.commit()
        count = session.query(AuthIdentity).filter_by(user_id=user.id).count()
    assert count == 2


def test_auth_identity_repr_hides_password_hash():
    shown = repr(AuthIdentity(user_id="1", provider="password", provider_uid="1", password_hash="secret-hash"))
    assert "secret-hash" not in shown


def test_alembic_ini_is_ascii_only():
    # Alembic은 alembic.ini를 컴퓨터 기본 글자 방식으로 읽는다. 한국어 Windows(cp949)에서
    # UTF-8 한글이 있으면 깨진다. Linux CI는 UTF-8이라 그냥 두면 이 실수를 못 잡으므로 직접 검사한다
    text = ALEMBIC_INI.read_bytes()
    assert text.isascii(), "alembic.ini에는 영어·숫자·기호만 쓴다 (설명은 alembic/env.py에)"


def test_upgrade_0005_logs_out_existing_sessions_but_keeps_users(db):
    # 0005는 기존 로그인 줄을 지운다(다시 로그인하면 됨). 사람·열쇠는 남아야 한다
    url, config = db
    command.upgrade(config, "0004")
    with make_engine(url).begin() as conn:
        conn.exec_driver_sql("INSERT INTO users (id, email, is_active, created_at, updated_at) VALUES ('u1', 'a@example.com', 1, '2026-12-21 00:00:00', '2026-12-21 00:00:00')")
        conn.exec_driver_sql("INSERT INTO user_sessions (id, user_id, created_at, expires_at) VALUES ('h1', 'u1', '2026-12-21 00:00:00', '2027-01-04 00:00:00')")
    command.upgrade(config, "head")
    with make_engine(url).connect() as conn:
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM user_sessions").scalar() == 0
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM users").scalar() == 1


def test_0007_round_trip_keeps_existing_user_and_session(db):
    url, config = db
    command.upgrade(config, "0006")
    engine = make_engine(url)
    before = set(inspect(engine).get_table_names())
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO users (id, email, created_at, updated_at) "
            "VALUES ('u1', 'old@example.com', '2026-12-21', '2026-12-21')"
        )
        conn.exec_driver_sql(
            "INSERT INTO user_sessions (id, public_id, user_id, created_at, expires_at) "
            "VALUES ('s1', 'p1', 'u1', '2026-12-21', '2027-01-04')"
        )

    command.upgrade(config, "0007")
    assert set(inspect(engine).get_table_names()) - before == {
        "auth_challenges", "email_verification_codes", "email_verification_failures", "email_send_logs",
    }
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT email_verified_at FROM users").one() == (None,)
        assert conn.exec_driver_sql("SELECT id FROM user_sessions").one() == ("s1",)

    command.downgrade(config, "0006")
    assert set(inspect(engine).get_table_names()) == before
    assert "email_verified_at" not in _columns(url, "users")
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT email FROM users").one() == ("old@example.com",)
        assert conn.exec_driver_sql("SELECT user_id FROM user_sessions").one() == ("u1",)


def test_0007_cascade_leaves_independent_logs_and_counts(db):
    url, config = db
    command.upgrade(config, "head")  # User 클래스로 저장하므로 표도 지금 모양이어야 한다
    now = datetime.now(timezone.utc)
    email = "test@example.org"
    with make_engine(url).connect() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        with Session(conn) as session:
            user = User(email=email)
            session.add(user)
            session.flush()
            challenge = AuthChallenge(user_id=user.id, email=email, purpose="login", step="verify_email",
                                      token_hash="a" * 64, expires_at=now)
            session.add(challenge)
            session.flush()
            session.add(EmailVerificationCode(challenge_id=challenge.id, user_id=user.id, email=email,
                                              purpose="login", code_hash="b" * 64, expires_at=now))
            session.add(EmailVerificationFailure(email=email, purpose="login", failed_attempts=1,
                                                 first_failed_at=now, last_failed_at=now))
            session.add(EmailSendLog(email=email, purpose="login", delivery_method="terminal", status="sent", sent_at=now))
            session.flush()
            session.delete(user)
            session.flush()
            assert conn.exec_driver_sql("SELECT COUNT(*) FROM auth_challenges").scalar() == 0
            assert conn.exec_driver_sql("SELECT COUNT(*) FROM email_verification_codes").scalar() == 0
            assert conn.exec_driver_sql("SELECT COUNT(*) FROM email_verification_failures").scalar() == 1
            assert conn.exec_driver_sql("SELECT COUNT(*) FROM email_send_logs").scalar() == 1


def test_0007_unique_failures_per_email_and_purpose(db):
    url, config = db
    command.upgrade(config, "0007")
    now = datetime.now(timezone.utc)
    with Session(make_engine(url)) as session:
        for purpose in ("login", "reset", "login"):
            session.add(EmailVerificationFailure(email="a@example.org", purpose=purpose, failed_attempts=1,
                                                 first_failed_at=now, last_failed_at=now))
            if purpose == "reset":
                session.flush()  # 같은 주소라도 용도가 다르면 허용한다
        with pytest.raises(IntegrityError):
            session.flush()


def test_0008_keeps_sessions_and_starts_from_zero(db):
    url, config = db
    command.upgrade(config, "0007")
    engine = make_engine(url)
    with engine.begin() as conn:
        conn.exec_driver_sql("INSERT INTO users (id, email, created_at, updated_at) VALUES ('u1', 'a@example.com', '2026-12-21', '2026-12-21')")
        conn.exec_driver_sql("INSERT INTO user_sessions (id, public_id, user_id, created_at, expires_at) VALUES ('s1', 'p1', 'u1', '2026-12-21', '2027-01-04')")
    command.upgrade(config, "0008")
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT id, password_failures FROM user_sessions").one() == ("s1", 0)
    command.downgrade(config, "0007")
    assert "password_failures" not in _columns(url, "user_sessions")
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT id FROM user_sessions").one() == ("s1",)


# ---- 0009: 계정별 학습 기록 (0024) ----
def _add_users(conn):
    for user in ("u1", "u2"):
        conn.exec_driver_sql(
            "INSERT INTO users (id, email, created_at, updated_at) VALUES (?, ?, '2026-12-23', '2026-12-23')",
            (user, f"{user}@example.com"),
        )


def test_0009_round_trip_keeps_existing_user(db):
    url, config = db
    command.upgrade(config, "0008")
    engine = make_engine(url)
    before = set(inspect(engine).get_table_names())
    with engine.begin() as conn:
        _add_users(conn)
    command.upgrade(config, "0009")
    assert set(inspect(engine).get_table_names()) - before == {"learning_records", "lesson_attempts"}
    command.downgrade(config, "0008")
    assert set(inspect(engine).get_table_names()) == before
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM users").scalar() == 2


@pytest.mark.parametrize("make", [
    lambda user: LearningRecord(user_id=user, record_id="same", revision=1, body={}),
    lambda user: LessonAttempt(user_id=user, attempt_id="same", body={}),
])
def test_0009_same_id_is_rejected_only_within_one_user(db, make):
    url, config = db
    command.upgrade(config, "head")
    engine = make_engine(url)
    with engine.begin() as conn:
        _add_users(conn)
    with Session(engine) as session:
        session.add_all([make("u1"), make("u2")])  # 주인이 다르면 같은 id도 저장된다
        session.commit()
        session.add(make("u1"))                    # 같은 주인의 같은 id는 DB가 거부한다
        with pytest.raises(IntegrityError):
            session.commit()


def test_0009_deleting_user_removes_only_their_records(db):
    url, config = db
    command.upgrade(config, "head")
    with make_engine(url).connect() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")  # SQLite는 켜야 외래 키 규칙을 지킨다
        _add_users(conn)
        with Session(conn) as session:
            for user in ("u1", "u2"):
                session.add(LearningRecord(user_id=user, record_id="r", revision=1, body={}))
                session.add(LessonAttempt(user_id=user, attempt_id="a", body={}))
            session.flush()
            conn.exec_driver_sql("DELETE FROM users WHERE id = 'u1'")
            for table in ("learning_records", "lesson_attempts"):
                assert conn.exec_driver_sql(f"SELECT user_id FROM {table}").all() == [("u2",)]


def test_0009_keeps_old_record_body_as_it_was(db):
    # 옛 기록: 없는 칸은 없는 채로, 시각은 시간대까지 그대로 돌아와야 한다
    url, config = db
    command.upgrade(config, "head")
    engine = make_engine(url)
    with engine.begin() as conn:
        _add_users(conn)
    old = {"id": "r", "schema_version": 1, "created_at": "2026-12-03T00:30:00+09:00", "topic": "한글", "exercise": None}
    with Session(engine) as session:
        session.add(LearningRecord(user_id="u1", record_id="r", revision=0, body=old))
        session.commit()
    with Session(engine) as session:
        assert session.query(LearningRecord).one().body == old


# ---- 0010: 처리방침 동의 (0026) ----
def test_0010_round_trip_leaves_old_users_without_agreement(db):
    url, config = db
    command.upgrade(config, "0009")
    engine = make_engine(url)
    with engine.begin() as conn:
        _add_users(conn)
    command.upgrade(config, "0010")
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT policy_agreed_at, policy_version FROM users").all() == [(None, None)] * 2
    command.downgrade(config, "0009")
    assert "policy_version" not in _columns(url, "users")
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM users").scalar() == 2
