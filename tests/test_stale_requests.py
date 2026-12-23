# 화면이 알고 있던 계정·기록과 서버의 지금 상태가 다를 때 (0025, AI 작성: Claude)
# Codex의 독립 검증에서 찾은 문제 세 가지를 다시 나지 않게 막는다
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from prometheus_mind import auth_api
from prometheus_mind.accounts import purge_deleted_users, revoke_challenges
from prometheus_mind.api import app
from prometheus_mind.security import RateLimit
from prometheus_mind.tables import AuthChallenge, EmailVerificationCode, User

NOW = datetime.now(timezone.utc)
RECORD = {
    "topic": "파이썬 변수", "source_note": "", "questions": [{"question": "변수란?", "answer": "이름표", "feedback": ""}],
    "exercise": {"task": "x 출력", "expected": "1", "result": "pass", "note": ""},
}
ATTEMPT = {"id": str(uuid4())}


@pytest.fixture
def browser(sign_in):
    client = TestClient(app)
    client.a = sign_in(client, "a@example.com")
    return client


# ---- 1. 화면은 A인데 쿠키가 B로 바뀐 직후의 요청 ----

@pytest.mark.parametrize("method, path, body", [
    ("POST", "/api/records", RECORD), ("POST", "/api/attempts", ATTEMPT), ("GET", "/api/records", None),
    ("GET", "/api/attempts", None), ("GET", "/api/reviews/today", None),
    ("POST", f"/api/records/{uuid4()}/reviews", {"day": 1, "result": "pass"}),
    ("POST", "/api/tutor", {}), ("POST", "/api/tutor/passages", {}),
])
def test_request_for_previous_account_is_refused(browser, sign_in, method, path, body):
    b = sign_in(browser, "b@example.com")  # 같은 브라우저의 쿠키가 B로 바뀐다
    response = browser.request(method, path, json=body, headers={"X-Prometheus-User": browser.a})
    assert (response.status_code, response.json()["code"]) == (409, "ACCOUNT_CHANGED")
    assert browser.a not in response.text and b not in response.text  # 지금 누구로 로그인했는지 알려 주지 않는다
    assert browser.get("/api/records", headers={"X-Prometheus-User": b}).json() == []  # B에게 저장되지 않았다


def test_refused_request_does_not_use_up_new_account_limit(browser, sign_in, monkeypatch):
    monkeypatch.setattr(auth_api, "SAVE_LIMIT", RateLimit(1, 60))
    b = sign_in(browser, "b@example.com")
    browser.post("/api/records", json=RECORD, headers={"X-Prometheus-User": browser.a})
    assert browser.post("/api/records", json=RECORD, headers={"X-Prometheus-User": b}).status_code == 201


def test_header_does_not_replace_login(browser):
    stranger = TestClient(app)
    assert stranger.get("/api/records", headers={"X-Prometheus-User": browser.a}).status_code == 401


# ---- 2. 두 탭이 같은 기록을 읽고 각각 복습을 저장할 때 ----

@pytest.mark.parametrize("second", [{"day": 1, "result": "pass"}, {"day": 3, "result": "fail"}])
def test_second_tab_with_old_revision_conflicts(browser, second):
    record = browser.post("/api/records", json=RECORD).json()
    url, old = f"/api/records/{record['id']}/reviews", {"If-Match": f'"{record["revision"]}"'}
    first = browser.post(url, json={"day": 1, "result": "pass"}, headers=old)
    assert (first.status_code, first.json()["revision"]) == (201, 2)
    assert browser.post(url, json=second, headers=old).status_code == 409
    assert browser.get("/api/records").json() == [first.json()]  # 먼저 저장한 결과만 그대로 있다
    latest = browser.post(url, json={"day": 3, "result": "fail"}, headers={"If-Match": '"2"'})
    assert latest.status_code == 201  # 최신 기록을 다시 읽으면 저장된다


@pytest.mark.parametrize("value", ["", "1", "*", '"abc"', '"01"', '"-1"'])
def test_strange_revision_is_not_treated_as_current(browser, value):
    record = browser.post("/api/records", json=RECORD).json()
    response = browser.post(f"/api/records/{record['id']}/reviews", json={"day": 1, "result": "pass"}, headers={"If-Match": value})
    assert response.status_code == 409


# ---- 3. 탈퇴 뒤 남는 인증 기록 (SQLite는 연결된 줄을 저절로 지우지 않는다) ----

def _code(db, email, user_id):
    grant = AuthChallenge(token_hash=str(uuid4()), user_id=user_id, email=email, purpose="login", step="code", expires_at=NOW)
    db.add(grant)
    db.flush()
    db.add(EmailVerificationCode(challenge_id=grant.id, user_id=user_id, email=email, purpose="login", code_hash="h", expires_at=NOW))
    db.commit()


def test_purge_leaves_no_verification_rows(browser, account_db):
    with Session(account_db) as db:
        user = db.get(User, browser.a)
        user.deletion_requested_at = NOW - timedelta(days=8)
        _code(db, user.email, user.id)          # 로그인 인증
        _code(db, "changed@example.com", user.id)  # 바꾸려던 새 주소
        _code(db, user.email, None)             # 가입 전에 받은 번호
        _code(db, "other@example.com", None)    # 다른 사람
        assert purge_deleted_users(db) == 1
        for table in (AuthChallenge, EmailVerificationCode):
            assert db.scalars(select(table.email)).all() == ["other@example.com"]


def test_revoked_challenge_takes_its_code_with_it(browser, account_db):  # 비밀번호 변경·재설정도 같은 함수를 쓴다
    with Session(account_db) as db:
        _code(db, "a@example.com", browser.a)
        revoke_challenges(db, browser.a)
        db.commit()
        assert db.scalars(select(EmailVerificationCode)).all() == []
