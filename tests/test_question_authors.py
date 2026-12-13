import json  # 공개 사례와 옛 기록을 읽는다.
from pathlib import Path  # 실행 위치와 무관하게 사례 파일을 찾는다.

import pytest  # 여러 입력과 오류를 검사한다.

from prometheus_mind.learn import add_question, new_record  # 질문을 기록에 붙인다.
from prometheus_mind.store import load_records, save_record  # 실제 저장과 읽기를 검사한다.


def test_save_record_preserves_claude_credit_for_case_questions(tmp_path):  # 두 질문의 출처가 저장 뒤에도 남아야 한다.
    path = Path(__file__).parents[1] / "cases" / "review-today.json"  # 공개 사례를 찾는다.
    case = json.loads(path.read_text(encoding="utf-8"))  # 한글 질문을 읽는다.
    questions = case["problem"]["questions"]  # 질문 목록을 가져온다.
    assert case["version"] == 1 and len(questions) == 2  # 내용과 질문 수를 유지한다.
    record = new_record("복습", "사례")  # 새 학습 기록을 만든다.
    for item in questions:  # 두 질문을 모두 옮긴다.
        assert item["question"].strip()  # 질문이 비어 있으면 실패한다.
        add_question(record, item["question"], "답", "평가", written_by=item["written_by"])  # 출처도 전달한다.
    target = tmp_path / "records.json"  # 개인 파일과 분리한다.
    save_record(record, target)  # 기록을 디스크에 쓴다.
    saved = load_records(target)[0]  # 저장된 기록을 다시 읽는다.
    for item in saved["questions"]:  # 각 질문의 작성자를 확인한다.
        assert item["written_by"] == [{"type": "ai", "service": "Claude", "model": None, "did": "질문 작성"}]  # 모델은 미상이다.
    assert saved["questions"] == record["questions"]  # 질문 묶음 전체가 유지된다.
    assert saved["opened_helps"] == []  # AI 작성 자체는 도움 사용이 아니다.


def test_add_question_copies_writers():  # 공동 작성자 목록과 그 안의 값도 복사해야 한다.
    record = new_record("복습", "공동 작업")  # 빈 기록을 만든다.
    human = {"type": "human", "name": "learner", "did": "초안"}  # 사람이 초안을 썼다.
    ai = {"type": "ai", "service": "Claude", "model": "test-model", "did": "교정"}  # 모델을 아는 경우다.
    writers = [human, ai]  # 공동 작성 순서를 정한다.
    add_question(record, "질문", "답", "평가", writers)  # 두 기여를 함께 기록한다.
    expected = [human.copy(), ai.copy()]  # 당시 값을 따로 보관한다.
    ai["model"] = "changed"  # 원본 안의 값을 바꾼다.
    writers.clear()  # 원본 목록도 비운다.
    assert record["questions"][0]["written_by"] == expected  # 개인 기록에는 당시 정보가 남는다.


def test_add_question_stores_none_when_model_is_missing():  # 모델 이름은 생략해도 된다.
    record = new_record("복습", "서비스만 확인")  # 새 기록을 준비한다.
    writer = {"type": "ai", "service": "Claude", "did": "초안"}  # 확인된 정보만 입력한다.
    add_question(record, "질문", "답", "평가", [writer])  # 모델 없이 저장한다.
    assert record["questions"][0]["written_by"][0]["model"] is None  # 미상으로 남긴다.
    assert "model" not in writer  # 입력값을 직접 수정하지 않는다.


@pytest.mark.parametrize("writers", [  # 형식이 잘못된 예를 각각 검사한다.
    [], {}, [None],  # 빈 목록, 잘못된 목록과 항목을 거부한다.
    [{"type": "other", "did": "초안"}],  # 알 수 없는 유형이다.
    [{"type": "human", "name": " ", "did": "초안"}],  # 사람 이름이 없다.
    [{"type": "ai", "did": "초안"}],  # 서비스가 없다.
    [{"type": "ai", "service": "Claude", "did": " "}],  # 역할이 비어 있다.
    [{"type": "ai", "service": "Claude", "did": "교정", "model": 1}],  # 모델은 문자열이어야 한다.
])  # 잘못된 입력 목록을 닫는다.
def test_add_question_leaves_record_unchanged_for_invalid_writers(writers):  # 실패한 질문은 남기지 않는다.
    record = new_record("복습", "검증")  # 새 기록을 만든다.
    with pytest.raises(ValueError):  # 입력 오류를 예상한다.
        add_question(record, "질문", "답", "평가", writers)  # 잘못된 작성자를 전달한다.
    assert record["questions"] == []  # 질문을 붙이기 전에 검사를 끝낸다.


@pytest.mark.parametrize("version", [1, 2])  # 이전 두 형식을 확인한다.
def test_load_records_preserves_legacy_questions_without_writers(tmp_path, version):  # 읽을 때 출처를 만들어 내지 않는다.
    target = tmp_path / "records.json"  # 테스트 전용 경로다.
    old = {"schema_version": version, "questions": [{"question": "질문", "answer": "답", "feedback": "평가"}]}  # 옛 질문이다.
    original = json.dumps([old]).encode()  # 읽기 전 내용을 보관한다.
    target.write_bytes(original)  # 옛 기록을 준비한다.
    loaded = load_records(target)[0]  # 일반적인 방식으로 읽는다.
    assert loaded == old  # 작성자 칸을 추가하거나 버전을 올리지 않는다.
    assert target.read_bytes() == original  # 원본 파일도 그대로다.
