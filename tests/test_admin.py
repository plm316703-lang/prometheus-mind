# 좁은 관리자 + 감사 로그 테스트 (DB 8단계, AI 작성: Claude)

from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from prometheus_mind.api import app
from prometheus_mind.db import make_engine, get_db
from prometheus_mind.tables import User, AuditLog
from prometheus_mind.accounts import register_user
from prometheus_mind import admin, maintenance

ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"
PW = "correct-horse-1"


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'admin.db'}"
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


def _make_admin(engine, email):
    assert maintenance.main(["make-admin", email, "테스트용 관리자 지정"], engine=engine) == 0


def _logs(db):
    return db.scalars(select(AuditLog).order_by(AuditLog.created_at)).all()


# ---------------- 서버 명령으로 관리자 지정 ----------------

def test_new_user_is_not_admin(db):
    assert register_user(db, "a@example.com", PW).role == "user"


def test_make_admin_by_cli_is_logged(engine, db):
    register_user(db, "boss@example.com", PW)
    _make_admin(engine, "Boss@Example.com")  # 대소문자 달라도 같은 사람
    db.expire_all()  # 다른 세션이 바꾼 값을 다시 읽게
    assert db.scalar(select(User.role).where(User.email == "boss@example.com")) == "admin"
    log = _logs(db)[-1]
    assert (log.actor_kind, log.action, log.reason) == ("cli", "role.admin.grant", "테스트용 관리자 지정")


def test_cli_needs_reason_and_existing_email(engine, db):
    register_user(db, "a@example.com", PW)
    assert maintenance.main(["make-admin", "a@example.com", "   "], engine=engine) == 1  # 이유 없음
    assert maintenance.main(["make-admin", "nobody@example.com", "이유"], engine=engine) == 1
    assert maintenance.main(["make-admin", "a@example.com"], engine=engine) == 2  # 사용법 틀림


# ---------------- 관리자 규칙 ----------------

def test_suspend_logs_out_target_and_is_logged(engine, db):
    boss = register_user(db, "boss@example.com", PW)
    target = register_user(db, "spam@example.com", PW)
    _make_admin(engine, "boss@example.com")
    db.refresh(boss)
    admin.suspend_user(db, boss, target.id, "스팸 게시")
    db.refresh(target)
    assert target.is_active is False
    log = _logs(db)[-1]
    assert (log.actor_user_id, log.action, log.target_user_id, log.reason) == (boss.id, "user.suspend", target.id, "스팸 게시")


def test_admin_cannot_target_self_or_other_admin(engine, db):
    boss = register_user(db, "boss@example.com", PW)
    other = register_user(db, "other@example.com", PW)
    _make_admin(engine, "boss@example.com")
    _make_admin(engine, "other@example.com")
    db.refresh(boss)
    with pytest.raises(admin.ForbiddenTargetError):
        admin.suspend_user(db, boss, boss.id, "이유")
    with pytest.raises(admin.ForbiddenTargetError):
        admin.suspend_user(db, boss, other.id, "이유")


def test_suspend_needs_reason(engine, db):
    boss = register_user(db, "boss@example.com", PW)
    target = register_user(db, "t@example.com", PW)
    _make_admin(engine, "boss@example.com")
    db.refresh(boss)
    for bad in ("", "   ", "x" * 501):
        with pytest.raises(admin.ReasonRequiredError):
            admin.suspend_user(db, boss, target.id, bad)


def test_admin_module_has_no_dangerous_powers():
    # 0019 4항: "만들어 놓고 막기"가 아니라 "처음부터 없기". 이런 이름의 함수가 생기면 여기서 걸린다
    names = {n for n in dir(admin) if not n.startswith("_")}
    for forbidden in ("read_records", "change_user_password", "set_password", "make_admin", "delete_audit_log", "update_audit_log"):
        assert forbidden not in names


# ---------------- API ----------------

def _login(client, email):
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"email": email, "password": PW}).status_code == 200


def test_api_admin_needs_login_and_admin_role(client, verified_register):
    assert client.get("/api/admin/users").status_code == 401        # 로그인 안 함
    verified_register(client, {"email": "a@example.com", "password": PW})
    assert client.get("/api/admin/users").status_code == 403        # 로그인했지만 관리자 아님
    assert client.get("/api/admin/audit-logs").status_code == 403


def test_api_admin_suspend_flow(client, verified_register, engine):
    verified_register(client, {"email": "boss@example.com", "password": PW})
    target_client = TestClient(app)
    target_id = verified_register(target_client, {"email": "t@example.com", "password": PW}).json()["id"]
    _make_admin(engine, "boss@example.com")
    _login(client, "boss@example.com")

    users = client.get("/api/admin/users").json()
    assert {u["email"] for u in users} == {"boss@example.com", "t@example.com"}
    assert all("password" not in str(u).lower() for u in users)  # 해시 없음

    res = client.post(f"/api/admin/users/{target_id}/suspend", json={"reason": "스팸"})
    assert res.status_code == 200 and res.json()["is_active"] is False
    assert target_client.get("/api/auth/me").status_code == 401  # 정지된 사람은 바로 로그아웃
    assert target_client.post("/api/auth/login", json={"email": "t@example.com", "password": PW}).status_code == 401

    assert client.post(f"/api/admin/users/{target_id}/unsuspend", json={"reason": "오해였음"}).json()["is_active"] is True
    actions = [log["action"] for log in client.get("/api/admin/audit-logs").json()]
    assert actions[:3] == ["user.unsuspend", "user.suspend", "user.list"]  # 최근 것부터


@pytest.mark.parametrize("body, status", [
    ({"reason": ""}, 422),
    ({}, 422),
    ({"reason": "이유", "role": "admin"}, 422),  # 정해 두지 않은 칸
])
def test_api_suspend_bad_body(client, verified_register, engine, body, status):
    verified_register(client, {"email": "boss@example.com", "password": PW})
    target_id = verified_register(TestClient(app), {"email": "t@example.com", "password": PW}).json()["id"]
    _make_admin(engine, "boss@example.com")
    _login(client, "boss@example.com")
    assert client.post(f"/api/admin/users/{target_id}/suspend", json=body).status_code == status


def test_api_suspend_unknown_user_is_404(client, verified_register, engine):
    verified_register(client, {"email": "boss@example.com", "password": PW})
    _make_admin(engine, "boss@example.com")
    _login(client, "boss@example.com")
    assert client.post("/api/admin/users/00000000-0000-0000-0000-000000000000/suspend", json={"reason": "x"}).status_code == 404


def test_no_api_route_can_grant_admin():
    # 관리자를 만드는 주소가 API에 없어야 한다 (서버 명령으로만)
    paths = set(app.openapi()["paths"])  # 서버가 공개하는 모든 주소 목록 (/docs 화면이 쓰는 것과 같다)
    assert "/api/admin/users" in paths  # 목록을 제대로 읽었는지 먼저 확인
    assert not any("role" in p or "make-admin" in p or "promote" in p for p in paths)
