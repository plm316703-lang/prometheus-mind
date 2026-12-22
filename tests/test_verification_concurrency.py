"""동일한 임시 쿠키로 두 요청이 도착하는 경우를 독립적인 DB 연결로 확인한다."""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from prometheus_mind.api import app
from prometheus_mind.db import get_db, make_engine
from prometheus_mind.tables import EmailVerificationCode, EmailVerificationFailure


@pytest.fixture(params=["sqlite", "mysql"] if os.getenv("PROMETHEUS_TEST_MYSQL_URL") else ["sqlite"])
def engine(request, tmp_path):
    url = f"sqlite:///{tmp_path / 'concurrency.db'}"
    if request.param == "mysql":
        url = os.environ["PROMETHEUS_TEST_MYSQL_URL"]
        assert make_url(url).database == "prometheus_test"
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    config.attributes["database_url"] = url
    command.upgrade(config, "head")
    engine = make_engine(url)

    def connection():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = connection
    try:
        yield engine
    finally:
        app.dependency_overrides.pop(get_db)
        engine.dispose()


def simultaneous(path, body, cookies, count=2):
    ready = Barrier(count)

    def post():
        client = TestClient(app)
        client.cookies.update(cookies)
        ready.wait(timeout=10)
        return client.post("/api/auth/" + path, json=body).status_code

    with ThreadPoolExecutor(max_workers=count) as pool:
        results = [pool.submit(post) for _ in range(count)]
        return sorted(result.result() for result in results)


def test_single_delivery(engine, outbox):
    body = {"email": f"{uuid4()}@example.org", "purpose": "register"}
    assert simultaneous("verification/send", body, {}) == [200, 429]
    assert len(outbox) == 1


def test_no_lost_attempt_or_duplicate_success(engine, outbox):
    client = TestClient(app)
    body = {"email": f"{uuid4()}@example.org", "purpose": "register"}
    assert client.post("/api/auth/verification/send", json=body).status_code == 200
    code = outbox[-1][2]
    wrong = "000001" if code == "000000" else "000000"
    assert simultaneous("verification/verify", dict(body, code=wrong), client.cookies) == [400, 400]
    with Session(engine) as db:
        for model in (EmailVerificationFailure, EmailVerificationCode):
            assert db.scalar(select(model.failed_attempts).where(model.email == body["email"])) == 2
    assert simultaneous("verification/verify", dict(body, code=code), client.cookies) == [200, 400]


def test_one_reset_only_and_no_session_from_previous_password(engine, outbox):
    from prometheus_mind.accounts import register_user
    from prometheus_mind.verification import now_utc

    email = f"{uuid4()}@example.org"
    with Session(engine) as db:
        register_user(db, email, "old-test-password", verified_at=now_utc())
    client = TestClient(app)
    body = {"email": email, "purpose": "reset"}
    assert client.post("/api/auth/verification/send", json=body).status_code == 200
    body["code"] = outbox[-1][2]
    assert client.post("/api/auth/verification/verify", json=body).status_code == 200
    new = {"email": email, "new_password": "new-test-password"}
    assert simultaneous("password/reset", new, client.cookies) == [204, 403]
    old = {"email": email, "password": "old-test-password"}
    assert client.post("/api/auth/login", json=old).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_recovery_confirmation_is_single_use(engine, outbox):
    from prometheus_mind.accounts import register_user, request_deletion
    from prometheus_mind.verification import now_utc

    email = f"{uuid4()}@example.org"
    password = "recovery-test-password"
    with Session(engine) as db:
        user = register_user(db, email, password, verified_at=now_utc())
        request_deletion(db, user, password)
    client = TestClient(app)
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.json()["code"] == "ACCOUNT_RECOVERY_REQUIRED"
    assert simultaneous("recovery", {"email": email, "confirm": True}, client.cookies) == [200, 403]


def test_email_change_double_submit_sends_one_notice(engine, outbox, verified_register):
    client = TestClient(app)
    old = f"{uuid4()}@example.org"
    new = f"{uuid4()}@example.org"
    password = "email-change-test-password"
    assert verified_register(client, {"email": old, "password": password}).status_code == 201
    assert client.post("/api/auth/email-change/send", json={"email": new}).status_code == 200
    body = {"email": new, "current_password": password, "code": outbox[-1][2]}
    assert simultaneous("email-change/verify", body, client.cookies) == [200, 422]
    assert client.get("/api/auth/me").json()["email"] == new
    assert outbox.count((old, "change_notice", None)) == 1


def test_signup_grant_creates_one_session(engine, outbox):
    from prometheus_mind.tables import User, UserSession

    client = TestClient(app)
    email = f"{uuid4()}@example.org"
    body = {"email": email, "purpose": "register"}
    assert client.post("/api/auth/verification/send", json=body).status_code == 200
    assert client.post("/api/auth/verification/verify", json=dict(body, code=outbox[-1][2])).status_code == 200
    account = {"email": email, "password": "signup-test-password"}
    assert simultaneous("register", account, client.cookies) == [201, 403]
    assert client.post("/api/auth/register", json=account).status_code == 403
    with Session(engine) as db:
        user_id = db.scalars(select(User.id).where(User.email == email)).one()
        assert db.scalars(select(UserSession.id).where(UserSession.user_id == user_id)).one()


def test_two_deletion_requests_share_deadline(engine):
    from datetime import datetime, timedelta, timezone
    from prometheus_mind.accounts import register_user, request_deletion, DELETION_GRACE
    from prometheus_mind.tables import User

    password = "deletion-test-password"
    with Session(engine) as db:
        user_id = register_user(db, f"{uuid4()}@example.org", password).id
    ready = Barrier(2)
    start = datetime.now(timezone.utc).replace(microsecond=0)

    def submit(when):
        with Session(engine) as db:
            user = db.get(User, user_id)
            ready.wait(timeout=10)
            return request_deletion(db, user, password, now=when)

    with ThreadPoolExecutor(max_workers=2) as pool:
        times = [start, start + timedelta(seconds=1)]
        deadlines = list(pool.map(submit, times))
    assert deadlines[0] == deadlines[1]
    assert deadlines[0] in [time + DELETION_GRACE for time in times]


def test_simultaneous_wrong_passwords_cannot_exceed_limit(engine, verified_register):
    if engine.dialect.name == "sqlite":
        pytest.skip("SQLite는 줄 잠금(FOR UPDATE)이 없어 MySQL에서만 확인한다")
    client = TestClient(app)
    account = {"email": f"{uuid4()}@example.org", "password": "right-password-1"}
    assert verified_register(client, account).status_code == 201
    body = {"current_password": "wrong-password", "new_password": "other-password-2"}
    # 열 번이 한꺼번에 와도 비밀번호를 비교하는 것은 다섯 번뿐이다: 403 네 번, 그 뒤는 모두 로그아웃
    assert simultaneous("password", body, client.cookies, count=10) == [401] * 6 + [403] * 4


def test_email_change_and_password_change_share_one_locked_count(engine, verified_register, outbox):
    if engine.dialect.name == "sqlite":
        pytest.skip("SQLite는 줄 잠금(FOR UPDATE)이 없어 MySQL에서만 확인한다")
    client = TestClient(app)
    account = {"email": f"{uuid4()}@example.org", "password": "right-password-1"}
    assert verified_register(client, account).status_code == 201
    new = f"{uuid4()}@example.org"
    assert client.post("/api/auth/email-change/send", json={"email": new}).status_code == 200
    change = ("password", {"current_password": "wrong-password", "new_password": "other-password-2"})
    email = ("email-change/verify", {"email": new, "code": outbox[-1][2], "current_password": "wrong-password"})
    ready = Barrier(6)

    def post(request):
        device = TestClient(app)
        device.cookies.update(client.cookies)
        ready.wait(timeout=10)
        return device.post("/api/auth/" + request[0], json=request[1]).status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = sorted(pool.map(post, [email] + [change] * 5))
    assert results == [401, 401, 403, 403, 403, 403]  # 어느 순서로 와도 합쳐서 네 번까지만 403
