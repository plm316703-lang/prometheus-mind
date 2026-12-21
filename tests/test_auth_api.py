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
def client(engine):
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

def test_register_sets_cookie_and_me_works(client):
    res = client.post("/api/auth/register", json={"email": "Min@Example.com", "password": PW, "display_name": "민혁"})
    assert res.status_code == 201
    assert res.json()["email"] == "min@example.com"
    assert "password" not in str(res.json()).lower()       # 응답에 비밀번호·해시 관련 값이 없다
    cookie = res.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    me = client.get("/api/auth/me")                          # 쿠키를 들고 다시 요청
    assert me.status_code == 200
    assert me.json()["display_name"] == "민혁"


def test_register_duplicate_email_is_409(client):
    client.post("/api/auth/register", json={"email": "a@example.com", "password": PW})
    res = client.post("/api/auth/register", json={"email": "A@example.com", "password": PW})
    assert res.status_code == 409


@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "password": PW},
    {"email": "a@example.com", "password": "short"},
    {"email": "a@example.com", "password": PW, "display_name": "가" * 51},
    {"email": "a@example.com"},                                 # 비밀번호 칸 없음
    {"email": "a@example.com", "password": PW, "role": "admin"},  # 정해 두지 않은 칸 → 거부 (스스로 관리자가 되는 시도 등)
    {"email": "a@example.com", "password": 12345678},            # 숫자 → strict라서 거부
])
def test_register_bad_input_is_422(client, body):
    assert client.post("/api/auth/register", json=body).status_code == 422


def test_login_wrong_password_and_unknown_email_look_the_same(client):
    client.post("/api/auth/register", json={"email": "a@example.com", "password": PW})
    client.cookies.clear()  # 가입 때 받은 쿠키를 버리고 "로그인 안 한 상태"로
    wrong_pw = client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-password"})
    no_user = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": PW})
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json()  # 같은 문구 → 어느 쪽이 틀렸는지 알 수 없다


def test_login_then_logout(client):
    client.post("/api/auth/register", json={"email": "a@example.com", "password": PW})
    client.cookies.clear()
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": PW}).status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_logout_removes_session_row_so_old_cookie_fails(client, engine):
    # 로그아웃 뒤 누군가 예전 쿠키 값을 복사해 뒀다가 써도 통하지 않아야 한다 (장부에서 지웠으니까)
    client.post("/api/auth/register", json={"email": "a@example.com", "password": PW})
    old_token = client.cookies.get(COOKIE_NAME)
    client.post("/api/auth/logout")
    client.cookies.set(COOKIE_NAME, old_token)
    assert client.get("/api/auth/me").status_code == 401
    with Session(engine) as s:
        assert _session_rows(s) == 0


def test_logout_without_login_is_fine(client):
    assert client.post("/api/auth/logout").status_code == 204
