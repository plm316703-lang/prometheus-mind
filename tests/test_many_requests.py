# 여러 명이 한꺼번에 써도 서버가 멈추지 않는지 확인한다 (0025, AI 작성: Claude)
# 실제 멈춤을 재현한 테스트다: 요청이 DB 연결 수보다 많으면 서로를 기다리다 모두 멈췄다
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from prometheus_mind import db as db_module, local_ai
from prometheus_mind.api import app
from prometheus_mind.auth_api import COOKIE_NAME
from prometheus_mind.auth_sessions import create_session
from prometheus_mind.tables import Base, User


@pytest.fixture
def crowd(tmp_path, monkeypatch):
    """진짜 get_db와 연결 묶음을 쓴다. 다른 테스트처럼 get_db를 바꿔치기하면 이 문제가 보이지 않는다."""
    engine = db_module.make_engine(f"sqlite:///{tmp_path / 'crowd.db'}")
    engine.pool._timeout = 2  # 고장 났을 때 30초씩 기다리지 않게
    Base.metadata.create_all(engine)
    monkeypatch.setenv("PROMETHEUS_ENV", "development")  # 서버를 진짜처럼 켜므로 .env와 관계없이 개발 설정을 쓴다
    monkeypatch.setenv("PROMETHEUS_MAIL_DELIVERY", "terminal")
    monkeypatch.setattr(db_module, "get_engine", lambda: engine)
    with Session(engine) as db:
        user = User(email="crowd@example.com", email_verified_at=datetime.now(timezone.utc))
        db.add(user)
        db.commit()
        token = create_session(db, user)
    with TestClient(app, raise_server_exceptions=False) as client:  # with: 모든 요청이 서버 하나를 함께 쓴다
        client.cookies.set(COOKIE_NAME, token)
        yield client
    engine.dispose()


def test_more_requests_than_connections_all_finish(crowd):
    paths = ["/api/records", "/api/attempts", "/api/reviews/today", "/api/auth/me"] * 30
    with ThreadPoolExecutor(len(paths)) as pool:
        codes = list(pool.map(lambda path: crowd.get(path).status_code, paths))
    assert codes == [200] * len(paths)
    assert crowd.get("/api/health").status_code == 200


def test_waiting_for_ai_does_not_block_records(crowd, monkeypatch):
    import asyncio
    started = []

    async def slow(*args):
        started.append(1)
        await asyncio.sleep(3)
    monkeypatch.setattr(local_ai, "query", slow)
    monkeypatch.setattr(local_ai, "embed", lambda texts: asyncio.sleep(0))
    body = {"role": "student", "lesson_id": "variables", "input": "질문", "independent": False}
    with ThreadPoolExecutor(41) as pool:
        waiting = [pool.submit(crowd.post, "/api/tutor", json=body) for _ in range(40)]
        while len(started) < 40 and not any(w.done() for w in waiting):
            pass
        assert crowd.get("/api/records").status_code == 200
        assert not any(w.done() for w in waiting)  # AI를 기다리는 사람 40명이 있어도 기록은 바로 읽힌다
        assert {w.result().status_code for w in waiting} == {200}
