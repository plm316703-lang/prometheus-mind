import inspect  # 엔드포인트가 async def가 아닌지 확인한다
import json  # 옛 기록과 이상한 기록을 파일에 직접 쓴다
import os  # 환경 변수(메모장)를 읽는다
from datetime import date  # 오늘 날짜를 고정해서 시험한다

import pytest  # 여러 손상 파일을 반복 시험한다

from fastapi.testclient import TestClient  # 서버를 띄우지 않고 app에 요청을 보내는 도구

import prometheus_mind.api  # api 파일을 통째로 가져온다 (ENV_PATH를 바꿔치기하려고)
import prometheus_mind.cases  # cases 파일을 통째로 가져온다 (CASES_DIR을 바꿔치기하려고)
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
