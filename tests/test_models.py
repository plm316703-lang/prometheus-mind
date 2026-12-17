from prometheus_mind.models import AiWriter, Case, CaseAnswer, CaseProblem, CaseQuestion, CaseRecord, HumanWriter, CaseSource, CaseHelp # 시험할 모델들
from pathlib import Path  # 실행 위치와 무관하게 사례 파일을 찾는다
import json  # 사례 파일(JSON)을 딕셔너리로 읽는다
from pydantic import ValidationError
from datetime import date
import pytest



# 0010 형식에 맞는 사람 작성자는 모델이 받아들인다
def test_human_writer_accepts_valid_data():
    data = {"type": "human", "name": "plm316703-lang", "did": "사례·정답·기준과 이유 작성, 힌트 선택, 최종 확인"} # 사례 파일 authors의 사람 작성자 한명
    writer = HumanWriter.model_validate(data) # 딕셔너리를 검사해서 모델로 만든다. 
    assert writer.name == data["name"]    # 모델의 name 칸이 넣은 딕셔너리의 name 값과 같다

#타입이 휴먼이 아니면 거부한다. 
def test_human_writer_rejects_other_type():
    data = {"type": "ai", "name": "plm316703-lang", "did": "사례·정답·기준과 이유 작성, 힌트 선택, 최종 확인"} # type이 "ai"인데 나머지 칸은 사람 모양인 잘못된 작성자
    with pytest.raises(ValidationError):    # 이 블록 안에서 ValidationError가 나야 통과
       HumanWriter.model_validate(data)     # type이 "ai"인 딕셔너리를 사람 작성자로 검사한다

def test_ai_writer_accepts_null_model():
    data = {"type": "ai", "service": "Claude", "model": None, "did": "질문 작성, 힌트 후보 제시, ..."}
    writer = AiWriter.model_validate(data)
    assert writer.service == data["service"]
    assert writer.model is None

# 사람과 AI 작성자가 섞인 질문을 받아들이고, 작성자마다 맞는 모델로 만든다
def test_case_question_accepts_mixed_writers():
    human = {"type": "human", "name": "plm316703-lang", "did": "질문 확인"}  # 사람 작성자: name이 있고 service·model은 없다
    ai = {"type": "ai", "service": "Claude", "model": None, "did": "질문 작성"}  # AI 작성자: JSON의 null은 파이썬에서 None
    data = {"question": "오늘 복습 목록에는 어떤 기록의 몇 일 차가 나와야 할까요?", "written_by": [human, ai]}  # 질문 하나 = 질문 글 + 작성자 목록
    question = CaseQuestion.model_validate(data)  # 질문 전체를 한 번에 검사한다 (안쪽 작성자들도 같이 검사됨)
    assert question.question == data["question"]  # 질문 글이 그대로 들어갔다
    assert isinstance(question.written_by[0], HumanWriter)  # 첫 번째 작성자는 type이 human이라 HumanWriter가 됐다
    assert isinstance(question.written_by[1], AiWriter)  # 두 번째 작성자는 type이 ai라 AiWriter가 됐다

# 올바른 기록 한 건을 넣으면, 모델이 거부하지 않고 받아들인다.
def test_case_record_accepts_valid_data():
    data = { "name": "B", "studied_on": "2026-12-08", "done_days": [1] }
    record = CaseRecord.model_validate(data)
    assert record.name == data["name"]
    assert record.studied_on == date(2026,12,8)

# done_days에 None이 섞인 기록은 거부한다.
def test_case_record_rejects_none_in_done_days():
    data = { "name": "B", "studied_on": "2026-12-08", "done_days": [1, None] }
    with pytest.raises(ValidationError):
        CaseRecord.model_validate(data)

#studied_on에 존재할수 없는 날짜 값을 넣어 거부하는지 테스트
def test_case_record_rejects_impossible_date():
    data = { "name": "B", "studied_on": "2026-13-45", "done_days": [1] }
    with pytest.raises(ValidationError):
        CaseRecord.model_validate(data)

# 올바른 문제를 받아들이고, 안쪽 조각들도 각자 맞는 모델로 만든다
def test_case_problem_accepts_valid_data():
    record = {"name": "B", "studied_on": "2026-12-08", "done_days": [1]}  # 기록 한 건
    ai = {"type": "ai", "service": "Claude", "model": None, "did": "질문 작성"}  # 질문 작성자
    question = {"question": "오늘 복습 목록에는 무엇이 나와야 할까요?", "written_by": [ai]}  # 질문 하나
    data = {
        "today": "2026-12-10",
        "rule": "복습은 공부한 날로부터 1일·3일·7일 뒤에 한다.",
        "records": [record],      # 기록 목록 (하나 이상)
        "questions": [question],  # 질문 목록
    }
    problem = CaseProblem.model_validate(data)  # 문제 전체를 검사한다 (안쪽 기록·질문·작성자도 같이 검사됨)
    assert problem.today == date(2026, 12, 10)  # today는 글자가 아니라 날짜 값으로 바뀌었다
    assert isinstance(problem.records[0], CaseRecord)  # 기록은 CaseRecord가 됐다
    assert isinstance(problem.questions[0], CaseQuestion)  # 질문은 CaseQuestion이 됐다

# 기록이 하나도 없는 문제는 풀 것이 없으므로 거부한다 (Field(min_length=1))
def test_case_problem_rejects_empty_records():
    ai = {"type": "ai", "service": "Claude", "model": None, "did": "질문 작성"}
    question = {"question": "오늘 복습 목록에는 무엇이 나와야 할까요?", "written_by": [ai]}
    data = {
        "today": "2026-12-10",
        "rule": "복습은 공부한 날로부터 1일·3일·7일 뒤에 한다.",
        "records": [],            # 빈 기록 목록: 이것만 잘못됐다
        "questions": [question],
    }
    with pytest.raises(ValidationError):  # 이 블록 안에서 ValidationError가 나야 통과
        CaseProblem.model_validate(data)

# 올바른 정답 한 칸을 받아들인다
def test_case_answer_accepts_valid_data():
    data = {"record": "A", "days": [1]}  # 정답 목록 전체가 아니라 그 안의 한 칸
    answer = CaseAnswer.model_validate(data)
    assert answer.record == data["record"]  # 기록 이름이 그대로 들어갔다
    assert answer.days == data["days"]  # 복습 일차 목록이 그대로 들어갔다

# 복습할 일차가 하나도 없는 정답 칸은 거부한다 (Field(min_length=1))
def test_case_answer_rejects_empty_days():
    data = {"record": "A", "days": []}  # 빈 일차 목록: 이것만 잘못됐다
    with pytest.raises(ValidationError):  # 이 블록 안에서 ValidationError가 나야 통과
        CaseAnswer.model_validate(data)

# 올바른 힌트 한칸을 받아들이고, source는 CaseSource가 된다. 
def test_case_help_accepts_valid_data():
    ai = {"type": "ai", "service": "Claude", "model": None, "did": "질문 작성"}
    source = {"title" : "네이버", "url": "https://www.naver.com"}
    data = {
        "id": "timedelta",
        "kind": "syntax",
        "text": "…설명…",
        "back_to_case": "…다시 사례로 돌아가게 하는 질문…",
        "example": "from datetime import date, timedelta\n…",
        "written_by": [ai],
        "source": source
    }
    help_ = CaseHelp.model_validate(data)
    assert isinstance(help_.source, CaseSource)

    
# 올바르지 않은 힌트 한칸을 받아들이고, ValidationError를 발생 시킴 
def test_case_help_rejects_unknown_kind():
    ai = {"type": "ai", "service": "Claude", "model": None, "did": "질문 작성"}
    source = {"title" : "네이버", "url": "https://www.naver.com"}
    data = {
        "id": "timedelta",
        "kind": "joke",
        "text": "…설명…",
        "back_to_case": "…다시 사례로 돌아가게 하는 질문…",
        "example": "from datetime import date, timedelta\n…",
        "written_by": [ai],
        "source": source
    }
    with pytest.raises(ValidationError):
        CaseHelp.model_validate(data)


# 실제 공개 사례 파일을 딕셔너리로 읽어 돌려준다 (테스트마다 새로 읽어서 서로 영향을 주지 않는다)
def load_case_data():
    path = Path(__file__).parents[1] / "cases" / "review-today.json"  # tests 폴더의 한 단계 위 = 저장소 맨 위
    return json.loads(path.read_text(encoding="utf-8"))  # Windows에서 한글이 깨지지 않게 utf-8로 읽는다

# 실제 사례 파일 전체를 받아들이고, 안쪽 조각들도 각자 맞는 모델로 만든다
def test_case_accepts_real_case_file():
    case = Case.model_validate(load_case_data())  # 사례 전체를 한 번에 검사한다 (지금까지 만든 모든 모델이 함께 검사됨)
    assert case.id == "review-today"
    assert case.problem.today == date(2026, 12, 10)  # 문제 속 오늘이 날짜 값으로 바뀌었다
    assert len(case.answer) == 2  # 정답 칸 2개
    assert len(case.helps) == 4  # 힌트 4개
    assert isinstance(case.helps[0].source, CaseSource)  # 가장 안쪽 조각까지 모델로 바뀌었다

# 사례 버전이 1보다 작으면 거부한다 (Field(ge=1))
def test_case_rejects_version_below_one():
    data = load_case_data()
    data["version"] = 0  # 버전 0: 이것만 잘못됐다
    with pytest.raises(ValidationError):  # 이 블록 안에서 ValidationError가 나야 통과
        Case.model_validate(data)

# 작성자 명단이 비어 있는 사례는 거부한다 (Field(min_length=1))
def test_case_rejects_empty_authors():
    data = load_case_data()
    data["authors"] = []  # 빈 작성자 명단: 이것만 잘못됐다
    with pytest.raises(ValidationError):
        Case.model_validate(data)

# help_writer 과 authors를 대조하여 확인
def test_case_rejects_help_writer_not_in_authors():
    data = load_case_data()
    stranger = {"type": "human", "name": "stranger", "did": "힌트 작성"} 
    data["helps"][0]["written_by"].append(stranger)
    with pytest.raises(ValidationError):
        Case.model_validate(data)
# 질문 작성자도 전체 명단과 대조한다: 명단에 없는 사람이 쓴 질문은 거부한다
def test_case_rejects_question_writer_not_in_authors():
    data = load_case_data()
    stranger = {"type": "human", "name": "stranger", "did": "질문 작성"}  # 명단(authors)에 없는 사람
    data["problem"]["questions"][0]["written_by"].append(stranger)  # 첫 번째 질문의 작성자 목록에만 넣는다
    with pytest.raises(ValidationError):
        Case.model_validate(data)

# AI는 서비스명으로 대조한다: 명단에 없는 서비스(Codex)가 쓴 힌트는 거부한다
def test_case_rejects_ai_service_not_in_authors():
    data = load_case_data()
    codex = {"type": "ai", "service": "Codex", "model": None, "did": "힌트 작성"}  # 명단의 AI는 Claude뿐이다
    data["helps"][0]["written_by"].append(codex)
    with pytest.raises(ValidationError):
        Case.model_validate(data)

# 명단에 있는 작성자라면 did·model이 명단과 달라도 받아들인다 (0010: 사람은 이름만, AI는 서비스명만 대조)
def test_case_accepts_writer_with_different_did_and_model():
    data = load_case_data()
    claude = {"type": "ai", "service": "Claude", "model": "claude-opus-5-5", "did": "힌트 예시 추가"}  # 서비스명은 명단과 같다
    data["helps"][0]["written_by"].append(claude)
    case = Case.model_validate(data)
    assert len(case.helps[0].written_by) == 3  # 원래 2명 + 추가한 1명


# 정수 칸은 "1"·True처럼 정수로 바꿀 수 있는 값도 거부한다 (PR #46 리뷰 R2)
# 검사는 바꿔서 통과시키는데 load_case는 원본을 돌려주므로, 바꿔 주면 "1"이 그대로 API로 나간다
@pytest.mark.parametrize("bad_version", ["1", True, 1.0])   # 문자열, 불리언, 실수: 하나씩 따로 시험한다
def test_case_rejects_non_int_version(bad_version):
    data = load_case_data()
    data["version"] = bad_version   # version 한 곳만 바꾼다
    with pytest.raises(ValidationError):
        Case.model_validate(data)

@pytest.mark.parametrize("bad_day", ["1", True, 1.0])
def test_case_rejects_non_int_answer_day(bad_day):
    data = load_case_data()
    data["answer"][0]["days"] = [bad_day]   # 첫 정답 칸의 일차 한 곳만 바꾼다
    with pytest.raises(ValidationError):
        Case.model_validate(data)

@pytest.mark.parametrize("bad_day", ["1", True, 1.0])
def test_case_rejects_non_int_done_day(bad_day):
    data = load_case_data()
    data["problem"]["records"][0]["done_days"] = [bad_day]   # 첫 기록의 이미 한 일차 한 곳만 바꾼다
    with pytest.raises(ValidationError):
        Case.model_validate(data)

# 질문·힌트에는 작성자가 한 명 이상 있어야 한다 (R4). 빈 목록이면 명단 대조를 0번 하고 통과해 버린다
def test_case_rejects_question_without_writer():
    data = load_case_data()
    data["problem"]["questions"][0]["written_by"] = []   # 첫 질문의 작성자만 비운다
    with pytest.raises(ValidationError):
        Case.model_validate(data)

def test_case_rejects_help_without_writer():
    data = load_case_data()
    data["helps"][0]["written_by"] = []   # 첫 힌트의 작성자만 비운다
    with pytest.raises(ValidationError):
        Case.model_validate(data)
