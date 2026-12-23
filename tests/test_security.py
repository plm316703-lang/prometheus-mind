# 외부 공개 전 보호 장치의 거부 테스트 (0025, AI 작성: Claude)
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from prometheus_mind import auth_api
from prometheus_mind.accounts import purge_deleted_users
from prometheus_mind.api import app
from prometheus_mind.auth_config import load_auth_config
from prometheus_mind.maintenance import delete_expired
from prometheus_mind.security import MAX_BODY, RateLimit
from prometheus_mind.tables import (
    AuthChallenge, EmailSendLog, EmailVerificationCode, EmailVerificationFailure, LoginFailure, User, UserSession,
)

NOW = datetime.now(timezone.utc)
PRODUCTION = {"PROMETHEUS_ENV": "production", "PROMETHEUS_COOKIE_SECURE": "1", "PROMETHEUS_VERIFICATION_KEY": "k",
              "PROMETHEUS_GMAIL_ADDRESS": "a@example.com", "PROMETHEUS_GMAIL_APP_PASSWORD": "p"}


@pytest.fixture
def client(sign_in):
    client = TestClient(app)
    client.user_id = sign_in(client)
    return client


@pytest.mark.parametrize("env, status", [(PRODUCTION, 404), ({"PROMETHEUS_ENV": "development"}, 200)])
def test_docs_are_hidden_only_in_production(monkeypatch, env, status):
    monkeypatch.setattr(app.state, "auth_config", load_auth_config(env), raising=False)
    client = TestClient(app)
    assert {client.get(path).status_code for path in ("/docs", "/redoc", "/openapi.json")} == {status}
    assert client.get("/api/health").status_code == 200


def test_too_large_request_is_refused_even_without_declared_size(client):
    def pieces():  # 크기를 미리 알리지 않고 나누어 보낸다
        for _ in range(MAX_BODY // 65536 + 1):
            yield b"x" * 65536
    for content in (b"x" * (MAX_BODY + 1), pieces()):
        response = client.post("/api/attempts", content=content)
        assert (response.status_code, response.json()["code"]) == (413, "REQUEST_TOO_LARGE")
    assert client.post("/api/attempts", content=b"x" * MAX_BODY).status_code == 422  # 한도까지는 원래 검사로 간다


def test_responses_are_not_stored_by_browser(client):
    for response in (client.get("/api/records"), TestClient(app).get("/api/records")):  # 성공과 401 모두
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"


def test_rate_limit_counts_each_key_and_recovers():
    limit = RateLimit(2, 10)
    assert [limit.allow("a", now) for now in (0, 1, 9)] == [True, True, False]
    assert limit.allow("b", 9)      # 다른 계정은 영향을 받지 않는다
    assert limit.allow("a", 10)     # 첫 요청에서 10초가 지나 한 번 더 할 수 있다
    assert not limit.allow("a", 10.5)


@pytest.mark.parametrize("name, path", [
    ("SAVE_LIMIT", "/api/records"), ("SAVE_LIMIT", "/api/attempts"),
    ("SAVE_LIMIT", "/api/records/00000000-0000-4000-8000-000000000000/reviews"),
    ("TUTOR_LIMIT", "/api/tutor"), ("TUTOR_LIMIT", "/api/tutor/passages"),
])
def test_one_account_cannot_flood(client, sign_in, monkeypatch, name, path):
    monkeypatch.setattr(auth_api, name, RateLimit(1, 60))
    assert client.post(path, json={}).status_code == 422  # 첫 요청은 원래 검사까지 간다
    response = client.post(path, json={})
    assert (response.status_code, response.json()["code"]) == (429, "RATE_LIMITED")
    assert client.get("/api/records").status_code == 200  # 읽기는 막지 않는다
    other = TestClient(app)
    sign_in(other, "other@example.com")
    assert other.post(path, json={}).status_code == 422


def test_database_error_does_not_log_saved_values(account_db):
    with account_db.connect() as conn, pytest.raises(SQLAlchemyError) as error:
        conn.execute(text("INSERT INTO no_such_table VALUES (:value)"), {"value": "비밀 내용"})
    assert "비밀 내용" not in str(error.value)


def _old_rows(db, user_id, email, when):
    grant = AuthChallenge(token_hash=email, user_id=user_id, email=email, purpose="login", step="code", expires_at=when)
    db.add(grant)
    db.flush()
    db.add_all([
        EmailVerificationCode(challenge_id=grant.id, email=email, purpose="login", code_hash="h", expires_at=when),
        EmailVerificationFailure(email=email, purpose="login", failed_attempts=1, first_failed_at=when, last_failed_at=when),
        LoginFailure(email=email, fail_count=1, first_failed_at=when),
        EmailSendLog(email=email, purpose="login", ip_address="192.0.2.1", delivery_method="gmail", status="sent", created_at=when),
        UserSession(id=email, user_id=user_id, created_at=when, expires_at=when),
    ])
    db.commit()


def test_expired_rows_are_deleted_but_active_limits_stay(client, account_db):
    with Session(account_db) as db:
        _old_rows(db, client.user_id, "old@example.com", NOW - timedelta(days=31))
        _old_rows(db, client.user_id, "new@example.com", NOW + timedelta(minutes=5))
        assert delete_expired(db, NOW) == 6
        for table in (AuthChallenge, EmailVerificationCode, EmailVerificationFailure, LoginFailure, EmailSendLog):
            assert [row.email for row in db.query(table)] == ["new@example.com"]
    assert client.get("/api/records").status_code == 200  # 지금 로그인은 유지된다


def test_purge_leaves_no_email_of_departed_account(client, account_db):
    with Session(account_db) as db:
        user = db.get(User, client.user_id)
        user.deletion_requested_at = NOW - timedelta(days=8)
        for email in (user.email, "other@example.com"):
            db.add(EmailSendLog(email=email, purpose="login", ip_address="192.0.2.1", delivery_method="gmail", status="sent"))
            db.add(EmailVerificationFailure(email=email, purpose="login", failed_attempts=1, first_failed_at=NOW, last_failed_at=NOW))
        db.commit()
        assert purge_deleted_users(db) == 1
        for table in (EmailSendLog, EmailVerificationFailure):
            assert [row.email for row in db.query(table)] == ["other@example.com"]
