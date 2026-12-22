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
    assert cancel_deletion(db, back, now=T0 + DELETION_GRACE - timedelta(minutes=1)) is True
    assert back.deletion_requested_at is None
    assert cancel_deletion(db, back, now=T0 + DELETION_GRACE - timedelta(minutes=1)) is False  # 이미 취소됐으면 False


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


def test_api_delete_account_requires_explicit_recovery(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW})
    res = client.post("/api/auth/delete-account", json={"password": PW})
    assert res.status_code == 202
    assert "delete_after" in res.json()
    assert client.get("/api/auth/me").status_code == 401  # 바로 로그아웃
    back = client.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    assert back.status_code == 403
    assert back.json()["code"] == "ACCOUNT_RECOVERY_REQUIRED"
    assert datetime.fromisoformat(back.json()["delete_after"]) == datetime.fromisoformat(res.json()["delete_after"])
    assert client.get("/api/auth/me").status_code == 401
    replay = TestClient(app)
    replay.cookies.update(client.cookies)
    body = {"email": "a@example.com", "confirm": True}
    recovered = client.post("/api/auth/recovery", json=body)
    assert recovered.status_code == 200
    assert recovered.json()["deletion_cancelled"] is True
    assert replay.post("/api/auth/recovery", json=body).status_code == 403
    assert client.get("/api/auth/me").status_code == 200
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


def test_reset_clears_only_target_sessions_and_login_lock(db):
    from prometheus_mind.accounts import reset_password
    user = register_user(db, "reset@example.org", PW, verified_at=T0)
    other = register_user(db, "other@example.org", PW)
    first, second = create_session(db, user), create_session(db, user)
    untouched = create_session(db, other)
    for _ in range(MAX_FAILURES):
        assert authenticate(db, user.email, "wrong") is None
    with pytest.raises(LoginLockedError):
        authenticate(db, user.email, PW)
    reset_password(db, user, NEW_PW)
    assert user_for_token(db, first) is None
    assert user_for_token(db, second) is None
    assert user_for_token(db, untouched).id == other.id
    assert authenticate(db, user.email, NEW_PW).id == user.id
    assert authenticate(db, user.email, PW) is None


RECOVERY = "/api/auth/recovery"
RECOVER = {"email": "leaving@example.org", "confirm": True}
CREDENTIALS = {"email": RECOVER["email"], "password": PW}


def pending_recovery(client, db):
    user = register_user(db, RECOVER["email"], PW)
    request_deletion(db, user, PW)
    login = client.post("/api/auth/login", json=CREDENTIALS)
    assert login.status_code == 403
    assert login.json()["code"] == "ACCOUNT_RECOVERY_REQUIRED"
    db.refresh(user)
    assert user.deletion_requested_at is not None
    assert client.get("/api/auth/me").status_code == 401
    return user


def test_decline_preserves_deletion_and_revokes_grant(client, db):
    user = pending_recovery(client, db)
    requested = user.deletion_requested_at
    replay = TestClient(app)
    replay.cookies.update(client.cookies)
    assert client.post(RECOVERY, json=dict(RECOVER, confirm=False)).status_code == 204
    assert replay.post(RECOVERY, json=RECOVER).status_code == 403
    assert client.get("/api/auth/me").status_code == 401
    db.refresh(user)
    assert user.deletion_requested_at == requested


@pytest.mark.parametrize("condition", ["expired", "suspended", "grant_expired", "wrong_email", "missing_cookie"])
def test_recovery_rechecks_grant_and_account(client, db, condition, monkeypatch):
    from prometheus_mind import verification
    user = pending_recovery(client, db)
    body = RECOVER
    if condition == "expired":
        now = verification.now_utc()
        user.deletion_requested_at = now - DELETION_GRACE
        monkeypatch.setattr(verification, "now_utc", lambda: now)
    elif condition == "suspended":
        user.is_active = False
    elif condition == "grant_expired":
        later = verification.now_utc() + timedelta(minutes=10)
        monkeypatch.setattr(verification, "now_utc", lambda: later)
    elif condition == "wrong_email":
        body = dict(RECOVER, email="other@example.org")
    else:
        client.cookies.clear()
    db.commit()
    assert client.post(RECOVERY, json=body).status_code == 403
    assert client.get("/api/auth/me").status_code == 401
    db.refresh(user)
    assert user.deletion_requested_at is not None


def test_recovery_before_email_survives_delivery_outage(client, db, outbox, monkeypatch):
    from prometheus_mind import mail
    user = pending_recovery(client, db)
    data = {"purpose": "login", "email": RECOVER["email"]}
    assert client.post("/api/auth/verification/send", json=data).status_code == 403
    assert client.post(RECOVERY, json={"email": user.email}).status_code == 422
    result = client.post(RECOVERY, json=RECOVER)
    assert result.status_code == 403 and result.json()["code"] == "EMAIL_VERIFICATION_REQUIRED"
    assert not outbox

    def unavailable(*args):
        raise mail.MailDeliveryError("테스트 장애")

    monkeypatch.setattr(mail, "send_verification_code", unavailable)
    assert client.post("/api/auth/verification/send", json=data).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    db.refresh(user)
    assert user.deletion_requested_at is None
    client.cookies.clear()
    assert client.post("/api/auth/login", json=CREDENTIALS).json()["code"] == "EMAIL_VERIFICATION_REQUIRED"


def test_recovery_requires_email_before_session(client, db, outbox):
    user = pending_recovery(client, db)
    result = client.post(RECOVERY, json=RECOVER)
    assert result.json()["code"] == "EMAIL_VERIFICATION_REQUIRED"
    data = {"purpose": "login", "email": user.email}
    assert client.post("/api/auth/verification/send", json=data).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    verified = client.post("/api/auth/verification/verify", json=dict(data, code=outbox[-1][2]))
    assert verified.status_code == 200
    assert client.get("/api/auth/me").json()["id"] == user.id


def test_repeat_deletion_preserves_first_deadline_and_recovery(client, db):
    user = pending_recovery(client, db)
    first = user.deletion_requested_at.replace(tzinfo=timezone.utc)
    deadline = request_deletion(db, user, PW, now=first + timedelta(hours=1))
    assert deadline == first + DELETION_GRACE
    assert client.post(RECOVERY, json=RECOVER).json()["code"] == "EMAIL_VERIFICATION_REQUIRED"


def test_deletion_already_removed_sessions_at_first_commit(db):
    user = register_user(db, RECOVER["email"], PW)
    first, second = create_session(db, user), create_session(db, user)
    request_deletion(db, user, PW)
    assert db.scalar(select(func.count()).select_from(UserSession).where(UserSession.user_id == user.id)) == 0
    assert user_for_token(db, first) is None
    assert user_for_token(db, second) is None


def test_leftover_session_cannot_skip_recovery(db):
    user = register_user(db, RECOVER["email"], PW)
    token = create_session(db, user)
    # 구버전에서 탈퇴 신청만 저장된 뒤 중단된 상태를 재현한다.
    user.deletion_requested_at = datetime.now(timezone.utc)
    db.commit()
    assert user_for_token(db, token) is None
    assert cancel_deletion(db, user)
    assert user_for_token(db, token) is None


def test_purge_removes_pending_recovery_grant(client, db):
    from prometheus_mind.tables import AuthChallenge
    user = pending_recovery(client, db)
    user_id = user.id
    deadline = user.deletion_requested_at.replace(tzinfo=timezone.utc) + DELETION_GRACE
    assert purge_deleted_users(db, now=deadline) == 1
    assert db.scalar(select(AuthChallenge.id).where(AuthChallenge.user_id == user_id)) is None
    assert client.post(RECOVERY, json=RECOVER).status_code == 403


@pytest.mark.parametrize("value", ["true", 1, None])
def test_recovery_requires_explicit_boolean(client, db, value):
    user = pending_recovery(client, db)
    assert client.post(RECOVERY, json=dict(RECOVER, confirm=value)).status_code == 422
    db.refresh(user)
    assert user.deletion_requested_at is not None
    assert client.get("/api/auth/me").status_code == 401


def test_other_device_cannot_recover_again(client, db):
    user = pending_recovery(client, db)
    other = TestClient(app)
    assert other.post("/api/auth/login", json=CREDENTIALS).json()["code"] == "ACCOUNT_RECOVERY_REQUIRED"
    assert client.post(RECOVERY, json=RECOVER).json()["code"] == "EMAIL_VERIFICATION_REQUIRED"
    assert other.post(RECOVERY, json=RECOVER).status_code == 403
    assert other.get("/api/auth/me").status_code == 401
    db.refresh(user)
    assert user.deletion_requested_at is None


def test_recovery_session_failure_rolls_back_and_allows_retry(client, db, verified_register, monkeypatch):
    verified_register(client, CREDENTIALS)
    assert client.post("/api/auth/delete-account", json={"password": PW}).status_code == 202
    login = client.post("/api/auth/login", json=CREDENTIALS)
    assert login.json()["code"] == "ACCOUNT_RECOVERY_REQUIRED"

    def unavailable(*args, **kwargs):
        raise RuntimeError("복구 중 세션 저장 장애")

    with monkeypatch.context() as patch:
        patch.setattr("prometheus_mind.auth_api.create_session", unavailable)
        with pytest.raises(RuntimeError, match="복구 중 세션 저장 장애"):
            client.post(RECOVERY, json=RECOVER)
    requested = db.scalar(select(User.deletion_requested_at).where(User.email == RECOVER["email"]))
    assert requested.replace(tzinfo=timezone.utc) + DELETION_GRACE == datetime.fromisoformat(login.json()["delete_after"])
    assert client.get("/api/auth/me").status_code == 401
    assert client.post(RECOVERY, json=RECOVER).status_code == 200


def test_recovery_optional_policy_still_requires_explicit_choice(client, db, outbox):
    from dataclasses import replace
    app.state.auth_config = replace(app.state.auth_config, policy="optional")
    user = pending_recovery(client, db)
    result = client.post(RECOVERY, json=RECOVER)
    assert result.status_code == 200
    assert result.json()["deletion_cancelled"] is True
    assert result.json()["email_verified"] is False
    assert client.get("/api/auth/me").json()["id"] == user.id
    assert not outbox


# ---------------- 비밀번호 재확인 제한 (0021 4항, 0008) ----------------

CHANGE = ("/api/auth/password", {"current_password": "wrong-password", "new_password": NEW_PW})
LEAVE = ("/api/auth/delete-account", {"password": "wrong-password"})


@pytest.fixture
def two_devices(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW})
    other = TestClient(app)
    assert other.post("/api/auth/login", json={"email": "a@example.com", "password": PW}).status_code == 200
    return client, other


# 변경과 탈퇴를 섞어 틀려도 한 기기의 횟수로 함께 센다
@pytest.mark.parametrize("attempts", [[CHANGE] * 5, [LEAVE] * 5, [CHANGE, LEAVE, CHANGE, LEAVE, CHANGE]])
def test_fifth_wrong_password_logs_out_only_that_device(two_devices, attempts):
    here, other = two_devices
    for path, body in attempts[:4]:
        response = here.post(path, json=body)
        assert (response.status_code, response.json()["code"]) == (403, "WRONG_PASSWORD")
    assert here.get("/api/auth/me").status_code == 200   # 네 번째까지는 로그인 유지
    path, body = attempts[4]
    response = here.post(path, json=body)
    assert (response.status_code, response.json()["code"]) == (401, "NOT_AUTHENTICATED")
    assert COOKIE_NAME not in here.cookies
    assert here.get("/api/auth/me").status_code == 401
    assert other.get("/api/auth/me").status_code == 200  # 주인의 다른 기기는 그대로


def test_stolen_cookie_cannot_continue_after_limit(two_devices):
    here, _ = two_devices
    stolen = {"Cookie": f"{COOKIE_NAME}={here.cookies[COOKIE_NAME]}"}
    for _ in range(5):
        here.post(CHANGE[0], json=CHANGE[1])
    right = {"current_password": PW, "new_password": NEW_PW}
    assert TestClient(app).post(CHANGE[0], json=right, headers=stolen).status_code == 401  # 맞는 비밀번호도 소용없다


def test_failures_are_counted_per_device_and_restart_after_login(two_devices):
    here, other = two_devices
    for device in (here, other):
        for _ in range(4):
            assert device.post(CHANGE[0], json=CHANGE[1]).status_code == 403
    here.post("/api/auth/logout")
    here.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    assert here.post(CHANGE[0], json=CHANGE[1]).status_code == 403   # 새 로그인은 0부터 센다
    assert other.post(CHANGE[0], json=CHANGE[1]).status_code == 401  # 다른 기기의 횟수는 남아 있다


def test_fourth_failure_then_right_password_still_works(two_devices):
    here, _ = two_devices
    for _ in range(4):
        here.post(CHANGE[0], json=CHANGE[1])
    assert here.post(CHANGE[0], json={"current_password": PW, "new_password": NEW_PW}).status_code == 204
    assert here.get("/api/auth/me").status_code == 200
