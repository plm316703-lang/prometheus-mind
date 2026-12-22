# 로그인 유지(세션)와 회원가입·로그인 API 테스트 (DB 6단계, AI 작성: Claude)
# 임시 SQLite에 마이그레이션(0001→0003)을 적용하고, API의 get_db를 그 DB로 바꿔치기한다.
# 진짜 MySQL과 진짜 .env는 쓰지 않는다.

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
from prometheus_mind.tables import UserSession
from prometheus_mind.accounts import register_user
from prometheus_mind.auth_sessions import create_session, user_for_token, delete_session, delete_all_sessions, SESSION_LIFETIME
from prometheus_mind.auth_api import COOKIE_NAME

ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"
PW = "correct-horse-1"


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'auth.db'}"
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
    # get_db를 "임시 SQLite 창구를 빌려주는 함수"로 바꿔치기한다
    def test_db():
        with Session(engine) as s:
            yield s
    app.dependency_overrides[get_db] = test_db
    yield TestClient(app)  # TestClient는 브라우저처럼 받은 쿠키를 기억했다가 다음 요청에 붙인다
    app.dependency_overrides.clear()  # 다른 테스트 파일에 영향이 없게 되돌린다


def _session_rows(db):
    return db.scalar(select(func.count()).select_from(UserSession))


# ---------------- 세션 로직 (auth_sessions.py) ----------------

def test_create_session_stores_hash_not_token(db):
    user = register_user(db, "a@example.com", PW)
    token = create_session(db, user)
    row = db.scalar(select(UserSession))
    assert row.id != token          # 장부에는 원문이 없다
    assert len(row.id) == 64        # SHA-256 16진수
    assert user_for_token(db, token).id == user.id


def test_tokens_are_different_each_login(db):
    user = register_user(db, "a@example.com", PW)
    assert create_session(db, user) != create_session(db, user)


def test_expired_session_is_rejected_and_removed(db):
    user = register_user(db, "a@example.com", PW)
    start = datetime(2026, 12, 21, tzinfo=timezone.utc)
    token = create_session(db, user, now=start)
    assert user_for_token(db, token, now=start + SESSION_LIFETIME - timedelta(seconds=1)) is not None
    assert user_for_token(db, token, now=start + SESSION_LIFETIME) is None   # 정확히 14일이 되는 순간부터 무효
    assert _session_rows(db) == 0                                            # 만료된 줄은 지워진다


def test_session_of_inactive_user_is_rejected(db):
    user = register_user(db, "a@example.com", PW)
    token = create_session(db, user)
    user.is_active = False
    db.commit()
    assert user_for_token(db, token) is None


@pytest.mark.parametrize("bad", [None, "", "not-a-real-token", "x" * 500])
def test_unknown_or_strange_tokens_are_rejected(db, bad):
    assert user_for_token(db, bad) is None


def test_delete_session_only_removes_that_one(db):
    user = register_user(db, "a@example.com", PW)
    t1, t2 = create_session(db, user), create_session(db, user)  # 두 기기에서 로그인
    delete_session(db, t1)
    assert user_for_token(db, t1) is None
    assert user_for_token(db, t2) is not None
    delete_session(db, t1)  # 이미 지운 걸 또 지워도 오류 없음


def test_delete_all_sessions_logs_out_every_device(db):
    user = register_user(db, "a@example.com", PW)
    tokens = [create_session(db, user) for _ in range(3)]
    delete_all_sessions(db, user.id)
    assert all(user_for_token(db, t) is None for t in tokens)


# ---------------- API (auth_api.py) ----------------

def test_register_sets_cookie_and_me_works(client, verified_register):
    res = verified_register(client, {"email": "Min@Example.com", "password": PW, "display_name": "민혁"})
    assert res.status_code == 201
    assert res.json()["email"] == "min@example.com"
    assert "password" not in str(res.json()).lower()       # 응답에 비밀번호·해시 관련 값이 없다
    cookie = res.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    me = client.get("/api/auth/me")                          # 쿠키를 들고 다시 요청
    assert me.status_code == 200
    assert me.json()["display_name"] == "민혁"


def test_register_without_new_grant_hides_duplicates(client, verified_register, outbox):
    verified_register(client, {"email": "a@example.com", "password": PW})
    res = client.post("/api/auth/register", json={"email": "A@example.com", "password": PW})
    assert res.status_code == 403
    assert len(outbox) == 1


@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "password": PW},
    {"email": "a@example.com", "password": "short"},
    {"email": "a@example.com", "password": PW, "display_name": "가" * 51},
    {"email": "a@example.com"},                                 # 비밀번호 칸 없음
    {"email": "a@example.com", "password": PW, "role": "admin"},  # 정해 두지 않은 칸 → 거부 (스스로 관리자가 되는 시도 등)
    {"email": "a@example.com", "password": 12345678},            # 숫자 → strict라서 거부
])
def test_register_bad_input_is_422(client, verified_register, body):
    if body["email"] == "not-an-email":
        assert client.post("/api/auth/register", json=body).status_code == 422
    else:
        assert verified_register(client, body).status_code == 422


def test_login_wrong_password_and_unknown_email_look_the_same(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW})
    client.cookies.clear()  # 가입 때 받은 쿠키를 버리고 "로그인 안 한 상태"로
    wrong_pw = client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-password"})
    no_user = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": PW})
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json()  # 같은 문구 → 어느 쪽이 틀렸는지 알 수 없다


def test_login_then_logout(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW})
    client.cookies.clear()
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": PW}).status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_logout_removes_session_row_so_old_cookie_fails(client, verified_register, engine):
    # 로그아웃 뒤 누군가 예전 쿠키 값을 복사해 뒀다가 써도 통하지 않아야 한다 (장부에서 지웠으니까)
    verified_register(client, {"email": "a@example.com", "password": PW})
    old_token = client.cookies.get(COOKIE_NAME)
    client.post("/api/auth/logout")
    client.cookies.set(COOKIE_NAME, old_token)
    assert client.get("/api/auth/me").status_code == 401
    with Session(engine) as s:
        assert _session_rows(s) == 0


def test_logout_without_login_is_fine(client):
    assert client.post("/api/auth/logout").status_code == 204


SEND = "/api/auth/verification/send"
VERIFY = "/api/auth/verification/verify"
SIGNUP = {"purpose": "register", "email": "signup@example.org"}


def test_grant_bound_to_browser_step_and_email(client, outbox):
    account = {"email": SIGNUP["email"], "password": PW}
    assert client.post("/api/auth/register", json=account).status_code == 403
    sent = client.post(SEND, json=SIGNUP)
    assert "Path=/api/auth" in sent.headers["set-cookie"]
    assert "HttpOnly" in sent.headers["set-cookie"]
    assert client.post("/api/auth/register", json=account).status_code == 403
    data = dict(SIGNUP, code=outbox[-1][2])
    other = TestClient(app)
    assert other.post(VERIFY, json=data).status_code == 400
    assert client.post(VERIFY, json=dict(data, purpose="login")).status_code == 400
    other.cookies.update(client.cookies)
    assert client.post(VERIFY, json=data).status_code == 200
    assert other.post(VERIFY, json=data).status_code == 400
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/register", json=dict(account, email="other@example.org")).status_code == 403
    assert client.post("/api/auth/register", json=account).status_code == 201
    assert client.get("/api/auth/me").json()["email_verified"] is True


def test_legacy_login_correction_only_after_verification(client, db, outbox):
    user = register_user(db, "old@example.org", PW)
    data = {"purpose": "login", "email": "new@example.org"}
    assert client.post(SEND, json=data).status_code == 403
    login = client.post("/api/auth/login", json={"email": user.email, "password": PW})
    assert login.json()["code"] == "EMAIL_VERIFICATION_REQUIRED"
    assert client.get("/api/auth/me").status_code == 401
    assert client.post(SEND, json=data).status_code == 200
    db.refresh(user)
    assert user.email == "old@example.org"
    assert client.post(VERIFY, json=dict(data, code=outbox[-1][2])).status_code == 200
    me = client.get("/api/auth/me").json()
    assert me["email"] == data["email"] and me["id"] == user.id and me["email_verified"]


def test_optional_only_applies_to_existing_users(client, db):
    from dataclasses import replace
    app.state.auth_config = replace(app.state.auth_config, policy="optional")
    account = {"email": "old@example.org", "password": PW}
    assert client.post("/api/auth/register", json=account).status_code == 403
    register_user(db, account["email"], PW)
    assert client.post("/api/auth/login", json=account).json()["email_verified"] is False


def test_suppressed_registration_has_same_retry_and_invalid_response(client, db, outbox):
    register_user(db, SIGNUP["email"], PW)
    assert client.post(SEND, json=SIGNUP).json() == {"retry_after": 60}
    assert not outbox
    assert client.post(VERIFY, json=dict(SIGNUP, code="123456")).json()["code"] == "INVALID_VERIFICATION_CODE"
    assert client.post(SEND, json=SIGNUP).status_code == 429


def test_resend_revokes_previous_and_preserves_failures(client, monkeypatch, outbox):
    from prometheus_mind import verification
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(verification, "now_utc", lambda: now)
    for attempt in range(3):
        assert client.post(SEND, json=SIGNUP).status_code == 200
        code = outbox[-1][2]
        wrong = "000001" if code == "000000" else "000000"
        for i in range(5):
            result = client.post(VERIFY, json=dict(SIGNUP, code=wrong))
            assert result.json()["code"] == ("INVALID_VERIFICATION_CODE" if i < 4 else "NEW_VERIFICATION_CODE_REQUIRED")
        now += timedelta(seconds=60)
    assert client.post(SEND, json=SIGNUP).status_code == 429
    assert client.post(VERIFY, json=dict(SIGNUP, code=code)).status_code == 429
    now += timedelta(days=1)
    assert client.post(SEND, json=SIGNUP).status_code == 200


def test_resend_invalidates_other_browser(client, outbox, monkeypatch):
    from prometheus_mind import verification
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(verification, "now_utc", lambda: now)
    client.post(SEND, json=SIGNUP)
    first = outbox[-1][2]
    now += timedelta(seconds=60)
    other = TestClient(app)
    other.post(SEND, json=SIGNUP)
    assert client.post(VERIFY, json=dict(SIGNUP, code=first)).status_code == 400
    assert other.post(VERIFY, json=dict(SIGNUP, code=outbox[-1][2])).status_code == 200


def test_delivery_failure_keeps_registration_blocked(client, db, monkeypatch):
    from prometheus_mind import mail
    from prometheus_mind.tables import EmailSendLog

    def unavailable(*args):
        raise mail.MailDeliveryError("테스트 발송 장애")

    monkeypatch.setattr(mail, "send_verification_code", unavailable)
    assert client.post(SEND, json=SIGNUP).status_code == 200
    assert db.scalar(select(EmailSendLog.status)) == "failed"
    account = {"email": SIGNUP["email"], "password": PW}
    assert client.post("/api/auth/register", json=account).status_code == 403
    assert client.get("/api/auth/me").json()["code"] == "NOT_AUTHENTICATED"


def test_password_change_revokes_login_grant(client, db, outbox):
    from prometheus_mind.accounts import change_password
    account = {"email": "old@example.org", "password": PW}
    user = register_user(db, account["email"], PW)
    assert client.post("/api/auth/login", json=account).status_code == 403
    data = {"email": user.email, "purpose": "login"}
    assert client.post(SEND, json=data).status_code == 200
    change_password(db, user, PW, "different-test-password")
    assert client.post(VERIFY, json=dict(data, code=outbox[-1][2])).status_code == 400
    assert client.get("/api/auth/me").status_code == 401


def test_reserved_quota_remains_available_for_login(client, db, outbox):
    from dataclasses import replace
    config = app.state.auth_config
    app.state.auth_config = replace(config, limits=replace(config.limits, server_day=2, reserved=1))
    assert client.post(SEND, json=SIGNUP).status_code == 200
    assert client.post(SEND, json=dict(SIGNUP, email="second@example.org")).status_code == 429
    user = register_user(db, "legacy@example.org", PW)
    assert client.post("/api/auth/login", json={"email": user.email, "password": PW}).status_code == 403
    assert client.post(SEND, json={"email": user.email, "purpose": "login"}).status_code == 200
    assert [item[1] for item in outbox] == ["register", "login"]


def test_verified_duplicate_gets_notice_only(client, db, outbox):
    register_user(db, SIGNUP["email"], PW, verified_at=datetime.now(timezone.utc))
    assert client.post(SEND, json=SIGNUP).json() == {"retry_after": 60}
    assert outbox == [(SIGNUP["email"], "notice", None)]
    assert client.post(VERIFY, json=dict(SIGNUP, code="000000")).json()["code"] == "INVALID_VERIFICATION_CODE"


@pytest.mark.parametrize("seconds,expected", [(299, 200), (300, 400), (301, 400)])
def test_signup_code_deadline(client, outbox, monkeypatch, seconds, expected):
    from prometheus_mind import verification
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(verification, "now_utc", lambda: now)
    assert client.post(SEND, json=SIGNUP).status_code == 200
    now += timedelta(seconds=seconds)
    result = client.post(VERIFY, json=dict(SIGNUP, code=outbox[-1][2]))
    assert result.status_code == expected
    if expected == 400:
        assert result.json()["code"] == "NEW_VERIFICATION_CODE_REQUIRED"
        account = {"email": SIGNUP["email"], "password": PW}
        assert client.post("/api/auth/register", json=account).status_code == 403


@pytest.mark.parametrize("seconds,expected", [(599, 201), (600, 403), (601, 403)])
def test_signup_grant_deadline_starts_at_verification(client, outbox, monkeypatch, seconds, expected):
    from prometheus_mind import verification
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(verification, "now_utc", lambda: now)
    assert client.post(SEND, json=SIGNUP).status_code == 200
    now += timedelta(minutes=4)
    assert client.post(VERIFY, json=dict(SIGNUP, code=outbox[-1][2])).status_code == 200
    now += timedelta(seconds=seconds)
    account = {"email": SIGNUP["email"], "password": PW}
    result = client.post("/api/auth/register", json=account)
    assert result.status_code == expected
    if expected == 403:
        assert result.json()["code"] == "CHALLENGE_EXPIRED"
        assert client.get("/api/auth/me").status_code == 401


def test_signup_session_failure_allows_retry(client, db, outbox, monkeypatch):
    from prometheus_mind.tables import User

    def unavailable(*args, **kwargs):
        raise RuntimeError("세션 저장 장애")

    account = {"email": SIGNUP["email"], "password": PW}
    assert client.post(SEND, json=SIGNUP).status_code == 200
    assert client.post(VERIFY, json=dict(SIGNUP, code=outbox[-1][2])).status_code == 200
    with monkeypatch.context() as patch:
        patch.setattr("prometheus_mind.auth_api.create_session", unavailable)
        with pytest.raises(RuntimeError, match="세션 저장 장애"):
            client.post("/api/auth/register", json=account)
    assert db.scalar(select(User.id).where(User.email == SIGNUP["email"])) is None
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/register", json=account).status_code == 201
