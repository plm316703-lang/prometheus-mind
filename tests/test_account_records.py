# 계정별 학습 기록: 주인 분리, 충돌, 가져오기, 내려받기, 삭제 (0024, AI 작성: Claude)
# PROMETHEUS_TEST_MYSQL_URL이 있으면 저장 함수의 동시 요청을 진짜 MySQL에서도 확인한다.
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from prometheus_mind import attempt_store, demo, practice, record_store
from prometheus_mind.accounts import purge_deleted_users
from prometheus_mind.api import app
from prometheus_mind.db import make_engine
from prometheus_mind.learn import new_record
from prometheus_mind.maintenance import main
from prometheus_mind.store import DuplicateRecordError, RecordConflictError
from prometheus_mind.tables import Base, LearningRecord, LessonAttempt, User

RECORD = {"topic": "주제", "source_note": "", "questions": [{"question": "q", "answer": "a", "feedback": "f"}],
          "exercise": {"task": "t", "expected": "e", "result": "pass", "note": ""}}


def attempt():
    return dict(id=str(uuid4()), lesson_id="variables", lesson_version=practice.load_lesson("variables").version,
                code="", failures=[], output="", explanation_before="", explanation_after="", helps=[], ai_sources=[],
                independent_code="", independent_output="", independent_result="untried", open_questions=[])


@pytest.fixture
def two(sign_in):  # 서로 다른 계정으로 로그인한 두 사람
    a, b = TestClient(app), TestClient(app)
    a.user_id, b.user_id = sign_in(a, "a@example.com"), sign_in(b, "b@example.com")
    return a, b


# ---- 로그인과 주인 ----
@pytest.mark.parametrize("method, path", [
    ("GET", "/api/records"), ("POST", "/api/records"), ("POST", f"/api/records/{uuid4()}/reviews"),
    ("GET", "/api/reviews/today"), ("GET", "/api/attempts"), ("POST", "/api/attempts"),
    ("POST", "/api/tutor"), ("POST", "/api/tutor/passages"),
])
def test_login_is_required(account_db, method, path):
    response = TestClient(app).request(method, path, json={})  # 본문이 틀려도 로그인부터 확인한다
    assert (response.status_code, response.json()["code"]) == (401, "NOT_AUTHENTICATED")


def test_lessons_and_cases_stay_public(account_db):
    for path in ("/api/lessons/variables", "/api/cases/review-today"):
        assert TestClient(app).get(path).status_code == 200


def test_each_account_sees_only_its_own(two):
    a, b = two
    record = a.post("/api/records", json=RECORD).json()
    a.post("/api/attempts", json=attempt())
    for path in ("/api/records", "/api/attempts", "/api/reviews/today"):
        assert b.get(path).json() == []
    # 남의 기록 id와 없는 id의 답이 완전히 같다
    review = {"day": 1, "result": "pass"}
    theirs, missing = (b.post(f"/api/records/{i}/reviews", json=review) for i in (record["id"], uuid4()))
    assert theirs.status_code == missing.status_code == 404 and theirs.json() == missing.json()
    assert a.get("/api/records").json() == [record]


def test_same_attempt_id_does_not_reveal_other_account(two):
    a, b = two
    body = attempt()
    a.post("/api/attempts", json=body)
    changed = body | {"code": "b의 코드"}
    assert b.post("/api/attempts", json=changed).status_code == 200  # 409로 알려 주지 않는다
    assert [c.get("/api/attempts").json()[0]["code"] for c in two] == ["", "b의 코드"]


def test_client_cannot_choose_owner(two):
    a, b = two
    assert a.post("/api/records", json=RECORD | {"user_id": b.user_id}).status_code == 422
    a.post("/api/records", params={"user_id": b.user_id}, json=RECORD)
    assert (len(a.get("/api/records").json()), b.get("/api/records").json()) == (1, [])


def test_tutor_does_not_hold_db_connection_while_waiting(two, account_db, monkeypatch):
    held = []

    async def query(body, related=""):
        held.append(account_db.pool.checkedout())
    monkeypatch.setattr("prometheus_mind.practice_api.ask", query)
    body = dict(role="student", lesson_id="variables", input="왜?", independent=False)
    assert two[0].post("/api/tutor", json=body).status_code == 200
    assert held == [0]


# ---- 내려받기와 탈퇴 ----
def test_export_has_only_my_records(two):
    a, b = two
    record, tried = a.post("/api/records", json=RECORD).json(), a.post("/api/attempts", json=attempt()).json()
    mine, theirs = (c.get("/api/auth/export").json() for c in two)
    assert (mine["learning_records"], mine["lesson_attempts"]) == ([record], [tried])
    assert (theirs["learning_records"], theirs["lesson_attempts"]) == ([], [])


def test_purge_deletes_only_leaving_accounts_records(two, account_db):
    for client in two:
        client.post("/api/records", json=RECORD)
        client.post("/api/attempts", json=attempt())
    with Session(account_db) as db:
        db.get(User, two[0].user_id).deletion_requested_at = datetime.now(timezone.utc) - timedelta(days=8)
        db.commit()
        assert purge_deleted_users(db) == 1
        for table in (LearningRecord, LessonAttempt):
            assert [row.user_id for row in db.query(table)] == [two[1].user_id]


# ---- 저장 함수: 충돌과 중복 (SQLite, 있으면 MySQL) ----
@pytest.fixture(params=["sqlite", "mysql"] if os.getenv("PROMETHEUS_TEST_MYSQL_URL") else ["sqlite"])
def engine(request, tmp_path):
    url = f"sqlite:///{tmp_path / 'store.db'}"
    if request.param == "mysql":
        url = os.environ["PROMETHEUS_TEST_MYSQL_URL"]
        assert make_url(url).database == "prometheus_test"
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def user_id(engine):
    with Session(engine) as db:
        user = User(email=f"{uuid4()}@example.org")
        db.add(user)
        db.commit()
        return user.id


def together(engine, work, count=4):  # 여러 요청이 같은 순간에 온 상황. 결과나 오류를 모은다
    ready = Barrier(count)

    def one(number):
        with Session(engine) as db:
            ready.wait(timeout=10)
            try:
                return work(db, number)
            except (DuplicateRecordError, RecordConflictError) as error:
                return type(error)
    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(one, range(count)))


def test_only_one_of_simultaneous_updates_wins(engine, user_id):
    record = new_record("주제", "")
    with Session(engine) as db:
        record_store.save_record(db, user_id, record)

    def change(db, number):
        record_store.update_record(db, user_id, record | {"topic": str(number)})
        return number
    results = together(engine, change)
    assert results.count(RecordConflictError) == 3
    winner = next(r for r in results if isinstance(r, int))
    with Session(engine) as db:
        saved = record_store.load_record(db, user_id, record["id"])
    assert saved == record | {"topic": str(winner), "revision": 2}


def test_only_one_of_simultaneous_saves_wins(engine, user_id):
    record = new_record("주제", "")
    results = together(engine, lambda db, _: record_store.save_record(db, user_id, dict(record)))
    assert results.count(DuplicateRecordError) == 3


def test_simultaneous_retries_return_the_same_attempt(engine, user_id):
    body = practice.AttemptRequest(**attempt())
    results = together(engine, lambda db, _: attempt_store.save_attempt(db, user_id, body))
    assert all(result == results[0] for result in results)
    with Session(engine) as db:
        assert attempt_store.list_attempts(db, user_id) == [results[0]]


def test_update_without_record_is_not_a_conflict(engine, user_id):
    with Session(engine) as db, pytest.raises(record_store.RecordNotFoundError):
        record_store.update_record(db, user_id, new_record("없음", ""))


# ---- JSON 가져오기 ----
@pytest.fixture
def folder(tmp_path):
    folder = tmp_path / "old"
    folder.mkdir()
    old = {"id": str(uuid4()), "schema_version": 1, "created_at": "2026-12-01T00:30:00+09:00", "topic": "비밀 내용", "reviews": []}
    tried = attempt() | {"schema_version": 1, "created_at": "2026-12-20T00:00:00Z"}
    (folder / "records.json").write_text(json.dumps([old, new_record("새 형식", "") | {"revision": 3}]), encoding="utf-8")
    (folder / "attempts.json").write_text(json.dumps([tried]), encoding="utf-8")
    return folder


def run_import(engine, folder, *extra):
    return main(["import-records", "a@example.com", str(folder), *extra], engine=engine)


def test_import_preview_then_apply_twice(two, account_db, folder, capsys):
    a, b = two
    before = {path.name: path.read_bytes() for path in folder.iterdir()}
    assert run_import(account_db, folder) == 0
    assert a.get("/api/records").json() == []  # 미리 보기는 저장하지 않는다
    for _ in range(2):
        assert run_import(account_db, folder, "--apply") == 0
        assert a.get("/api/records").json() == json.loads(before["records.json"])  # 옛 기록에 칸이 생기지 않는다
        assert a.get("/api/attempts").json() == json.loads(before["attempts.json"])
    assert b.get("/api/records").json() == []
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == before  # 원본 그대로
    assert "비밀 내용" not in capsys.readouterr().out


def test_import_never_overwrites_newer_record(two, account_db, folder, capsys):
    run_import(account_db, folder, "--apply")
    a = two[0]
    first = a.get("/api/records").json()[0]
    a.post(f"/api/records/{first['id']}/reviews", json={"day": 1, "result": "pass"})
    after = a.get("/api/records").json()
    assert run_import(account_db, folder, "--apply") == 0
    assert a.get("/api/records").json() == after
    assert "내용 다름(그대로 둠) 1건" in capsys.readouterr().out


@pytest.mark.parametrize("break_it", [
    lambda rows: rows + [rows[0]],               # 같은 id 두 건
    lambda rows: rows + [{"topic": "id 없음"}],
    lambda rows: rows + ["글자 기록"],
    lambda rows: rows + [{"id": "x", "revision": True}],
    lambda rows: {"rows": rows},                 # 목록이 아님
])
def test_import_stops_completely_on_bad_file(two, account_db, folder, break_it):
    path = folder / "records.json"
    path.write_text(json.dumps(break_it(json.loads(path.read_bytes()))), encoding="utf-8")
    assert run_import(account_db, folder, "--apply") == 1
    assert two[0].get("/api/records").json() == two[0].get("/api/attempts").json() == []


def test_import_needs_existing_account_and_files(account_db, two, folder, tmp_path):
    assert main(["import-records", "none@example.com", str(folder)], engine=account_db) == 1
    assert run_import(account_db, tmp_path / "없는 폴더") == 1


# ---- 시연 ----
def test_demo_is_ready_to_log_in_and_keeps_progress(tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / "records.json").write_bytes((practice.COURSE.parents[2] / "demo/records.json").read_bytes())
    url = f"sqlite:///{folder / 'demo.db'}"
    demo.prepare(folder, url)
    demo.prepare(folder, url)  # 다시 켜도 계정과 기록이 늘지 않는다
    with Session(make_engine(url)) as db:
        user = db.query(User).one()
        assert user.email == demo.DEMO_EMAIL and user.email_verified_at is not None
        assert len(record_store.load_records(db, user.id)) == 4


def test_demo_refuses_real_database(tmp_path):
    with pytest.raises(SystemExit):  # 공개된 비밀번호의 계정을 MySQL에 만들지 않는다
        demo.prepare(tmp_path, "mysql+pymysql://user@127.0.0.1:1/none")
