from prometheus_mind.learn import new_record , add_question, set_exercise ,add_open_question   #테스트 함수 불러오기 
from datetime import datetime # created_at 문자열을 다시 datetime으로 읽을 때 쓴다
import pytest   # pytest.raises(오류가 나는지 확인)를 쓰기 위해 가져온다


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

# result에 pass/fail이 아닌 값을 넣으면 막히고, exercise는 그대로 None인지 테스트
def test_set_exercise_rejects_invalid_result():
    record = new_record("for반목북", "점핑점핑")        #시험용 값으로 기록 한건
    with pytest.raises(ValueError): # 이 안에서 ValueError가 나야 통과
            set_exercise(record, "과제", "기준", "통과함", "메모")   # 5개 모두 넘기고, result만 잘못된 값
    assert record["exercise"] is None   # 잘못된 값이 몰래 들어가지 않았는지 확인

# open_questions에 문장 하나가 그대로 붙는지 테스트
def test_add_open_question_appends_sentence():
    record = new_record("for반목북", "점핑점핑")        #시험용 값으로 기록 한건
    add_open_question(record,"range는 왜 끝 숫자를 빼지?")  # 기록의 open_questions 칸에 문장 하나를 붙인다
    assert record["open_questions"] == ["range는 왜 끝 숫자를 빼지?"]  	# 그 문장 하나가 든 리스트인지 확인

# created_at을 다시 datetime으로 읽었을 때 시간대 정보가 남아 있는지 테스트
def test_new_record_created_at_has_timezone(): 
    record = new_record("for반목북", "점핑점핑")
    created = datetime.fromisoformat(record["created_at"]) # 문자열 → datetime으로 되돌린다
    assert created.tzinfo is not None     # 시간대 정보(+09:00)가 있어야 통과