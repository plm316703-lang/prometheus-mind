# 비밀번호 변경·회원 탈퇴·로그인 시도 제한 테스트 (DB 7단계, AI 작성: Claude)
# 시각이 중요한 테스트는 now=를 직접 넘겨서 "15분 뒤", "7일 뒤"를 흉내 낸다 (진짜로 기다리지 않는다)

from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from prometheus_mind.api import app
from prometheus_mind.db import make_engine, get_db
from prometheus_mind.tables import User, AuthIdentity, UserSession, LoginFailure
from prometheus_mind.accounts import (
    register_user, authenticate, change_password, request_deletion, cancel_deletion, purge_deleted_users,
    LoginLockedError, WrongPasswordError, WeakPasswordError, NoPasswordLoginError,
    MAX_FAILURES, LOCK_DURATION, FAILURE_WINDOW, DELETION_GRACE,
)
from prometheus_mind.auth_sessions import create_session, user_for_token
from prometheus_mind.auth_api import COOKIE_NAME

ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"
PW = "correct-horse-1"
NEW_PW = "battery-staple-2"
T0 = datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc)  # 테스트용 기준 시각


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'life.db'}"
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = url
    command.upgrade(config, "head")
    return make_engine(url)


@pytest.fixture
def db(engine):
    with Session(engine) as s:
        yield s


@pytest.fixture
def client(engine, outbox):
    def test_db():
        with Session(engine) as s:
            yield s
    app.dependency_overrides[get_db] = test_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def _count(db, table):
    return db.scalar(select(func.count()).select_from(table))


# ---------------- 로그인 시도 제한 ----------------

def test_five_failures_lock_even_the_right_password(db):
    register_user(db, "a@example.com", PW)
    for i in range(MAX_FAILURES):
        assert authenticate(db, "a@example.com", "wrong-pw-xx", now=T0 + timedelta(seconds=i)) is None
    with pytest.raises(LoginLockedError):  # 잠긴 동안은 맞는 비밀번호도 소용없다
        authenticate(db, "a@example.com", PW, now=T0 + timedelta(minutes=1))


def test_lock_ends_after_lock_duration(db):
    register_user(db, "a@example.com", PW)
    for i in range(MAX_FAILURES):
        authenticate(db, "a@example.com", "wrong-pw-xx", now=T0 + timedelta(seconds=i))
    later = T0 + timedelta(seconds=MAX_FAILURES) + LOCK_DURATION
    assert authenticate(db, "a@example.com", PW, now=later) is not None


def test_four_failures_then_success_clears_count(db):
    register_user(db, "a@example.com", PW)
    for i in range(MAX_FAILURES - 1):
        authenticate(db, "a@example.com", "wrong-pw-xx", now=T0)
    assert authenticate(db, "a@example.com", PW, now=T0) is not None
    assert _count(db, LoginFailure) == 0  # 성공하면 실패 기록이 지워진다


def test_failures_spread_over_window_do_not_lock(db):
    # 15분 창이 지나면 처음부터 센다 → 하루에 가끔 틀리는 사람은 잠기지 않는다
    register_user(db, "a@example.com", PW)
    for i in range(MAX_FAILURES + 2):
        authenticate(db, "a@example.com", "wrong-pw-xx", now=T0 + i * (FAILURE_WINDOW + timedelta(seconds=1)))
    assert authenticate(db, "a@example.com", PW, now=T0 + timedelta(days=1)) is not None


def test_unknown_email_is_locked_too(db):
    # 가입 안 된 이메일도 똑같이 잠긴다 → 잠기는지 아닌지로 가입 여부를 알 수 없다
    for i in range(MAX_FAILURES):
        authenticate(db, "nobody@example.com", "wrong-pw-xx", now=T0)
    with pytest.raises(LoginLockedError):
        authenticate(db, "nobody@example.com", PW, now=T0)


def test_lock_is_per_email(db):
    register_user(db, "a@example.com", PW)
    register_user(db, "b@example.com", PW)
    for i in range(MAX_FAILURES):
        authenticate(db, "a@example.com", "wrong-pw-xx", now=T0)
    assert authenticate(db, "b@example.com", PW, now=T0) is not None  # 다른 사람은 영향 없음


# ---------------- 비밀번호 변경 ----------------

def test_change_password_then_only_new_password_works(db):
    user = register_user(db, "a@example.com", PW)
    change_password(db, user, PW, NEW_PW)
    assert authenticate(db, "a@example.com", PW) is None
    assert authenticate(db, "a@example.com", NEW_PW) is not None


def test_change_password_needs_right_current_password(db):
    user = register_user(db, "a@example.com", PW)
    with pytest.raises(WrongPasswordError):
        change_password(db, user, "not-my-password", NEW_PW)


def test_change_password_rejects_same_or_short_new_password(db):
    user = register_user(db, "a@example.com", PW)
    with pytest.raises(WeakPasswordError):
        change_password(db, user, PW, PW)
    with pytest.raises(WeakPasswordError):
        change_password(db, user, PW, "short")


def test_change_password_for_google_only_user_is_refused(db):
    user = User(email="g@example.com")
    db.add(user)
    db.flush()
    db.add(AuthIdentity(user_id=user.id, provider="google", provider_uid="sub-1"))
    db.commit()
    with pytest.raises(NoPasswordLoginError):
        change_password(db, user, PW, NEW_PW)


# ---------------- 회원 탈퇴 ----------------

def test_request_deletion_needs_password_and_returns_delete_time(db):
    user = register_user(db, "a@example.com", PW)
    with pytest.raises(WrongPasswordError):
        request_deletion(db, user, "not-my-password", now=T0)
    assert request_deletion(db, user, PW, now=T0) == T0 + DELETION_GRACE


def test_login_within_grace_works_and_cancel_restores(db):
    user = register_user(db, "a@example.com", PW)
    request_deletion(db, user, PW, now=T0)
    back = authenticate(db, "a@example.com", PW, now=T0 + DELETION_GRACE - timedelta(minutes=1))
    assert back is not None
    assert cancel_deletion(db, back) is True
    assert back.deletion_requested_at is None
    assert cancel_deletion(db, back) is False  # 이미 취소됐으면 False


def test_login_after_grace_fails(db):
    user = register_user(db, "a@example.com", PW)
    request_deletion(db, user, PW, now=T0)
    assert authenticate(db, "a@example.com", PW, now=T0 + DELETION_GRACE) is None


def test_purge_removes_only_expired_deletions_and_their_data(db):
    leaving = register_user(db, "leaving@example.com", PW)
    staying = register_user(db, "staying@example.com", PW)
    recent = register_user(db, "recent@example.com", PW)
    create_session(db, leaving)
    request_deletion(db, leaving, PW, now=T0)
    request_deletion(db, recent, PW, now=T0 + timedelta(days=6))
    assert purge_deleted_users(db, now=T0 + DELETION_GRACE) == 1  # 7일 지난 1명만
    emails = set(db.scalars(select(User.email)))
    assert emails == {"staying@example.com", "recent@example.com"}
    assert db.scalar(select(func.count()).select_from(AuthIdentity).where(AuthIdentity.user_id == leaving.id)) == 0
    assert db.scalar(select(func.count()).select_from(UserSession).where(UserSession.user_id == leaving.id)) == 0


def test_purge_with_nothing_to_do(db):
    register_user(db, "a@example.com", PW)
    assert purge_deleted_users(db, now=T0) == 0


# ---------------- API ----------------

def test_api_change_password_logs_out_other_devices(client, verified_register, engine):
    verified_register(client, {"email": "a@example.com", "password": PW})
    other_device = TestClient(app)  # 두 번째 기기
    other_device.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    assert other_device.get("/api/auth/me").status_code == 200

    res = client.post("/api/auth/password", json={"current_password": PW, "new_password": NEW_PW})
    assert res.status_code == 204
    assert client.get("/api/auth/me").status_code == 200        # 바꾼 기기는 그대로 로그인
    assert other_device.get("/api/auth/me").status_code == 401  # 다른 기기는 로그아웃됨


@pytest.mark.parametrize("body, status", [
    ({"current_password": "wrong-pw-xx", "new_password": NEW_PW}, 403),
    ({"current_password": PW, "new_password": "short"}, 422),
    ({"current_password": PW}, 422),
])
def test_api_change_password_errors(client, verified_register, body, status):
    verified_register(client, {"email": "a@example.com", "password": PW})
    assert client.post("/api/auth/password", json=body).status_code == status


def test_api_change_password_needs_login(client):
    assert client.post("/api/auth/password", json={"current_password": PW, "new_password": NEW_PW}).status_code == 401


def test_api_delete_account_then_login_restores(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW})
    res = client.post("/api/auth/delete-account", json={"password": PW})
    assert res.status_code == 202
    assert "delete_after" in res.json()
    assert client.get("/api/auth/me").status_code == 401  # 바로 로그아웃
    back = client.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    assert back.status_code == 200
    assert back.json()["deletion_cancelled"] is True
    again = client.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    assert again.json()["deletion_cancelled"] is False


def test_api_delete_account_wrong_password_is_403(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW})
    assert client.post("/api/auth/delete-account", json={"password": "wrong-pw-xx"}).status_code == 403
    assert client.get("/api/auth/me").status_code == 200  # 실패하면 그대로 로그인 상태


def test_api_login_lock_is_429_with_retry_after(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW})
    client.cookies.clear()
    for _ in range(MAX_FAILURES):
        assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-pw-xx"}).status_code == 401
    locked = client.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    assert locked.status_code == 429
    assert int(locked.headers["retry-after"]) > 0
