# demo/records.json(발표·시연용 가짜 기록)이 실제 저장·학습 규칙으로 읽히는지 확인한다 (0017 발표 준비, AI 작성)
# 데모 파일이 깨지거나 규칙과 어긋나면 CI가 실패해서, 발표 당일 화면이 안 뜨는 일을 미리 막는다.
import copy
import uuid
from datetime import date, datetime
from pathlib import Path

from prometheus_mind.cases import load_case
from prometheus_mind.learn import add_review, completed_days, due_reviews, new_record, review_due_dates
from prometheus_mind.models import SavedRecord
from prometheus_mind.practice import load_lesson, read_attempts
from prometheus_mind.store import _revision, load_records

DEMO_PATH = Path(__file__).parent.parent / "demo" / "records.json"  # 저장소 / demo / records.json
PRESENTATION_DAY = date(2026, 12, 24)  # 데모 날짜는 이 발표일에 맞춰 골랐다


# 저장소의 load_records로 읽혀야 한다 (JSON 문법, 리스트 모양)
def test_demo_file_loads_with_store():
    records = load_records(DEMO_PATH)
    assert 3 <= len(records) <= 5


# 각 기록이 API 응답 모양(SavedRecord)과 같고, 저장 규칙(UUID, 시간대 포함 시각, schema 4, 수정 번호)을 지킨다
def test_demo_records_match_saved_shape():
    records = load_records(DEMO_PATH)
    ids = [record["id"] for record in records]
    assert len(ids) == len(set(ids))  # 같은 ID가 두 건이면 복습 저장이 409로 막힌다 (0012)
    for record in records:
        SavedRecord.model_validate(record)  # 칸 이름·자료형이 다르면 여기서 실패한다
        assert set(record) == set(new_record("주제", "메모")) | {"revision"}  # 새 기록과 칸이 같다 (빠진 칸·남는 칸 없음)
        uuid.UUID(record["id"])  # UUID 형식이 아니면 ValueError
        assert record["schema_version"] == 4
        assert _revision(record) >= 1
        assert datetime.fromisoformat(record["created_at"]).tzinfo is not None  # 시간대가 있어야 한다
        for review in record["reviews"]:
            assert datetime.fromisoformat(review["done_at"]).tzinfo is not None


# 모든 기록이 review-today 1판과 연결되고, 연 도움은 그 사례에 있는 ID만 쓴다
def test_demo_records_use_existing_case_and_helps():
    case = load_case("review-today")
    help_ids = {item["id"] for item in case["helps"]}
    for record in load_records(DEMO_PATH):
        assert record["case"] == {"id": "review-today", "version": case["version"]}
        assert set(record["opened_helps"]) <= help_ids


# 저장된 복습들을 learn.add_review로 처음부터 다시 쌓아도 규칙 오류가 나지 않는다 (같은 차수 두 번 완료 등)
def test_demo_reviews_follow_learn_rules():
    for record in load_records(DEMO_PATH):
        rebuilt = copy.deepcopy(record)
        rebuilt["reviews"] = []
        for review in record["reviews"]:
            add_review(rebuilt, review["day"], review["result"])  # 규칙 위반이면 ValueError
        assert completed_days(rebuilt) == completed_days(record)


# 발표일(2026-12-24)에 오늘의 복습이 있고, 그중 밀린 복습이 하나 이상, 모두 끝낸 기록도 하나 이상 있다
def test_demo_has_due_overdue_and_finished_on_presentation_day():
    records = load_records(DEMO_PATH)
    due = due_reviews(records, PRESENTATION_DAY)
    assert due  # 오늘의 복습이 비어 있지 않다
    overdue = [
        (item["record"]["id"], day)
        for item in due
        for day, due_date in zip([1, 3, 7], review_due_dates(item["record"]))
        if day in item["days"] and due_date < PRESENTATION_DAY
    ]
    assert overdue  # 예정일이 지난 복습이 하나 이상
    assert any(sorted(completed_days(record)) == [1, 3, 7] for record in records)  # 모두 끝낸 기록


# 단원 시도 예시(demo/attempts.json)도 지금 규칙으로 읽히고, 있는 단원의 지금 판이어야 한다
def test_demo_attempts_match_saved_shape():
    attempts = read_attempts(DEMO_PATH.parent / "attempts.json")  # 시연 계정에 넣을 때 쓰는 함수 그대로
    assert {attempt.independent_result for attempt in attempts} == {"pass", "fail"}
    for attempt in attempts:
        assert load_lesson(attempt.lesson_id).version == attempt.lesson_version
        assert attempt.created_at.date() <= PRESENTATION_DAY
        assert attempt.explanation_before.startswith("[시연용 예시]")  # 실제 학습자의 기록으로 보이지 않게
