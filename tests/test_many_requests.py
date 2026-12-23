# 여러 명이 한꺼번에 써도 서버가 멈추지 않는지 확인한다 (0025, AI 작성: Claude)
# 실제 멈춤을 재현한 테스트다: 요청이 DB 연결 수보다 많으면 서로를 기다리다 모두 멈췄다
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from prometheus_mind import db as db_module, local_ai, mail
from prometheus_mind.api import app
from prometheus_mind.auth_api import COOKIE_NAME
from prometheus_mind.auth_sessions import create_session
from prometheus_mind.tables import Base, EmailSendLog, User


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
    release, started = Event(), []

    async def slow(*args):  # 정해 둔 시간이 아니라 놓아줄 때까지 기다린다 (느린 CI에서도 결과가 같게)
        started.append(1)
        while not release.is_set():
            await asyncio.sleep(0.05)
    monkeypatch.setattr(local_ai, "query", slow)
    monkeypatch.setattr(local_ai, "embed", lambda texts: asyncio.sleep(0))
    body = {"role": "student", "lesson_id": "variables", "input": "질문", "independent": False}
    with ThreadPoolExecutor(41) as pool:
        waiting = [pool.submit(crowd.post, "/api/tutor", json=body) for _ in range(40)]
        try:
            deadline = time.monotonic() + 30
            while len(started) < 40 and time.monotonic() < deadline:
                time.sleep(0.02)
            assert len(started) == 40
            # AI를 기다리는 사람 40명이 있어도 기록은 바로 읽힌다
            assert pool.submit(crowd.get, "/api/records").result(timeout=5).status_code == 200
            assert not any(w.done() for w in waiting)
        finally:
            release.set()
        assert {w.result().status_code for w in waiting} == {200}


def test_failed_setup_gives_the_place_back(crowd, monkeypatch):
    working = db_module.get_engine

    def broken():
        raise RuntimeError("DB 설정 오류")
    monkeypatch.setattr(db_module, "get_engine", broken)
    for _ in range(db_module.DB_REQUESTS + 1):
        assert crowd.get("/api/records").status_code == 500
    monkeypatch.setattr(db_module, "get_engine", working)
    with ThreadPoolExecutor(1) as pool:  # 자리가 새면 여기서 영원히 기다리므로 시간을 정해 둔다
        assert pool.submit(crowd.get, "/api/records").result(timeout=5).status_code == 200


def test_slow_mail_does_not_block_anyone(crowd, monkeypatch):
    """메일 서버가 느려도 요청 자리, DB 연결, 스레드를 쥐고 기다리지 않는다."""
    release, started = Event(), []

    def slow_mail(*args):
        started.append(1)
        release.wait(20)
    monkeypatch.setattr(mail, "send_verification_code", slow_mail)
    engine = db_module.get_engine()
    people = 45  # 서버 스레드(40개)보다 많이
    with ThreadPoolExecutor(people + 1) as pool:
        sending = [pool.submit(TestClient.post, crowd, "/api/auth/verification/send",
                               json={"email": f"m{i}@example.com", "purpose": "register"}) for i in range(people)]
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                with Session(engine) as db:
                    if db.scalar(select(func.count()).select_from(EmailSendLog)) == people and started:
                        break
                time.sleep(0.05)
            time.sleep(0.3)
            assert engine.pool.checkedout() == 0
            assert pool.submit(crowd.get, "/api/records").result(timeout=3).status_code == 200
        finally:
            release.set()
        assert {s.result().status_code for s in sending} == {200}
    with Session(engine) as db:
        assert set(db.scalars(select(EmailSendLog.status))) == {"sent"}
