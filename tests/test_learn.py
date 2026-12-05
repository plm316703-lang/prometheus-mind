from prometheus_mind.learn import new_record , add_question, set_exercise ,add_open_question   #테스트 함수 불러오기 
import pytest

#임시로 값을 넣어 제대로 저장되었는지 테스트 
def test_new_record_keeps_topic_and_source_note():
    result = new_record("for반복문","점프 투 파이썬")   #시험용 값으로 기록 한건을 만든다 
    assert result["topic"] == "for반복문"           #topic 칸을 꺼내서 넣은 값과 같은지
    assert result["source_note"] == "점프 투 파이썬"  #source_note 칸을 꺼내서 넣은 값과 같은지

# new_record 에 questions에 값이 제대로 들어갔는지 테스트
def test_add_question_appends_to_questions():
    record = new_record("for반목북", "점핑점핑")    #시험용 값으로 기록 한건
    add_question(record,"질문","설명","피드백")     #기록의 questions 칸에 묶음 하나를 붙인다
    assert record["questions"] ==  [        #add_question가 제대로 들어갔는지 확인 
    {"question": "질문", "answer": "설명", "feedback": "피드백"}
]

#new_record에 exercise에 값이 제대로 들어갔는지 테스트
def test_set_exercise_fills_exercise(): 
    record = new_record("for반목북", "점핑점핑")        #시험용 값으로 기록 한건
    set_exercise(record,"과제","기준", "pass", "메모")      #기록의 exercise 칸에 값을 대입
    assert record["exercise"] =={"task":"과제","expected":"기준","result":"pass","note":"메모"} #값 대입 들어갔는지 확인 

def test_set_exercise_rejects_invalid_result():
    record = new_record("for반목북", "점핑점핑")        #시험용 값으로 기록 한건
    with pytest.raises(ValueError):
            set_exercise(record, "과제", "기준", "통과함", "메모")   # 5개 모두 넘기고, result만 잘못된 값
    assert record["exercise"] is None


def test_add_open_question_appends_sentence():
    record = new_record("for반목북", "점핑점핑")        #시험용 값으로 기록 한건
    add_open_question(record,"range는 왜 끝 숫자를 빼지?")
    assert record["open_questions"] == ["range는 왜 끝 숫자를 빼지?"]