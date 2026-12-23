# 로그인한 기기 목록·기기 로그아웃·내 데이터 내보내기 테스트 (DB 8단계, AI 작성: Claude)

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from prometheus_mind.api import app
from prometheus_mind.db import make_engine, get_db
from prometheus_mind.accounts import register_user
from prometheus_mind.auth_api import COOKIE_NAME
from prometheus_mind.auth_sessions import create_session, user_for_token, list_sessions, revoke_session, LAST_SEEN_STEP

ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"
PW = "correct-horse-1"
T0 = datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc)
CHROME = "Mozilla/5.0 (Windows NT 10.0) Chrome/150"
SAFARI = "Mozilla/5.0 (Macintosh) Safari/20"


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'dev.db'}"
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
    yield TestClient(app, headers={"User-Agent": CHROME})  # 이 클라이언트는 "Windows의 Chrome"인 척한다
    app.dependency_overrides.clear()


# ---------------- 세션 로직 ----------------

def test_session_keeps_user_agent_and_public_id(db):
    user = register_user(db, "a@example.com", PW)
    create_session(db, user, user_agent=CHROME)
    row = list_sessions(db, user.id)[0]
    assert row.user_agent == CHROME
    assert len(row.public_id) == 36 and row.public_id != row.id  # 화면용 번호는 토큰 해시와 다르다


def test_long_user_agent_is_cut(db):
    user = register_user(db, "a@example.com", PW)
    create_session(db, user, user_agent="x" * 1000)
    assert len(list_sessions(db, user.id)[0].user_agent) == 255


def test_last_seen_updates_only_every_five_minutes(db):
    user = register_user(db, "a@example.com", PW)
    token = create_session(db, user, now=T0)
    user_for_token(db, token, now=T0 + timedelta(minutes=1))
    assert list_sessions(db, user.id, now=T0)[0].last_seen_at.replace(tzinfo=timezone.utc) == T0  # 1분 뒤엔 그대로
    user_for_token(db, token, now=T0 + LAST_SEEN_STEP)
    assert list_sessions(db, user.id, now=T0)[0].last_seen_at.replace(tzinfo=timezone.utc) == T0 + LAST_SEEN_STEP


def test_list_sessions_hides_expired_and_sorts_recent_first(db):
    user = register_user(db, "a@example.com", PW)
    create_session(db, user, now=T0 - timedelta(days=30), user_agent="old")  # 이미 만료
    create_session(db, user, now=T0 - timedelta(days=2), user_agent="older")
    create_session(db, user, now=T0 - timedelta(hours=1), user_agent="newer")
    assert [r.user_agent for r in list_sessions(db, user.id, now=T0)] == ["newer", "older"]


def test_revoke_session_cannot_touch_other_users_device(db):
    a = register_user(db, "a@example.com", PW)
    b = register_user(db, "b@example.com", PW)
    b_token = create_session(db, b)
    b_public = list_sessions(db, b.id)[0].public_id
    assert revoke_session(db, a.id, b_public) is False  # a가 b의 기기 번호를 보내도
    assert user_for_token(db, b_token) is not None       # b는 그대로 로그인
    assert revoke_session(db, b.id, b_public) is True


# ---------------- API: 기기 목록 ----------------

def test_api_sessions_lists_devices_and_marks_current(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW})
    mac = TestClient(app, headers={"User-Agent": SAFARI})
    mac.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    devices = client.get("/api/auth/sessions").json()
    assert {d["user_agent"] for d in devices} == {CHROME, SAFARI}
    current = [d for d in devices if d["current"]]
    assert len(current) == 1 and current[0]["user_agent"] == CHROME
    assert all("token" not in json.dumps(d) for d in devices)


def test_api_revoke_other_device(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW})
    mac = TestClient(app, headers={"User-Agent": SAFARI})
    mac.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    mac_id = next(d["id"] for d in client.get("/api/auth/sessions").json() if not d["current"])
    assert client.delete(f"/api/auth/sessions/{mac_id}").status_code == 204
    assert mac.get("/api/auth/me").status_code == 401        # Mac은 로그아웃됨
    assert client.get("/api/auth/me").status_code == 200     # 지금 기기는 그대로
    assert client.delete(f"/api/auth/sessions/{mac_id}").status_code == 404  # 이미 지운 번호


def test_api_revoke_all_logs_out_every_device_of_mine_only(client, verified_register):
    phone, stranger = TestClient(app), TestClient(app)
    verified_register(client, {"email": "a@example.com", "password": PW})
    verified_register(stranger, {"email": "b@example.com", "password": PW})
    assert phone.post("/api/auth/login", json={"email": "a@example.com", "password": PW}).status_code == 200
    response = client.delete("/api/auth/sessions")
    assert (response.status_code, response.content) == (204, b"")
    assert COOKIE_NAME not in client.cookies                      # 이 기기의 쿠키도 지워진다
    assert client.get("/api/auth/me").status_code == 401
    assert phone.get("/api/auth/me").status_code == 401           # 쿠키가 남은 다른 기기도 막힌다
    assert stranger.get("/api/auth/me").status_code == 200        # 다른 회원은 그대로


def test_api_logged_out_device_cannot_revoke_all(client, verified_register):
    phone = TestClient(app)
    account = {"email": "a@example.com", "password": PW}
    verified_register(client, account)
    phone.post("/api/auth/login", json=account)
    assert client.delete("/api/auth/sessions").status_code == 204
    client.post("/api/auth/login", json=account)                    # 컴퓨터만 다시 로그인했다
    assert COOKIE_NAME in phone.cookies                             # 휴대폰에는 예전 쿠키가 남아 있다
    assert phone.delete("/api/auth/sessions").status_code == 401    # 예전 쿠키로는 거부된다
    assert client.get("/api/auth/me").status_code == 200            # 새로 로그인한 컴퓨터는 영향이 없다


def test_api_revoke_all_needs_login(client):
    response = client.delete("/api/auth/sessions")
    assert (response.status_code, response.json()["code"]) == (401, "NOT_AUTHENTICATED")


def test_api_revoke_rejects_strange_id(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW})
    assert client.delete("/api/auth/sessions/not-a-uuid").status_code == 422


def test_api_sessions_need_login(client):
    assert client.get("/api/auth/sessions").status_code == 401


# ---------------- API: 내보내기 ----------------

def test_api_export_downloads_my_data_without_secrets(client, verified_register):
    verified_register(client, {"email": "a@example.com", "password": PW, "display_name": "민혁"})
    res = client.get("/api/auth/export")
    assert res.status_code == 200
    assert res.headers["content-disposition"].startswith("attachment;")  # 파일로 내려받기
    data = res.json()
    assert data["format"] == "prometheus-export" and data["format_version"] == 2
    assert data["account"]["email"] == "a@example.com"
    assert data["account"]["display_name"] == "민혁"
    assert data["login_methods"] == [{"provider": "password", "created_at": data["login_methods"][0]["created_at"]}]
    assert len(data["devices"]) == 1
    text = res.text
    assert "argon2" not in text                       # 비밀번호 해시 없음
    assert PW not in text                             # 비밀번호 원문 없음
    assert client.cookies.get("prometheus_session") not in text  # 세션 토큰 없음


def test_api_export_needs_login(client):
    assert client.get("/api/auth/export").status_code == 401
