import copy  # 요청 본문을 테스트마다 따로 바꾸려고 깊은 복사를 한다
import inspect  # 엔드포인트가 async def가 아닌지 확인한다
import json  # 옛 기록과 이상한 기록을 파일에 직접 쓴다
import os  # 환경 변수(메모장)를 읽는다
import uuid  # 서버가 만든 id가 UUID 형식인지 확인한다
from datetime import date, datetime  # 오늘 날짜를 고정하고, created_at 형식을 확인한다

import pytest  # 여러 손상 파일을 반복 시험한다

from fastapi.testclient import TestClient  # 서버를 띄우지 않고 app에 요청을 보내는 도구

import prometheus_mind.api  # api 파일을 통째로 가져온다 (ENV_PATH를 바꿔치기하려고)
import prometheus_mind.cases  # cases 파일을 통째로 가져온다 (CASES_DIR을 바꿔치기하려고)
import prometheus_mind.store  # 다른 요청이 먼저 저장한 상황을 만든다 (update_record)
from prometheus_mind.api import app, load_env  # 시험할 API와 .env 읽기 함수
from prometheus_mind.learn import new_record  # 정상 기록을 만든다
from prometheus_mind.store import save_record  # 정상 기록을 저장한다


client = TestClient(app)  # 문을 열지 않는 시험용 클라이언트 (lifespan이 실행되지 않아 진짜 .env를 읽지 않는다)


def test_health_returns_ok():  # /api/health가 정상 응답을 주는지 확인한다
    response = client.get("/api/health")  # GET 요청을 보내고 결과를 받는다
    assert response.status_code == 200  # 성공(200)인지 확인한다
    assert response.json() == {"status": "ok"}  # 돌려준 내용이 맞는지 확인한다


# 환경 변수가 이미 있으면 .env 값이 그것을 덮어쓰지 않는지 확인한다 (0013: 이미 설정된 환경 변수가 우선)
def test_load_env_keeps_existing_env_var(tmp_path, monkeypatch):
    emd = tmp_path / ".env"  # 1. 임시 폴더 안에 가짜 .env 경로를 만든다
    emd.write_text("PROMETHEUS_DATA_DIR=from_file", encoding="utf-8")  # 1. 그 파일에 from_file 값을 적는다
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", "from_env")  # 2. 환경 변수에 from_env를 먼저 적어 둔다
    load_env(emd)  # 3. 가짜 .env를 읽게 한다 (이미 있는 값은 덮어쓰지 않아야 함)
    assert os.environ["PROMETHEUS_DATA_DIR"] == "from_env"  # 4. from_env가 그대로 남아 있는지 확인한다
    # 5. 테스트가 끝나면 monkeypatch가 환경 변수를 원래 상태로 되돌린다


# 환경 변수가 없으면 .env 값이 들어오는지 확인한다
def test_load_env_reads_file_when_env_var_missing(tmp_path, monkeypatch):
    emd = tmp_path / ".env"  # 1. 임시 폴더 안에 가짜 .env 경로를 만든다
    emd.write_text("PROMETHEUS_DATA_DIR=from_file", encoding="utf-8")  # 1. 그 파일에 from_file 값을 적는다
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", "placeholder")  # 2. monkeypatch가 원래 상태를 기억하게 한다 (끝나면 되돌리기 위해)
    monkeypatch.delenv("PROMETHEUS_DATA_DIR")  # 2. 그다음 환경 변수를 지운다
    load_env(emd)  # 3. 가짜 .env를 읽게 한다
    assert os.environ["PROMETHEUS_DATA_DIR"] == "from_file"  # 4. .env 값이 들어왔는지 확인한다


# 서버가 켜질 때(lifespan) .env를 읽는지 확인한다
def test_lifespan_loads_env_file_on_startup(tmp_path, monkeypatch):
    emd = tmp_path / ".env"  # 1. 임시 폴더 안에 가짜 .env 경로를 만든다
    emd.write_text("PROMETHEUS_DATA_DIR=from_file", encoding="utf-8")  # 1. 가짜 .env에 from_file을 적는다
    monkeypatch.setattr(prometheus_mind.api, "ENV_PATH", emd)  # 2. api 파일의 ENV_PATH를 가짜 경로로 바꾼다 (진짜 .env를 읽지 않게)
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", "placeholder")  # 2. monkeypatch가 원래 상태를 기억하게 한다
    monkeypatch.delenv("PROMETHEUS_DATA_DIR")  # 2. 그다음 환경 변수를 지운다
    monkeypatch.setenv("PROMETHEUS_ENV", "development")
    monkeypatch.setenv("PROMETHEUS_MAIL_DELIVERY", "terminal")
    with TestClient(app):  # 3. 문을 연다 → FastAPI가 lifespan을 실행해 가짜 .env를 읽는다
        assert os.environ["PROMETHEUS_DATA_DIR"] == "from_file"  # 4. 문이 열린 동안 from_file이 들어왔는지 확인한다

# ---------------------------------------------------------------
# GET /api/records: 저장된 학습 기록 목록 (0013, 0014)
# 모든 테스트는 PROMETHEUS_DATA_DIR를 임시 폴더로 바꿔서 진짜 my_data를 건드리지 않는다.
# client는 lifespan을 열지 않으므로 진짜 .env도 읽지 않는다.
# ---------------------------------------------------------------
DAMAGED_DETAIL = "기록 파일이 손상되어 읽을 수 없습니다. 원본 파일은 바꾸지 않았습니다."  # 500 응답의 정해 둔 문구


@pytest.fixture
def records_path(tmp_path, monkeypatch):  # 테스트 전용 기록 위치를 돌려준다
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", str(tmp_path))  # store.default_path()가 임시 폴더를 보게 한다
    return tmp_path / "records.json"


# 기록 파일이 없으면 빈 목록
def test_get_records_returns_empty_list_when_file_missing(records_path):
    response = client.get("/api/records")
    assert response.status_code == 200
    assert response.json() == []


# 저장한 기록을 저장된 순서 그대로 돌려준다
def test_get_records_returns_saved_records_in_order(records_path):
    first = new_record("리스트", "점프 투 파이썬")  # 먼저 저장할 기록
    second = new_record("반복문", "점프 투 파이썬")  # 나중에 저장할 기록
    save_record(first, records_path)
    save_record(second, records_path)
    response = client.get("/api/records")
    assert response.status_code == 200
    assert response.json() == [first, second]  # 내용과 순서가 모두 같다


# 옛 기록은 빈 칸을 채우지 않고 그대로 돌려주고, 파일도 바꾸지 않는다 (0007 4항)
def test_get_records_returns_legacy_record_unchanged(records_path):
    legacy = {"id": "old-1", "schema_version": 1, "topic": "옛 기록", "questions": [], "reviews": []}  # opened_helps·revision 없음
    records_path.write_text(json.dumps([legacy], ensure_ascii=False), encoding="utf-8")
    before = records_path.read_bytes()  # 요청 전 원본
    response = client.get("/api/records")
    assert response.status_code == 200
    assert response.json() == [legacy]  # opened_helps, revision 칸이 생기지 않았다
    assert records_path.read_bytes() == before  # 파일도 그대로다


# 기록 한 건의 구조가 이상해도 걸러내지 않고 저장된 전체를 돌려준다 (일부만 골라 내보내지 않음, 0014)
def test_get_records_does_not_filter_odd_records(records_path):
    odd = [{"topic": "필수 칸 없음"}, "글자 기록"]  # 기록 한 건의 구조 이상은 손상이 아니다
    records_path.write_text(json.dumps(odd, ensure_ascii=False), encoding="utf-8")
    response = client.get("/api/records")
    assert response.status_code == 200
    assert response.json() == odd


# 기록 파일이 손상되면 500과 정해 둔 문구. 경로·예외 메시지·기록 내용은 응답에 없고, 원본은 그대로 (0014)
@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b'[{"answer": "secret-note",}]', id="syntax-error"),
        pytest.param('[{"answer": "secret-note"}]'.encode("cp949") + b"\xff", id="not-utf8"),
        pytest.param(b'{"answer": "secret-note"}', id="dict"),
        pytest.param(b"null", id="null"),
        pytest.param(b"true", id="true"),
        pytest.param(b"", id="empty-file"),                          # 빈 파일
        pytest.param(b'\xef\xbb\xbf[{"answer": "secret-note"}]', id="utf8-bom"),   # BOM 뒤에 기록 내용을 넣어 노출 검사까지 받게 한다
    ],
)
def test_get_records_returns_500_when_file_damaged(records_path, data):
    records_path.write_bytes(data)  # 손상된 파일을 만든다
    response = client.get("/api/records")
    assert response.status_code == 500
    assert response.json() == {"detail": DAMAGED_DETAIL}  # 빈 목록이나 일부 기록이 아니라 정해 둔 문구만
    assert str(records_path.parent) not in response.text  # 파일 경로가 없다
    assert "secret-note" not in response.text  # 기록 내용이 없다
    assert "JSONDecodeError" not in response.text and "codec" not in response.text  # 내부 예외 메시지가 없다
    assert records_path.read_bytes() == data  # 원본은 그대로다


# 엔드포인트는 async def가 아니라 def다 (store.py가 파일을 기다리는 함수라서, 0013)
def test_list_records_is_not_async():
    assert not inspect.iscoroutinefunction(prometheus_mind.api.list_records)


# ---------------------------------------------------------------
# GET /api/reviews/today: 오늘의 복습 (밀린 복습 포함)
# 오늘 날짜는 서버 시계(api._today)로 정한다. 테스트는 _today를 고정 날짜로 바꿔치기한다.
# 응답은 엔진 due_reviews 결과 그대로 [{"record": 기록 전체, "days": [...]}]
# 지난 설명·피드백 숨기기는 화면(M5)의 일이다.
# ---------------------------------------------------------------
TODAY = date(2026, 12, 11)  # 테스트에서 "오늘"로 쓸 날짜


@pytest.fixture
def fixed_today(monkeypatch):  # 서버 시계 대신 TODAY를 쓰게 한다
    monkeypatch.setattr(prometheus_mind.api, "_today", lambda: TODAY)


def _record_created_at(topic, created_at):  # 만든 시각을 고정한 정상 기록
    record = new_record(topic, "점프 투 파이썬")
    record["created_at"] = created_at
    return record


# _today는 서버 컴퓨터의 오늘 날짜를 돌려준다
def test_today_returns_server_date():
    assert prometheus_mind.api._today() == date.today()


# 기록 파일이 없으면 빈 목록
def test_get_reviews_today_returns_empty_list_when_file_missing(records_path, fixed_today):
    response = client.get("/api/reviews/today")
    assert response.status_code == 200
    assert response.json() == []


# 복습할 차수가 있는 기록만, 저장된 순서대로, 기록 전체와 차수를 묶어 돌려준다. 파일은 바꾸지 않는다
def test_get_reviews_today_returns_due_records_with_days(records_path, fixed_today):
    a = _record_created_at("for반복문", "2026-12-07T23:30:00+09:00")  # 12-11 기준 1·3일 차 남음
    b = _record_created_at("while문", "2026-12-11T09:00:00+09:00")  # 오늘 만듦 → 복습할 것 없음
    c = _record_created_at("리스트", "2026-12-04T09:00:00+09:00")  # 1·3·7일 차 모두 남음 (밀린 복습)
    for record in (a, b, c):
        save_record(record, records_path)
    before = records_path.read_bytes()  # 요청 전 파일
    response = client.get("/api/reviews/today")
    assert response.status_code == 200
    assert response.json() == [
        {"record": a, "days": [1, 3]},
        {"record": c, "days": [1, 3, 7]},
    ]  # b는 빠지고, 기록은 지난 답까지 전체 그대로
    assert records_path.read_bytes() == before  # 읽기만 했다


# 완료한 차수는 빠지고, skip한 차수는 남는다 (0008)
def test_get_reviews_today_keeps_skipped_day(records_path, fixed_today):
    record = _record_created_at("딕셔너리", "2026-12-07T23:30:00+09:00")  # 1·3일 차가 예정
    record["reviews"] = [
        {"day": 1, "done_at": "2026-12-08T20:00:00+09:00", "result": "pass"},  # 1일 차 완료
        {"day": 3, "done_at": "2026-12-10T20:00:00+09:00", "result": "skip"},  # 3일 차는 건너뜀
    ]
    save_record(record, records_path)
    response = client.get("/api/reviews/today")
    assert response.status_code == 200
    assert response.json() == [{"record": record, "days": [3]}]


# 기록 파일이 손상되면 /api/records와 같은 500과 정해 둔 문구 (0014)
@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b'[{"answer": "secret-note",}]', id="syntax-error"),
        pytest.param(b'{"answer": "secret-note"}', id="dict"),
    ],
)
def test_get_reviews_today_returns_500_when_file_damaged(records_path, fixed_today, data):
    records_path.write_bytes(data)
    response = client.get("/api/reviews/today")
    assert response.status_code == 500
    assert response.json() == {"detail": DAMAGED_DETAIL}
    assert "secret-note" not in response.text  # 기록 내용이 없다
    assert records_path.read_bytes() == data  # 원본은 그대로다


# 엔드포인트는 def다 (0013)
def test_today_reviews_is_not_async():
    assert not inspect.iscoroutinefunction(prometheus_mind.api.today_reviews)


# 있는 사례를 요청하면 200과 그 사례 "전체"를 돌려준다 (#44: 숨기기는 화면 M5의 일)
def test_get_case_returns_case():
    response = client.get("/api/cases/review-today")    # 실제 사례 파일 cases/review-today.json을 요청한다
    assert response.status_code == 200      # 200 = 성공
    case_file = prometheus_mind.cases.CASES_DIR / "review-today.json"
    expected = json.loads(case_file.read_text(encoding="utf-8"))   # 파일 내용 그대로
    assert response.json() == expected      # id만이 아니라 정답·힌트까지 전체가 같은지 비교한다 (PR #46 리뷰 R9)

# 없는 사례를 요청하면 404를 돌려준다
def test_get_case_returns_404_for_missing_case():
    response = client.get("/api/cases/no-such-case")    # 형식은 맞지만 cases/ 폴더에 없는 이름
    assert response.status_code == 404      # 404 = 찾는 것이 없음

# id 형식(소문자·숫자·하이픈)이 틀리면 422를 돌려준다
# 입력마다 틀린 곳은 하나씩만 둔다 (R7: 둘이 섞이면 한쪽 검사가 망가져도 다른 쪽 때문에 통과해 버린다)
@pytest.mark.parametrize("bad_id", [
    "Review-today",   # 대문자만 틀림
    "review_today",   # 밑줄만 틀림
    "review.today",   # 마침표만 틀림
])
def test_get_case_returns_422_for_bad_id(bad_id):
    response = client.get(f"/api/cases/{bad_id}")
    assert response.status_code == 422

# 사례 파일이 깨졌거나(JSON 문법) 모델 검사에 실패하면 500과 정해 둔 문구"만" 돌려준다 (R6)
@pytest.mark.parametrize("content", [
    "{깨진",                                  # JSON 문법이 깨진 파일
    '{"id": "broken", "version": 0}',         # JSON은 맞지만 사례 모델 검사에 실패하는 파일
])
def test_get_case_returns_500_for_broken_case(tmp_path, monkeypatch, content):
    monkeypatch.setattr(prometheus_mind.cases, "CASES_DIR", tmp_path)   # 진짜 cases/ 대신 빈 임시 폴더를 보게 한다
    (tmp_path / "broken.json").write_text(content, encoding="utf-8")
    response = client.get("/api/cases/broken")
    assert response.status_code == 500      # 500 = 서버 쪽 문제
    # 응답 JSON "전체"를 문구를 직접 적어 비교한다: 경로·오류 이름 같은 칸이 더 붙거나, 상수 문구가 바뀌면 실패한다
    assert response.json() == {"detail": "사례 파일을 읽을 수 없습니다."}

# 엔드포인트는 def다 (0013): load_case가 파일을 기다리는 함수다
def test_get_case_is_not_async():
    assert not inspect.iscoroutinefunction(prometheus_mind.api.get_case)


# ---------------------------------------------------------------
# POST /api/records: 첫 학습 기록 저장 (0017 발표 준비)
# 모든 테스트는 records_path로 PROMETHEUS_DATA_DIR를 임시 폴더로 바꾼다 (진짜 my_data를 건드리지 않음).
# 사례는 실제 cases/review-today.json을 읽기만 한다.
# ---------------------------------------------------------------
def _valid_body():  # 사례·도움·작성자까지 모두 들어간 정상 요청 본문
    return {
        "topic": "오늘 복습할 기록 고르기",
        "source_note": "cases/review-today.json",
        "case": {"id": "review-today", "version": 1},
        "questions": [
            {
                "question": "오늘 복습 목록에는 어떤 기록의 몇 일 차가 나와야 할까요?",
                "answer": "A의 1일 차와 C의 1일 차",
                "feedback": "맞아요",
                "written_by": [{"type": "ai", "service": "Claude", "model": None, "did": "질문 작성"}],
            },
            {"question": "왜 그렇게 판단했나요?", "answer": "A는 밀린 복습", "feedback": "좋아요"},  # 작성자 미상
        ],
        "opened_helps": ["overdue", "due-today", "overdue"],  # 다시 연 도움도 다시 기록한다 (0007 1항)
        "exercise": {"task": "복습 차수 함수", "expected": "A [1], C [1]", "result": "pass", "note": "timedelta"},
        "open_questions": ["시간대가 다르면?"],
    }


# 정상 요청이면 201과 저장된 기록 전체를 돌려주고, GET /api/records로 같은 기록을 읽을 수 있다
def test_post_record_returns_201_and_saved_record(records_path):
    response = client.post("/api/records", json=_valid_body())
    assert response.status_code == 201
    saved = response.json()
    uuid.UUID(saved["id"])  # 서버가 만든 id는 UUID 형식이다 (아니면 ValueError)
    assert datetime.fromisoformat(saved["created_at"]).tzinfo is not None  # 시간대 포함
    assert saved == {
        "id": saved["id"],
        "schema_version": 4,
        "revision": 1,  # 처음 저장하면 1
        "created_at": saved["created_at"],
        "topic": "오늘 복습할 기록 고르기",
        "source_note": "cases/review-today.json",
        "case": {"id": "review-today", "version": 1},
        "questions": [
            {
                "question": "오늘 복습 목록에는 어떤 기록의 몇 일 차가 나와야 할까요?",
                "answer": "A의 1일 차와 C의 1일 차",
                "feedback": "맞아요",
                "written_by": [{"type": "ai", "service": "Claude", "model": None, "did": "질문 작성"}],
            },
            {"question": "왜 그렇게 판단했나요?", "answer": "A는 밀린 복습", "feedback": "좋아요", "written_by": None},
        ],
        "opened_helps": ["overdue", "due-today", "overdue"],
        "exercise": {"task": "복습 차수 함수", "expected": "A [1], C [1]", "result": "pass", "note": "timedelta"},
        "reviews": [],
        "open_questions": ["시간대가 다르면?"],
    }
    assert client.get("/api/records").json() == [saved]  # 파일에 저장된 것과 응답이 같다


# 사례 없이 공부한 기록도 저장된다 (case, opened_helps, open_questions 생략)
def test_post_record_without_case(records_path):
    body = _valid_body()
    del body["case"], body["opened_helps"], body["open_questions"]
    response = client.post("/api/records", json=body)
    assert response.status_code == 201
    saved = response.json()
    assert saved["case"] is None and saved["opened_helps"] == [] and saved["open_questions"] == []
    assert client.get("/api/records").json() == [saved]


# 같은 요청을 두 번 보내면 id가 다른 기록 두 건이 저장된다 (POST는 새로 만들기. 중복을 막지 않는다는 것을 분명히 한다)
def test_post_same_body_twice_creates_two_records(records_path):
    first = client.post("/api/records", json=_valid_body())
    second = client.post("/api/records", json=_valid_body())
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert client.get("/api/records").json() == [first.json(), second.json()]


# 요청 모양이 틀리면 422이고 파일을 만들지 않는다. 입력마다 틀린 곳은 하나씩만 둔다 (R7)
def _without(key):  # 칸 하나를 뺀 본문
    body = _valid_body()
    del body[key]
    return body


def _with(path, value):  # 칸 하나의 값만 바꾼 본문. path는 ["exercise", "result"]처럼 적는다
    body = copy.deepcopy(_valid_body())
    target = body
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return body


@pytest.mark.parametrize("body", [
    pytest.param(_without("exercise"), id="missing-exercise"),  # 과제 결과 없는 첫 학습 (MVP 4.2)
    pytest.param(_with(["exercise", "result"], "skip"), id="bad-result"),  # pass·fail만
    pytest.param(_with(["exercise", "result"], None), id="null-result"),
    pytest.param(_with(["exercise", "extra"], 1), id="extra-field-in-exercise"),
    pytest.param(_with(["extra"], "x"), id="extra-field"),
    pytest.param(_with(["id"], "my-own-id"), id="client-sends-id"),  # id·created_at·revision은 서버가 만든다
    pytest.param(_with(["created_at"], "2026-01-01T00:00:00+09:00"), id="client-sends-created-at"),
    pytest.param(_with(["revision"], 1), id="client-sends-revision"),
    pytest.param(_without("topic"), id="missing-topic"),
    pytest.param(_with(["topic"], ""), id="empty-topic"),
    pytest.param(_with(["questions"], []), id="no-questions"),
    pytest.param(_with(["questions", 0, "written_by"], []), id="empty-writers"),
    pytest.param(_with(["case", "version"], "1"), id="string-version"),  # "1"을 1로 바꿔 주지 않는다
    pytest.param(_with(["case", "version"], True), id="bool-version"),
    pytest.param(_with(["case", "id"], "../my_data/records"), id="path-in-case-id"),  # 경로 문자 차단
])
def test_post_record_returns_422_for_bad_body(records_path, body):
    response = client.post("/api/records", json=body)
    assert response.status_code == 422
    assert not records_path.exists()  # 저장하지 않았다


# 사례 파일이 없으면 404, 버전이 다르면 400, 사례에 없는 도움이면 400. 정해 둔 문구만 보내고 저장하지 않는다
@pytest.mark.parametrize("body, status, detail", [
    pytest.param(_with(["case", "id"], "no-such-case"), 404, "요청한 사례가 없습니다.", id="unknown-case"),
    pytest.param(_with(["case", "version"], 2), 400, "사례 버전이 현재 사례와 다릅니다.", id="version-mismatch"),
    pytest.param(_with(["opened_helps"], ["overdue", "no-such-help"]), 400, "이 사례에 없는 도움입니다.", id="unknown-help"),
    pytest.param(_with(["case"], None), 400, "기록에 연결된 사례가 없습니다.", id="help-without-case"),
    pytest.param(_with(["questions", 0, "written_by", 0, "did"], " "), 400, "작성자의 did 칸에 내용을 입력하세요.", id="blank-writer-did"),
])
def test_post_record_returns_4xx_for_rule_violation(records_path, body, status, detail):
    response = client.post("/api/records", json=body)
    assert response.status_code == status
    assert response.json() == {"detail": detail}
    assert not records_path.exists()


# 기록 파일이 손상되어 있으면 500과 정해 둔 문구. 새 기록을 쓰지 않고 원본은 그대로 (0014)
def test_post_record_returns_500_when_records_file_damaged(records_path):
    data = b'[{"answer": "secret-note",}]'
    records_path.write_bytes(data)
    response = client.post("/api/records", json=_valid_body())
    assert response.status_code == 500
    assert response.json() == {"detail": DAMAGED_DETAIL}
    assert str(records_path.parent) not in response.text and "secret-note" not in response.text
    assert records_path.read_bytes() == data


# 사례 파일이 깨졌으면 500과 사례 문구. 경로를 내보내지 않고 저장하지 않는다
def test_post_record_returns_500_when_case_file_damaged(records_path, tmp_path, monkeypatch):
    cases_dir = tmp_path / "cases"
    cases_dir.mkdir()
    (cases_dir / "review-today.json").write_text("{깨진", encoding="utf-8")
    monkeypatch.setattr(prometheus_mind.cases, "CASES_DIR", cases_dir)
    response = client.post("/api/records", json=_valid_body())
    assert response.status_code == 500
    assert response.json() == {"detail": "사례 파일을 읽을 수 없습니다."}
    assert not records_path.exists()


# 엔드포인트는 def다 (0013)
def test_create_record_is_not_async():
    assert not inspect.iscoroutinefunction(prometheus_mind.api.create_record)


# ---------------------------------------------------------------
# POST /api/records/{record_id}/reviews: 복습 결과 덧붙이기 (0017 발표 준비)
# 모든 테스트는 records_path로 PROMETHEUS_DATA_DIR를 임시 폴더로 바꾼다 (진짜 my_data를 건드리지 않음).
# 기록은 12-07에 만든 것으로 고정하고, 오늘은 TODAY(12-11)로 고정한다 → 1·3일 차가 "오늘의 복습"에 보인다.
# ---------------------------------------------------------------
def _saved_record(records_path):  # 12-07에 만든 정상 기록 한 건을 저장하고 돌려준다 (revision 1)
    record = _record_created_at("for반복문", "2026-12-07T23:30:00+09:00")
    save_record(record, records_path)
    return record


def _reviews_url(record):  # 기록 한 건의 복습 결과 주소
    return f"/api/records/{record['id']}/reviews"


# 정상 요청이면 201과 바뀐 기록 전체. GET /api/records에 그대로 보이고, 오늘의 복습에서 그 차수가 빠진다
def test_post_review_returns_201_and_updated_record(records_path, fixed_today):
    record = _saved_record(records_path)
    assert client.get("/api/reviews/today").json()[0]["days"] == [1, 3]  # 요청 전: 1·3일 차가 남아 있다
    response = client.post(_reviews_url(record), json={"day": 1, "result": "pass"})
    assert response.status_code == 201
    saved = response.json()
    review = saved["reviews"][0]
    assert datetime.fromisoformat(review["done_at"]).tzinfo is not None  # 서버가 만든 시각, 시간대 포함
    assert saved == {**record, "revision": 2, "reviews": [{"day": 1, "done_at": review["done_at"], "result": "pass"}]}  # 다른 칸은 그대로
    assert client.get("/api/records").json() == [saved]  # 새 기록이 생기지 않고 같은 기록에 붙었다
    assert client.get("/api/reviews/today").json() == [{"record": saved, "days": [3]}]  # 1일 차가 빠졌다


# 같은 차수에 완료 결과를 두 번 내면 400이고, 첫 결과와 파일이 그대로다 (중복 요청 포함, MVP 복습 결과 규칙)
@pytest.mark.parametrize("first", ["pass", "fail"])  # fail도 완료다
@pytest.mark.parametrize("second", ["pass", "fail", "skip"])  # 완료 뒤에는 skip도 낼 수 없다
def test_post_review_rejects_day_already_completed(records_path, first, second):
    record = _saved_record(records_path)
    assert client.post(_reviews_url(record), json={"day": 1, "result": first}).status_code == 201
    before = records_path.read_bytes()  # 첫 결과가 저장된 파일
    response = client.post(_reviews_url(record), json={"day": 1, "result": second})
    assert response.status_code == 400
    assert response.json() == {"detail": "이미 기록된 복습 차수입니다."}
    assert records_path.read_bytes() == before  # 첫 결과가 그대로 남았다


# skip은 완료가 아니라서 skip → skip → pass 순서로 모두 받는다. pass 전까지 그 차수는 오늘의 복습에 남는다 (0008)
def test_post_review_allows_skip_then_pass(records_path, fixed_today):
    record = _saved_record(records_path)
    for _ in range(2):
        response = client.post(_reviews_url(record), json={"day": 1, "result": "skip"})
        assert response.status_code == 201
        assert client.get("/api/reviews/today").json()[0]["days"] == [1, 3]  # skip한 1일 차가 남아 있다
    response = client.post(_reviews_url(record), json={"day": 1, "result": "pass"})
    assert response.status_code == 201
    saved = response.json()
    assert [(r["day"], r["result"]) for r in saved["reviews"]] == [(1, "skip"), (1, "skip"), (1, "pass")]  # 추가만, 순서대로
    assert saved["revision"] == 4  # 저장할 때마다 1씩 늘었다
    assert client.get("/api/reviews/today").json()[0]["days"] == [3]


# 파일에 없는 기록이면 404. 파일이 없을 때도 404이고 새로 만들지 않는다
def test_post_review_returns_404_for_unknown_record(records_path):
    url = f"/api/records/{uuid.uuid4()}/reviews"
    response = client.post(url, json={"day": 1, "result": "pass"})
    assert response.status_code == 404
    assert response.json() == {"detail": "요청한 기록이 없습니다."}
    assert not records_path.exists()  # 파일이 없을 때 새로 만들지 않았다
    _saved_record(records_path)  # 다른 기록이 있어도
    before = records_path.read_bytes()
    assert client.post(url, json={"day": 1, "result": "pass"}).status_code == 404
    assert records_path.read_bytes() == before


# 주소의 기록 ID가 UUID가 아니면 422 (경로 문자도 여기서 막힌다)
@pytest.mark.parametrize("bad_id", ["not-a-uuid", "old-1", "123e4567-e89b-12d3-a456-42661417400z", "1234"])
def test_post_review_returns_422_for_bad_record_id(records_path, bad_id):
    response = client.post(f"/api/records/{bad_id}/reviews", json={"day": 1, "result": "pass"})
    assert response.status_code == 422
    assert not records_path.exists()


# 본문 모양이 틀리면 422이고 파일은 그대로다. done_at·revision은 서버가 정하므로 보낼 수 없다
@pytest.mark.parametrize("body", [
    pytest.param({"day": 2, "result": "pass"}, id="day-2"),
    pytest.param({"day": 0, "result": "pass"}, id="day-0"),
    pytest.param({"day": "1", "result": "pass"}, id="string-day"),  # "1"을 1로 바꿔 주지 않는다 (0013)
    pytest.param({"day": True, "result": "pass"}, id="bool-day"),
    pytest.param({"day": 1.0, "result": "pass"}, id="float-day"),
    pytest.param({"day": None, "result": "pass"}, id="null-day"),
    pytest.param({"result": "pass"}, id="missing-day"),
    pytest.param({"day": 1, "result": "PASS"}, id="upper-result"),
    pytest.param({"day": 1, "result": "done"}, id="bad-result"),
    pytest.param({"day": 1, "result": None}, id="null-result"),
    pytest.param({"day": 1}, id="missing-result"),
    pytest.param({"day": 1, "result": "pass", "extra": 1}, id="extra-field"),
    pytest.param({"day": 1, "result": "pass", "done_at": "2026-12-08T20:00:00+09:00"}, id="client-sends-done-at"),
    pytest.param({"day": 1, "result": "pass", "revision": 1}, id="client-sends-revision"),
    pytest.param({"day": 1, "result": "pass", "reviews": []}, id="client-sends-reviews"),  # 지난 복습을 바꿀 길이 없다
])
def test_post_review_returns_422_for_bad_body(records_path, body):
    record = _saved_record(records_path)
    before = records_path.read_bytes()
    response = client.post(_reviews_url(record), json=body)
    assert response.status_code == 422
    assert records_path.read_bytes() == before


# 기록 파일이 손상되면 500과 정해 둔 문구. 경로·기록 내용을 내보내지 않고 원본은 그대로 (0014)
def test_post_review_returns_500_when_file_damaged(records_path):
    data = b'[{"answer": "secret-note",}]'
    records_path.write_bytes(data)
    response = client.post(f"/api/records/{uuid.uuid4()}/reviews", json={"day": 1, "result": "pass"})
    assert response.status_code == 500
    assert response.json() == {"detail": DAMAGED_DETAIL}
    assert str(records_path.parent) not in response.text and "secret-note" not in response.text
    assert records_path.read_bytes() == data


# 같은 ID의 기록이 여러 건이면 하나를 임의로 고르지 않고 409. 파일은 그대로 (0012)
def test_post_review_returns_409_for_duplicate_ids(records_path):
    record = new_record("복습", "원본")
    copies = [{**record, "revision": 1}, {**record, "topic": "다른 사본", "revision": 1}]
    records_path.write_text(json.dumps(copies, ensure_ascii=False), encoding="utf-8")
    before = records_path.read_bytes()
    response = client.post(_reviews_url(record), json={"day": 1, "result": "pass"})
    assert response.status_code == 409
    assert response.json() == {"detail": prometheus_mind.api.RECORD_DUPLICATE_DETAIL}
    assert records_path.read_bytes() == before


# 읽은 뒤 저장하기 전에 다른 요청이 먼저 저장하면 409. 먼저 저장된 결과를 덮어쓰지 않는다 (0011)
def test_post_review_returns_409_when_record_changed_meanwhile(records_path, monkeypatch):
    record = _saved_record(records_path)
    real_load = prometheus_mind.api.load_records

    def load_then_other_request_saves():  # 이 요청이 읽은 직후, 다른 요청이 3일 차 fail을 먼저 저장한 상황
        records = real_load()
        other = json.loads(records_path.read_text(encoding="utf-8"))[0]
        other["reviews"].append({"day": 3, "done_at": "2026-12-10T20:00:00+09:00", "result": "fail"})
        prometheus_mind.store.update_record(other, records_path)  # revision 1 → 2
        return records  # 이 요청은 revision 1인 옛 사본을 들고 있다

    monkeypatch.setattr(prometheus_mind.api, "load_records", load_then_other_request_saves)
    response = client.post(_reviews_url(record), json={"day": 1, "result": "pass"})
    assert response.status_code == 409
    assert response.json() == {"detail": prometheus_mind.api.RECORD_CONFLICT_DETAIL}
    assert response.json()["detail"] != prometheus_mind.api.RECORD_DUPLICATE_DETAIL  # 화면이 두 409를 구분할 수 있다 (0013)
    saved = json.loads(records_path.read_text(encoding="utf-8"))[0]
    assert saved["revision"] == 2 and [r["day"] for r in saved["reviews"]] == [3]  # 먼저 저장된 결과만 있다


# 수정 번호가 없는 옛 기록도 복습 결과를 붙일 수 있다. 번호는 1이 되고 형식 버전은 그대로 (0011, MVP 4.4)
def test_post_review_on_legacy_record(records_path):
    legacy = {"id": str(uuid.uuid4()), "schema_version": 1, "created_at": "2026-12-01T09:00:00+09:00", "topic": "옛 기록", "questions": [], "reviews": []}
    records_path.write_text(json.dumps([legacy], ensure_ascii=False), encoding="utf-8")
    response = client.post(_reviews_url(legacy), json={"day": 1, "result": "fail"})
    assert response.status_code == 201
    saved = response.json()
    assert saved["revision"] == 1 and saved["schema_version"] == 1
    assert "opened_helps" not in saved  # 없던 칸을 채우지 않는다


# reviews 칸이 없는 이상한 기록에는 칸을 새로 만들지 않고 400. 파일은 그대로
def test_post_review_returns_400_when_record_has_no_reviews(records_path):
    odd = {"id": str(uuid.uuid4()), "topic": "복습 칸 없음"}
    records_path.write_text(json.dumps([odd], ensure_ascii=False), encoding="utf-8")
    before = records_path.read_bytes()
    response = client.post(_reviews_url(odd), json={"day": 1, "result": "pass"})
    assert response.status_code == 400
    assert response.json() == {"detail": prometheus_mind.api.REVIEWS_MISSING_DETAIL}
    assert records_path.read_bytes() == before


# 엔드포인트는 def다 (0013)
def test_create_review_is_not_async():
    assert not inspect.iscoroutinefunction(prometheus_mind.api.create_review)
