# 로그인 유지(세션)와 회원가입·로그인 API 테스트 (DB 6단계, AI 작성: Claude)
# 임시 SQLite에 마이그레이션(0001→0003)을 적용하고, API의 get_db를 그 DB로 바꿔치기한다.
# 진짜 MySQL과 진짜 .env는 쓰지 않는다.

from dataclasses import replace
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
from prometheus_mind.tables import User, UserSession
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


RESET = "/api/auth/password/reset"
RESET_REQUEST = {"purpose": "reset", "email": "reset@example.org"}
NEW_PASSWORD = {"email": RESET_REQUEST["email"], "new_password": "replacement-test-password"}


def start_reset(client, db, outbox):
    user = register_user(db, RESET_REQUEST["email"], PW, verified_at=datetime.now(timezone.utc))
    assert client.post(SEND, json=RESET_REQUEST).status_code == 200
    assert outbox[-1][:2] == (user.email, "reset")
    return user, dict(RESET_REQUEST, code=outbox[-1][2])


def test_reset_requires_own_grant_and_new_login(client, db, outbox):
    user, data = start_reset(client, db, outbox)
    other = TestClient(app)
    assert other.post("/api/auth/login", json={"email": user.email, "password": PW}).status_code == 200
    assert client.post(RESET, json=NEW_PASSWORD).status_code == 403
    assert client.post(VERIFY, json=dict(data, purpose="register")).status_code == 400
    assert client.post(VERIFY, json=data).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert other.post(RESET, json=NEW_PASSWORD).status_code == 403
    assert client.post(RESET, json=dict(NEW_PASSWORD, email="other@example.org")).status_code == 403
    assert client.post(RESET, json=dict(NEW_PASSWORD, new_password="short")).status_code == 422
    assert other.get("/api/auth/me").status_code == 200
    replay = TestClient(app)
    replay.cookies.update(client.cookies)
    assert client.post(RESET, json=NEW_PASSWORD).status_code == 204
    assert replay.post(RESET, json=NEW_PASSWORD).status_code == 403
    assert other.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": user.email, "password": PW}).status_code == 401
    assert client.post("/api/auth/login", json={"email": user.email, "password": NEW_PASSWORD["new_password"]}).status_code == 200


def test_reset_responses_identical_for_unknown_unverified_and_verified(client, db, outbox):
    register_user(db, "unverified@example.org", PW)
    register_user(db, "verified@example.org", PW, verified_at=datetime.now(timezone.utc))
    outcomes = []
    for email in ("unknown@example.org", "unverified@example.org", "verified@example.org"):
        data = dict(RESET_REQUEST, email=email)
        responses = [client.post(SEND, json=data), client.post(SEND, json=data)]
        wrong = "000000" if not outbox or outbox[-1][2] != "000000" else "000001"
        responses.extend(client.post(VERIFY, json=dict(data, code=wrong)) for _ in range(6))
        outcomes.append([(r.status_code, r.json()) for r in responses])
    assert outcomes[0] == outcomes[1] == outcomes[2]
    assert outcomes[0][0][0] == 200 and outcomes[0][1][0] == 429
    assert outcomes[0][-1][1]["code"] == "NEW_VERIFICATION_CODE_REQUIRED"
    assert len(outbox) == 1 and outbox[0][:2] == ("verified@example.org", "reset")


@pytest.mark.parametrize("change", ["suspended", "email", "unverified", "expired", "password"])
def test_reset_rechecks_account_and_expiry(client, db, outbox, change, monkeypatch):
    from prometheus_mind import verification
    from prometheus_mind.accounts import change_password
    user, data = start_reset(client, db, outbox)
    assert client.post(VERIFY, json=data).status_code == 200
    if change == "suspended":
        user.is_active = False
    elif change == "email":
        user.email = "another@example.org"
    elif change == "unverified":
        user.email_verified_at = None
    elif change == "password":
        change_password(db, user, PW, "another-test-password")
    else:
        future = verification.now_utc() + timedelta(minutes=10)
        monkeypatch.setattr(verification, "now_utc", lambda: future)
    db.commit()
    assert client.post(RESET, json=NEW_PASSWORD).status_code == 403
    assert client.get("/api/auth/me").status_code == 401


def test_reset_preserves_pending_deletion(client, db, outbox):
    requested = datetime.now(timezone.utc)
    user = register_user(db, RESET_REQUEST["email"], PW, verified_at=requested)
    user.deletion_requested_at = requested
    db.commit()
    assert client.post(SEND, json=RESET_REQUEST).status_code == 200
    assert client.post(VERIFY, json=dict(RESET_REQUEST, code=outbox[-1][2])).status_code == 200
    assert client.post(RESET, json=NEW_PASSWORD).status_code == 204
    db.refresh(user)
    assert user.deletion_requested_at.replace(tzinfo=timezone.utc) == requested


CHANGE_SEND = "/api/auth/email-change/send"
CHANGE_VERIFY = "/api/auth/email-change/verify"
OLD = {"email": "previous@example.org", "password": PW}
NEW = {"email": "replacement@example.org"}


def begin_change(client, verified_register, outbox):
    assert verified_register(client, OLD).status_code == 201
    assert client.post(CHANGE_SEND, json=NEW).status_code == 200
    assert outbox[-1][:2] == (NEW["email"], "change_email")
    assert client.get("/api/auth/me").json()["email"] == OLD["email"]
    return dict(NEW, current_password=PW, code=outbox[-1][2])


def test_change_email_confirmed_once_with_old_address_notice(client, verified_register, outbox):
    body = begin_change(client, verified_register, outbox)
    original = client.get("/api/auth/me").json()
    replay = TestClient(app)
    replay.cookies.update(client.cookies)
    assert client.post(CHANGE_VERIFY, json=body).json() == dict(NEW, email_verified=True)
    assert client.get("/api/auth/me").json() == {**original, **NEW}
    assert outbox[-1] == (OLD["email"], "change_notice", None)
    assert replay.post(CHANGE_VERIFY, json=body).status_code != 200
    assert len(outbox) == 3
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json=OLD).status_code == 401
    assert client.post("/api/auth/login", json=dict(NEW, password=PW)).status_code == 200


def test_email_change_rechecks_password_and_consumes_code(client, verified_register, outbox):
    body = begin_change(client, verified_register, outbox)
    assert client.post(CHANGE_VERIFY, json=dict(body, current_password="wrong")).json()["code"] == "WRONG_PASSWORD"
    assert client.post(CHANGE_VERIFY, json=body).status_code == 400
    assert client.get("/api/auth/me").json()["email"] == OLD["email"]
    assert len(outbox) == 2


# 이메일 변경에서 틀린 것도 비밀번호 변경·탈퇴와 같은 횟수로 센다 (0021 4항)
@pytest.mark.parametrize("before", [0, 3, 4])  # 이메일 변경 전에 비밀번호 변경에서 먼저 틀린 횟수
def test_email_change_shares_password_limit(client, verified_register, outbox, before):
    body = begin_change(client, verified_register, outbox)
    other = TestClient(app)
    assert other.post("/api/auth/login", json=OLD).status_code == 200

    def wrong_password_change():
        data = {"current_password": "wrong", "new_password": "another-test-password"}
        return client.post("/api/auth/password", json=data)

    for _ in range(before):
        assert wrong_password_change().status_code == 403
    results = [client.post(CHANGE_VERIFY, json=dict(body, current_password="wrong"))]
    while results[-1].status_code == 403:
        assert client.get("/api/auth/me").status_code == 200  # 다섯 번째 전까지는 로그인 유지
        results.append(wrong_password_change())
    assert before + len(results) == 5
    assert (results[-1].status_code, results[-1].json()["code"]) == (401, "NOT_AUTHENTICATED")
    assert client.get("/api/auth/me").status_code == 401
    assert other.get("/api/auth/me").json()["email"] == OLD["email"]  # 다른 기기와 주소는 그대로


def test_successful_email_change_resets_password_failures(client, verified_register, outbox):
    body = begin_change(client, verified_register, outbox)
    wrong = {"current_password": "wrong", "new_password": "another-test-password"}
    for _ in range(4):
        assert client.post("/api/auth/password", json=wrong).status_code == 403
    assert client.post(CHANGE_VERIFY, json=body).status_code == 200
    for _ in range(4):  # 성공한 뒤에는 0부터 다시 센다
        assert client.post("/api/auth/password", json=wrong).status_code == 403
    assert client.post("/api/auth/password", json=wrong).status_code == 401


def test_wrong_code_does_not_count_as_wrong_password(client, verified_register, outbox):
    body = begin_change(client, verified_register, outbox)
    wrong = "000001" if body["code"] == "000000" else "000000"
    for _ in range(5):  # 번호가 틀리면 비밀번호를 비교하지 않으므로 세지 않는다
        assert client.post(CHANGE_VERIFY, json=dict(body, code=wrong, current_password="wrong")).status_code == 400
    for _ in range(4):
        assert client.post("/api/auth/password", json={
            "current_password": "wrong", "new_password": "another-test-password"}).status_code == 403
    assert client.get("/api/auth/me").status_code == 200


def test_change_rejects_other_session_and_wrong_purpose(client, verified_register, outbox):
    body = begin_change(client, verified_register, outbox)
    other = TestClient(app)
    other.cookies.update(client.cookies)
    assert other.post("/api/auth/login", json=OLD).status_code == 200
    from prometheus_mind.auth_api import CHALLENGE_COOKIE
    other.cookies.set(CHALLENGE_COOKIE, client.cookies.get(CHALLENGE_COOKIE), path="/api/auth")
    assert other.post(CHANGE_VERIFY, json=body).status_code == 400
    assert client.post(VERIFY, json=dict(NEW, purpose="reset", code=body["code"])).status_code == 400
    assert client.post(CHANGE_VERIFY, json=dict(body, email="third@example.org")).status_code == 400
    assert client.post(CHANGE_VERIFY, json=body).status_code == 200


def test_change_requires_active_session(client, verified_register, outbox):
    assert client.post(CHANGE_SEND, json=NEW).status_code == 401
    body = begin_change(client, verified_register, outbox)
    client.post("/api/auth/logout")
    assert client.post(CHANGE_VERIFY, json=body).status_code == 401
    assert len(outbox) == 2


def test_optional_does_not_allow_unverified_change(client, db, outbox):
    from dataclasses import replace
    app.state.auth_config = replace(app.state.auth_config, policy="optional")
    register_user(db, OLD["email"], PW)
    assert client.post("/api/auth/login", json=OLD).status_code == 200
    assert client.post(CHANGE_SEND, json=NEW).status_code == 403
    assert not outbox


def test_change_duplicate_is_suppressed_and_same_address_rejected(client, db, verified_register, outbox):
    verified_register(client, OLD)
    register_user(db, NEW["email"], PW)
    assert client.post(CHANGE_SEND, json={"email": OLD["email"].upper()}).status_code == 422
    assert client.post(CHANGE_SEND, json=NEW).json() == {"retry_after": 60}
    assert len(outbox) == 1
    assert client.post(CHANGE_VERIFY, json=dict(NEW, current_password=PW, code="111111")).status_code == 400


def test_change_address_taken_after_send_rolls_back(client, db, verified_register, outbox):
    body = begin_change(client, verified_register, outbox)
    register_user(db, NEW["email"], PW)
    assert client.post(CHANGE_VERIFY, json=body).status_code == 403
    assert client.get("/api/auth/me").json()["email"] == OLD["email"]
    assert len(outbox) == 2


def test_change_notice_delivery_failure_keeps_new_address(client, db, verified_register, outbox, monkeypatch):
    from prometheus_mind import mail
    from prometheus_mind.tables import EmailSendLog

    def unavailable(*args):
        raise mail.MailDeliveryError("모의 장애")

    body = begin_change(client, verified_register, outbox)
    monkeypatch.setattr(mail, "send_email_change_notice", unavailable)
    assert client.post(CHANGE_VERIFY, json=body).status_code == 200
    assert client.get("/api/auth/me").json()["email"] == NEW["email"]
    assert db.scalar(select(EmailSendLog.status).where(EmailSendLog.purpose == "change_notice")) == "failed"


def test_change_invalidates_pending_reset_for_old_address(client, db, outbox):
    from prometheus_mind.verification import now_utc
    register_user(db, OLD["email"], PW, verified_at=now_utc())
    assert client.post("/api/auth/login", json=OLD).status_code == 200
    reset = TestClient(app)
    data = {"email": OLD["email"], "purpose": "reset"}
    assert reset.post(SEND, json=data).status_code == 200
    assert reset.post(VERIFY, json=dict(data, code=outbox[-1][2])).status_code == 200
    assert client.post(CHANGE_SEND, json=NEW).status_code == 200
    body = dict(NEW, current_password=PW, code=outbox[-1][2])
    assert client.post(CHANGE_VERIFY, json=body).status_code == 200
    assert reset.post(RESET, json=dict(NEW_PASSWORD, email=OLD["email"])).status_code == 403


def test_email_change_does_not_use_reserved_mail_capacity(client, verified_register, outbox):
    from dataclasses import replace
    config = app.state.auth_config
    app.state.auth_config = replace(config, limits=replace(config.limits, server_day=3, reserved=1))
    assert verified_register(client, OLD).status_code == 201
    assert client.post(CHANGE_SEND, json=NEW).status_code == 429
    app.state.auth_config = config
    assert client.post(CHANGE_SEND, json=NEW).status_code == 200
    body = dict(NEW, current_password=PW, code=outbox[-1][2])
    app.state.auth_config = replace(config, limits=replace(config.limits, server_day=3, reserved=1))
    assert client.post(CHANGE_VERIFY, json=body).status_code == 429
    assert client.get("/api/auth/me").json()["email"] == OLD["email"]
    assert len(outbox) == 2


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


def test_reset_does_not_clear_unrelated_login_cookie(client, db, outbox):
    other = register_user(db, "another@example.org", PW, verified_at=datetime.now(timezone.utc))
    assert client.post("/api/auth/login", json={"email": other.email, "password": PW}).status_code == 200
    original = client.cookies.get(COOKIE_NAME)
    _, data = start_reset(client, db, outbox)
    assert client.post(VERIFY, json=data).status_code == 200
    assert client.post(RESET, json=NEW_PASSWORD).status_code == 204
    assert client.cookies.get(COOKIE_NAME) == original
    assert client.get("/api/auth/me").json()["id"] == other.id


def test_reset_clears_own_login_cookie(client, db, outbox):
    user = register_user(db, RESET_REQUEST["email"], PW, verified_at=datetime.now(timezone.utc))
    assert client.post("/api/auth/login", json={"email": user.email, "password": PW}).status_code == 200
    assert client.post(SEND, json=RESET_REQUEST).status_code == 200
    assert client.post(VERIFY, json=dict(RESET_REQUEST, code=outbox[-1][2])).status_code == 200
    assert client.post(RESET, json=NEW_PASSWORD).status_code == 204
    assert COOKIE_NAME not in client.cookies
    assert client.get("/api/auth/me").status_code == 401


def test_reset_rollback_preserves_password_session_and_grant(client, db, outbox, monkeypatch):
    from prometheus_mind import accounts
    user, data = start_reset(client, db, outbox)
    old_login = {"email": user.email, "password": PW}
    device = TestClient(app)
    assert device.post("/api/auth/login", json=old_login).status_code == 200
    assert client.post(VERIFY, json=data).status_code == 200

    def unavailable(session, user_id):
        raise RuntimeError("임시 권한 정리 실패")

    with monkeypatch.context() as patch:
        patch.setattr(accounts, "revoke_challenges", unavailable)
        with pytest.raises(RuntimeError, match="임시 권한 정리 실패"):
            client.post(RESET, json=NEW_PASSWORD)
    assert device.get("/api/auth/me").json()["id"] == user.id
    assert TestClient(app).post("/api/auth/login", json=old_login).status_code == 200
    assert client.post(RESET, json=NEW_PASSWORD).status_code == 204
    assert device.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("seconds,status", [(599, 204), (600, 403), (601, 403)])
def test_reset_password_step_deadline(client, db, outbox, monkeypatch, seconds, status):
    from prometheus_mind import verification
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(verification, "now_utc", lambda: now)
    user, data = start_reset(client, db, outbox)
    now += timedelta(minutes=4)
    assert client.post(VERIFY, json=data).status_code == 200
    now += timedelta(seconds=seconds)
    assert client.post(RESET, json=NEW_PASSWORD).status_code == status
    password = NEW_PASSWORD["new_password"] if status == 204 else PW
    assert client.post("/api/auth/login", json={"email": user.email, "password": password}).status_code == 200


@pytest.mark.parametrize("policy", ["optional", "required"])
def test_reset_never_sends_to_suspended_or_unverified(client, db, outbox, policy):
    from dataclasses import replace
    app.state.auth_config = replace(app.state.auth_config, policy=policy)
    suspended = register_user(db, "paused@example.org", PW, verified_at=datetime.now(timezone.utc))
    suspended.is_active = False
    db.commit()
    register_user(db, "unconfirmed@example.org", PW)
    for email in [suspended.email, "unconfirmed@example.org", "unknown@example.org"]:
        request = dict(RESET_REQUEST, email=email)
        assert client.post(SEND, json=request).json() == {"retry_after": 60}
        assert client.post(SEND, json=request).status_code == 429
        assert client.post(RESET, json=dict(NEW_PASSWORD, email=email)).status_code == 403
    assert not outbox
    db.refresh(suspended)
    assert not suspended.is_active


def test_change_new_destination_revokes_previous_request(client, verified_register, outbox):
    first = begin_change(client, verified_register, outbox)
    previous = TestClient(app)
    previous.cookies.update(client.cookies)
    target = {"email": "corrected@example.org"}
    assert client.post(CHANGE_SEND, json=target).status_code == 200
    second = dict(target, current_password=PW, code=outbox[-1][2])
    assert previous.post(CHANGE_VERIFY, json=first).status_code == 400
    assert client.get("/api/auth/me").json()["email"] == OLD["email"]
    assert client.post(CHANGE_VERIFY, json=second).status_code == 200
    assert outbox.count((OLD["email"], "change_notice", None)) == 1


def test_change_same_destination_does_not_revoke_other_account(client, db, verified_register, outbox, monkeypatch):
    from prometheus_mind import verification
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(verification, "now_utc", lambda: now)
    first = begin_change(client, verified_register, outbox)
    other = TestClient(app)
    other_account = {"email": "separate@example.org", "password": PW}
    verified_register(other, other_account)
    now += timedelta(seconds=61)
    assert other.post(CHANGE_SEND, json=NEW).status_code == 200
    second = dict(NEW, current_password=PW, code=outbox[-1][2])
    assert client.post(CHANGE_VERIFY, json=first).status_code == 200
    assert other.post(CHANGE_VERIFY, json=second).status_code == 403
    assert other.get("/api/auth/me").json()["email"] == other_account["email"]
    assert outbox[-1] == (OLD["email"], "change_notice", None)


@pytest.mark.parametrize("seconds,status", [(299, 200), (300, 400), (301, 400)])
def test_change_code_boundary(client, verified_register, outbox, monkeypatch, seconds, status):
    from prometheus_mind import verification
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(verification, "now_utc", lambda: now)
    body = begin_change(client, verified_register, outbox)
    now += timedelta(seconds=seconds)
    assert client.post(CHANGE_VERIFY, json=body).status_code == status
    expected = NEW if status == 200 else OLD
    assert client.get("/api/auth/me").json()["email"] == expected["email"]
    assert len(outbox) == (3 if status == 200 else 2)


def test_change_refused_resend_preserves_first_code(client, verified_register, outbox):
    first = begin_change(client, verified_register, outbox)
    assert client.post(CHANGE_SEND, json=NEW).status_code == 429
    assert len(outbox) == 2
    assert client.post(CHANGE_VERIFY, json=first).status_code == 200


def test_change_storage_error_leaves_valid_code_and_no_notice(client, verified_register, outbox, monkeypatch):
    from prometheus_mind import email_change
    body = begin_change(client, verified_register, outbox)

    def unavailable(session, user_id):
        raise RuntimeError("임시 권한 정리 중 저장 장애")

    with monkeypatch.context() as patch:
        patch.setattr(email_change, "revoke_challenges", unavailable)
        with pytest.raises(RuntimeError, match="저장 장애"):
            client.post(CHANGE_VERIFY, json=body)
    assert client.get("/api/auth/me").json()["email"] == OLD["email"]
    assert len(outbox) == 2
    assert client.post(CHANGE_VERIFY, json=body).status_code == 200
    assert outbox.count((OLD["email"], "change_notice", None)) == 1


@pytest.mark.parametrize("condition,expected", [
    ("session_expired", 401), ("suspended", 401), ("deletion", 401), ("unverified", 403),
])
def test_change_rechecks_state_before_saving(client, db, verified_register, outbox, condition, expected):
    from prometheus_mind.tables import User
    body = begin_change(client, verified_register, outbox)
    user = db.scalar(select(User).where(User.email == OLD["email"]))
    if condition == "session_expired":
        session = db.scalar(select(UserSession).where(UserSession.user_id == user.id))
        session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    elif condition == "suspended":
        user.is_active = False
    elif condition == "deletion":
        user.deletion_requested_at = datetime.now(timezone.utc)
    else:
        user.email_verified_at = None
    db.commit()
    assert client.post(CHANGE_VERIFY, json=body).status_code == expected
    db.refresh(user)
    assert user.email == OLD["email"]
    assert len(outbox) == 2


def test_change_resend_revokes_previous_code_for_same_address(client, verified_register, outbox, monkeypatch):
    from prometheus_mind import verification
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(verification, "now_utc", lambda: now)
    first = begin_change(client, verified_register, outbox)
    previous = TestClient(app)
    previous.cookies.update(client.cookies)
    now += timedelta(seconds=60)
    assert client.post(CHANGE_SEND, json=NEW).status_code == 200
    assert previous.post(CHANGE_VERIFY, json=first).json()["code"] == "NEW_VERIFICATION_CODE_REQUIRED"
    second = dict(NEW, current_password=PW, code=outbox[-1][2])
    assert client.post(CHANGE_VERIFY, json=second).status_code == 200
    assert outbox.count((OLD["email"], "change_notice", None)) == 1


PROFILE_ACCOUNT = {"email": "profile@example.org", "password": PW}


def test_patch_me_only_changes_current_users_display_name(client, verified_register):
    original = verified_register(client, dict(PROFILE_ACCOUNT, display_name="처음")).json()
    other = TestClient(app)
    other_user = verified_register(other, {"email": "other@example.org", "password": PW, "display_name": "동료"}).json()
    expected = dict(original, display_name="가" * 50)
    session = client.cookies.get(COOKIE_NAME)
    result = client.patch("/api/auth/me", json={"display_name": "  " + "가" * 50 + "  "})
    assert result.status_code == 200
    assert result.json() == expected
    assert client.cookies.get(COOKIE_NAME) == session
    assert client.get("/api/auth/me").json() == expected
    assert other.get("/api/auth/me").json() == other_user
    assert client.post("/api/auth/logout").status_code == 204
    assert client.post("/api/auth/login", json=PROFILE_ACCOUNT).status_code == 200
    assert client.get("/api/auth/me").json() == expected


@pytest.mark.parametrize("value", [None, "", "  "])
def test_patch_me_can_clear_display_name(client, verified_register, value):
    original = verified_register(client, dict(PROFILE_ACCOUNT, display_name="처음")).json()
    response = client.patch("/api/auth/me", json={"display_name": value})
    assert response.status_code == 200
    assert response.json() == dict(original, display_name=None)
    assert client.get("/api/auth/me").json() == response.json()


@pytest.mark.parametrize("body", [
    {}, {"display_name": "가" * 51}, {"display_name": 123}, {"display_name": True},
    {"display_name": "수정", "id": "다른 계정"}, {"display_name": "수정", "role": "admin"},
    {"display_name": "수정", "email": "other@example.org"},
    {"display_name": "수정", "email_verified": False},
])
def test_patch_me_rejects_invalid_fields_without_changes(client, verified_register, body):
    original = verified_register(client, dict(PROFILE_ACCOUNT, display_name="처음")).json()
    assert client.patch("/api/auth/me", json=body).status_code == 422
    assert client.get("/api/auth/me").json() == original


def test_patch_me_requires_a_live_session(client, verified_register):
    body = {"display_name": "수정"}
    assert client.patch("/api/auth/me", json=body).status_code == 401
    original = verified_register(client, dict(PROFILE_ACCOUNT, display_name="처음")).json()
    stale = TestClient(app)
    stale.cookies.update(client.cookies)
    assert client.post("/api/auth/logout").status_code == 204
    result = stale.patch("/api/auth/me", json=body)
    assert result.status_code == 401
    assert result.json()["code"] == "NOT_AUTHENTICATED"
    assert client.post("/api/auth/login", json=PROFILE_ACCOUNT).status_code == 200
    assert client.get("/api/auth/me").json() == original


# ---- 가입할 때 나이 확인과 처리방침 동의 (0026) ----
@pytest.mark.parametrize("extra, code", [
    ({}, "GUARDIAN_CONSENT_REQUIRED"),
    ({"age_14_or_older": False, "policy_agreed": True}, "GUARDIAN_CONSENT_REQUIRED"),
    ({"age_14_or_older": True}, "POLICY_AGREEMENT_REQUIRED"),
    ({"age_14_or_older": True, "policy_agreed": False}, "POLICY_AGREEMENT_REQUIRED"),
])
def test_production_signup_needs_age_and_agreement(client, verified_register, db, extra, code):
    account = {"email": "a@example.com", "password": PW}
    app.state.auth_config = replace(app.state.auth_config, environment="production")
    client.base_url = "https://testserver"  # 운영 환경의 쿠키는 HTTPS로만 오간다
    refused = verified_register(client, account | extra)
    assert (refused.status_code, refused.json()["code"]) == (403, code)
    assert db.scalar(select(User)) is None
    # 인증을 다시 하지 않고 고쳐서 바로 가입할 수 있다
    agreed = client.post("/api/auth/register", json=account | {"age_14_or_older": True, "policy_agreed": True})
    assert agreed.status_code == 201
    user = db.scalar(select(User))
    assert user.policy_agreed_at is not None and user.policy_version


def test_development_signup_may_omit_but_not_refuse(client, verified_register, db):
    account = {"email": "a@example.com", "password": PW}
    assert verified_register(client, account | {"age_14_or_older": False}).status_code == 403
    assert client.post("/api/auth/register", json=account).status_code == 201
    assert db.scalar(select(User)).policy_agreed_at is None  # 동의하지 않은 것을 동의했다고 적지 않는다
