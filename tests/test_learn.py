from prometheus_mind.learn import set_case, new_record , add_review, open_help, add_question, set_exercise ,add_open_question,review_due_dates, pending_days, due_reviews    #테스트 함수 불러오기 
from datetime import datetime, date # created_at 문자열을 다시 datetime으로 읽을 때 쓴다, date : 기대 날짜 만들기 
from pathlib import Path #파일 위치 다루기 
import pytest   # pytest.raises(오류가 나는지 확인)를 쓰기 위해 가져온다
import copy #복사 모듈 가져오기
import json  #사례 json 파일을 파이썬 딕셔너리로 읽기 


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
    {"question": "질문", "answer": "설명", "feedback": "피드백", "written_by": None}  # 작성자를 모르면 미상으로 남긴다.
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


# 복습일자에 맞게 코드가 기록되는지 테스트 
def test_review_due_dates_returns_1_3_7_days_after():
    record = new_record("for반목북", "점핑점핑")
    record["created_at"] = "2026-12-07T23:30:00+09:00"  #시험용으로 시각을 고정한다. 
    due = review_due_dates(record)  #1·3·7일 뒤 날짜 3개를 계산해 받아 둔다

    assert due ==[date(2026,12,8),date(2026,12,10),date(2026,12,14)]        #고정 된 값 그 이후에 값들을 확인

#12-07에 만든 기록을 12-11에 보면, 지난 1·3일 차만 나오고 7일 차는 안 나오는지 테스트
def test_pending_days_returns_days_due_by_today():
    record = new_record("for반목북", "점핑점핑")         #시험용 값으로 기록 한건
    record["created_at"] = "2026-12-07T23:30:00+09:00"  #시험용으로 시각을 고정한다. 
    result = pending_days(record,date(2026,12,11))      #함수에 결과값을 담는다
    assert result ==[1,3]                   #그 값이 정상 되었는지 확인 

# 3일차 복습을 이미 했으면, 12-11에 볼 때 1일차만 나오는지 테스트
def test_pending_days_skips_done_reviews():
    record = new_record("for반목북", "점핑점핑")         #시험용 값으로 기록 한건
    record["created_at"] = "2026-12-07T23:30:00+09:00"  #시험용으로 시각을 고정한다. 
    record["reviews"].append({"day":3, "done_at":"2026-12-10T20:00:00+09:00", "result": "pass"}) # 3일 차 복습을 이미 한 것으로 만든다
    result = pending_days(record,date(2026,12,11))  # 12-11을 오늘로 정하고 남은 복습 차수를 받는다
    assert result ==[1] 	# 3일 차는 빠지고 1일 차만 남아야 통과


# 복습 차수를 기록 
def test_due_reviews_collects_only_records_with_pending_days():
    a = new_record("for반복문", "점프 투 파이썬")          # 기록 a
    a["created_at"] = "2026-12-07T23:30:00+09:00"         # 12-07 생성 → 12-11 기준 1·3일 차 남음

    b = new_record("while문", "점프 투 파이썬")            # 기록 b
    b["created_at"] = "2026-12-11T09:00:00+09:00"         # 오늘(12-11) 생성 → 아직 복습할 것 없음

    c = new_record("리스트", "점프 투 파이썬")             # 기록 c
    c["created_at"] = "2026-12-04T09:00:00+09:00"         # 12-04 생성 → 1·3·7일 차 모두 남음

    result = due_reviews([a,b,c], date(2026, 12, 11))   #12-11을 오늘로 정하고 오늘의 복습을 받는다.

    assert result == [                                    # b는 빠지고 a, c만 차수와 함께 있어야 통과
        {"record": a, "days": [1, 3]},
        {"record": c, "days": [1, 3, 7]},
    ]

def test_add_review_appends_one_review():
    record = new_record("for반복문", "점프 투 파이썬")   # 기록 한 건 만들기
    add_review(record, 1, "pass")                        # 1일차 복습을 pass로 붙이기

    assert len(record["reviews"]) == 1                   # reviews 리스트 안에 묶음이 1개
    assert record["reviews"][0]["day"] == 1              # 첫 번째 묶음의 day 칸 → 1
    assert record["reviews"][0]["result"] == "pass"      # 첫 번째 묶음의 result 칸 → "pass"
    assert "done_at" in record["reviews"][0] 

#add_review를 실행했을떄, 잘못된 값이면 막히고 reviews에 안 들어가는지 확인
def test_add_review_rejects_invalid_result():
    record = new_record("for반복문", "점핑점핑")     # 시험용 기록 한 건 만들기
    with pytest.raises(ValueError):                # 이 안에서 ValueError가 나야 통과
        add_review(record, 1 , "maybe")              # day는 정상(1), result만 잘못된 값("maybe")
    assert record["reviews"]  == []                   # 막혔으니 reviews는 여전히 빈 리스트여야 함

# 새로 만든 기록에는 "연 힌트 목록" 칸이 있고, 아직 연 힌트가 없으니 빈 리스트인지 확인
def test_new_record_has_empty_opened_helps():
    record = new_record("Len함수", "점프투 파이썬")   # 시험용 기록 한 건 만들기
    assert record["opened_helps"] == []             # opened_helps 칸이 빈 리스트여야 통과
    assert record["schema_version"] == 4  # 수정 번호를 사용하는 새 기록이다.


# 힌트를 두 개 열면, 연 순서대로 opened_helps에 남는지 확인
def test_open_help_keeps_opened_order():
    record = new_record("Len함수", "점프투 파이썬")   # 시험용 기록 한 건 만들기
    set_case(record, "review-today", 1)              # 기록을 review-today v1에 연결
    case = {                                         # 테스트용 가짜 사례 (검사에 필요한 칸만)
        "id": "review-today",
        "version": 1,
        "helps": [
            {"id": "due-today"},
            {"id": "timedelta"},
        ],
    }
    open_help(record, "due-today", case)             #open_help로 "due-today" 열기 
    open_help(record, "timedelta", case)             #open_help로 "timedelta" 열기
    assert record["opened_helps"] ==["due-today", "timedelta"] # 연 순서 그대로 남아야 통과

# 새로 만든 기록은 아직 어느 사례와도 연결되지 않았으니, case칸이 None인지 확인 
def test_new_record_case_is_none():
    record = new_record("for반복문", "점프 투 파이썬")     #시험용 기록 한 건 만들기
    assert record["case"] is None               #case칸이 None인지 확인

# review-today 사례의 1번째 버전을 풀었다고 기록
def test_set_case_records_case_id_and_version():
    record = new_record("for반복문", "점프 투 파이썬")     #시험용 기록 한 건 만들기
    set_case(record, "review-today", 1)
    assert record["case"] =={"id": "review-today", "version":1} # case 칸에 ID와 버전이 묶여 들어가야 통과

#같은 복습 차수가 두 번 제출하면 막히고, 첫 결과가 그대로 남는지 테스트
def test_add_review_rejects_duplicate_day():
    record = new_record("for반복문", "점핑점핑")     # 시험용 기록 한 건 만들기
    add_review(record, 1, "fail")                   # 1일차 복습을 fail 붙히기 
    before = copy.deepcopy(record["reviews"])       # 첫 복습 직후의 reviews를 통째로 떼어 둔다 (안의 딕셔너리까지)
    with pytest.raises(ValueError):                 # ValueError이 나야 패스
        add_review(record, 1, "pass")               # 같은 1일 차를 pass로 다시 제출
    assert record["reviews"] == before              # 기존 reviews와 before의 review가 같은가

#1일차 복습을 skip이 되는지 확인
def test_add_review_accepts_skip():
    record = new_record("for반복문", "점핑점핑")     # 시험용 기록 한 건 만들기
    add_review(record, 1, "skip")                   # 1일차 복습을 skip 붙히기 
    assert len(record["reviews"]) == 1              # reviews몪음이 1개인지
    assert record["reviews"][-1]["result"] =="skip"               # reviews가 skip인지 


# 이번에는 skip을 하고 pass가 되는지 
def test_add_review_allows_result_after_skip():
    record = new_record("foe반복문", "점핑점핑")
    add_review(record, 1, "skip")                   # 1일차 복습을 skip 붙히기 
    add_review(record, 1, "pass")                   # 1일차 복습을 pass 붙히기
    assert len(record["reviews"]) == 2              # reviews가 2건인지
    assert record["reviews"][-1]["result"] == "pass" # result의 마지막 묶음이 pass인지 

# 1일 차를 skip해도, 12-11에 볼 때 1일차가 계속 남는지 테스트
def test_pending_days_keeps_skipped_day():
    record = new_record("for반목북", "점핑점핑")         #시험용 값으로 기록 한건
    record["created_at"] = "2026-12-07T23:30:00+09:00"  #시험용으로 시각을 고정한다.
    record["reviews"].append({"day" : 1 , "done_at":"2026-12-08T20:00:00+09:00","result":"skip"}) #1일 차를 skip한 것으로 만든다. 
    result = pending_days(record, date(2026,12,11))
    assert result ==[1,3]

# 같은 차수에 skip은 여러번 되고, fail로 닫힌뒤에는 skip도 막히는지 
def test_add_review_skip_sequence():
    record = new_record("foe반복문", "점핑점핑")
    add_review(record, 1, "skip")                   # 1일차 복습을 skip 붙히기 
    add_review(record, 1, "skip")                   # skip 여러번 되니까 막히면 안됨
    add_review(record, 1, "fail")                   # skip은 완료가 아니니까 막히면 안됨 -> 여기서 1일차가 닫힘
    before = copy.deepcopy(record["reviews"])       # skip, skip, fail 세 건을 통째로 떼어 둔다 (done_at까지)
    with pytest.raises(ValueError):                 # 이 안에서 ValueError가 나야 통과
        add_review(record, 1, "skip")               # fail로 닫힌 1일 차에 skip 제출 (막혀야 함)
    assert record["reviews"] == before              # 막힌 뒤에도 이력 세 건이 그대로인지


#  사례에 없는 도움 ID를 열면 막히고, opened_helps는 그대로인지 테스트
def test_open_help_rejects_unknown_help_id():
    record = new_record("foe반복문", "점핑점핑") 
    set_case(record, "review-today", 1)
    #테스트용 가짜 사례
    case ={
        "id": "review-today",
        "version": 1,
        "helps" : [
            {"id" : "overdue"},
            {"id" : "zip"}
        ],
    }
    with pytest.raises(ValueError):
        open_help(record, "like", case)
    assert record["opened_helps"] == []


# 기록과 다른 사례를 넘기면 막히고, opened_helps는 그대로인지 테스트
def test_open_help_rejects_other_case():
    record = new_record("for반복문", "점핑점핑")
    set_case(record, "review-today", 1)        # 기록은 review-today v1
    case = {
        "id": "review_yesterday",            # 기록과 다른 사례 ID
        "version": 1,
        "helps": [{"id": "zip"}],              # zip은 이 사례에 "있음"
    }
    with pytest.raises(ValueError):
        open_help(record, "zip", case)         # 도움 ID는 정상인데, 사례가 다름
    assert record["opened_helps"] == []


@pytest.fixture  # 두 테스트가 실제 사례 파일을 각각 새로 읽는다.
def review_today_case():  # 테스트용 공개 사례를 준비한다.
    path = Path(__file__).parents[1] / "cases" / "review-today.json"  # 실행 위치와 무관하게 파일을 찾는다.
    return json.loads(path.read_text(encoding="utf-8"))  # 한글 JSON을 읽는다.


def test_review_today_case_uses_uniform_author_format(review_today_case):  # 세 위치의 형식을 검사한다.
    from prometheus_mind.learn import _copy_writers  # 기존 작성자 검증 규칙을 테스트에서만 가져온다.

    case = review_today_case  # 공개 사례의 원본 값을 확인한다.
    assert case["version"] == 1  # 작성자 형식만 바꾸므로 사례 버전을 유지한다.
    assert len(case["helps"]) == 4  # 기존 힌트가 빠지지 않았는지 확인한다.
    items = case["problem"]["questions"] + case["helps"]  # 질문과 힌트를 함께 검사한다.
    groups = [case["authors"]] + [item["written_by"] for item in items]  # 전체 작성자도 포함한다.
    for writers in groups:  # 작성자 목록을 하나씩 확인한다.
        assert writers  # 이 사례에는 작성자 정보가 반드시 있어야 한다.
        assert _copy_writers(writers) == writers  # 검증과 복사 후에도 칸과 값이 같아야 한다.
        for writer in writers:  # 작성자별로 모델 출처를 확인한다.
            if writer["type"] == "ai" and writer["service"] == "Claude":  # 이 사례의 모델은 확인되지 않았다.
                assert writer["model"] is None  # 임의의 모델 이름을 넣지 않는다.


def test_review_today_case_lists_question_and_help_writers_in_authors(review_today_case):  # 작성자 명단을 대조한다.
    case = review_today_case  # 검사할 사례를 가져온다.
    names = {a["name"] for a in case["authors"] if a["type"] == "human"}  # 사람 이름만 모은다.
    services = {a["service"] for a in case["authors"] if a["type"] == "ai"}  # AI 서비스만 모은다.
    for item in case["problem"]["questions"] + case["helps"]:  # 질문과 힌트를 한 번에 확인한다.
        for writer in item["written_by"]:  # 각 기여자가 명단에 있는지 확인한다.
            if writer["type"] == "human":  # 사람은 이름을 비교한다.
                assert writer["name"] in names  # 등록된 사람이어야 한다.
            else:  # AI는 서비스 이름을 비교한다.
                assert writer["service"] in services  # 등록된 서비스여야 한다.


 # 사례 ID는 같고 버전만 다르면 막히는지 테스트
def test_open_help_rejects_other_version():
    record = new_record("for반복문", "점핑점핑")
    set_case(record, "review-today", 1)        # 기록은 review-today v1
    case = {
        "id": "review-today",                  # ID는 같음
        "version": 2,                          # 버전만 다름
        "helps": [{"id": "zip"}],
    }
    with pytest.raises(ValueError):
        open_help(record, "zip", case)
    assert record["opened_helps"] == []


# 사례가 연결되지 않은 기록(case = None)에서 도움을 열면 막히는지 테스트
def test_open_help_rejects_record_without_case():
    record = new_record("for반복문", "점핑점핑")   # set_case 안 부름 → case는 None
    case = {
        "id": "review-today",
        "version": 1,
        "helps": [{"id": "zip"}],
    }
    with pytest.raises(ValueError):
        open_help(record, "zip", case)
    assert record["opened_helps"] == []


#힌트를 연 뒤에는 다른 사례로 바꿀 수 없다(기존 사례 그대로 유지)
def test_set_case_rejects_other_case_after_help():
    record = new_record("주제", "메모")
    case = {"id": "review-today", "version": 1, "helps": [{"id": "zip"}]}  # 테스트용 작은 사례
    set_case(record, "review-today", 1)      # 사례 연결
    open_help(record, "zip", case)           # 힌트 하나 열기

    with pytest.raises(ValueError):               
        set_case(record, "other-case", 1)    # 다른 사례로 바꾸려고 함
    assert record["case"] == {"id": "review-today", "version": 1} 
    assert record["opened_helps"] == ["zip"]         

    # 힌트를 열기 전에는 다른 사례를 허용하는지 테스트 
def test_set_case_allows_other_case_before_help():
    record = new_record("주제", "메모")
    set_case(record, "review-today", 1)      # 사례 연결
    set_case(record, "other-case", 1)   #다른 사례로 연결하기
    assert record["case"] == {"id": "other-case", "version": 1}  

#힌트를 열었더라도, 같은 사례로 다시 연결 되는지 테스트
def test_set_case_allows_same_case_after_help():
    record = new_record("주제", "메모")
    case = {"id": "review-today", "version": 1, "helps": [{"id": "zip"}]}  # 테스트용 작은 사례
    set_case(record, "review-today", 1)      # 사례 연결
    open_help(record, "zip", case)          #힌트 하나 열기
    set_case(record, "review-today", 1)      # 같은 사례 재 연결
    assert record["case"] == {"id": "review-today", "version": 1}   #case 칸이 그대로 인지,.   
    assert record["opened_helps"] == ["zip"]   

# 옛 기록(schema 1, opened_helps 칸 없음)에도 사례를 연결할 수 있다
def test_set_case_allows_old_record_without_helps():
    record = new_record("주제", "메모")
    del record["opened_helps"]               # 옛 기록처럼 연 힌트 칸을 없앤다
    set_case(record, "review-today", 1)      # 사례 연결 (KeyError 없이 되어야 함)
    assert record["case"] == {"id": "review-today", "version": 1}


#힌트를 연 뒤 같은 ID의 다른 버전으로 바꿀려 하면 거부된다.
def test_set_case_rejects_other_version_after_help(): 
    record = new_record("주제", "메모")
    case = {"id": "review-today", "version": 1, "helps": [{"id": "zip"}]}  # 테스트용 작은 사례
    set_case(record, "review-today", 1)      # 사례 연결
    open_help(record, "zip", case)          #힌트 하나 열기
    with pytest.raises(ValueError):
        set_case(record, "review-today", 2) #다른 버전으로 변경
    assert record["case"] == {"id": "review-today", "version": 1}
    assert record["opened_helps"] == ["zip"]


#add_review를 실행했을떄, 복습 차수(1,3,7)을 제외한 다른 숫자가 들어가는지
def test_add_review_rejects_invalid_day():
    record = new_record("주제", "메모")  #시험용 기록 한건
    with pytest.raises(ValueError):
        add_review(record, 2, "pass")   #복습 차수가 "2"가 들어가면 오류
    assert record["reviews"] ==[]

#add_review를 실행했을때, day에 true를 넣으면 넘어가는지를 테스트 
def test_add_review_rejects_bool_invalid_day():
    record = new_record("주제", "메모")
    with pytest.raises(ValueError):
        add_review(record, True, "pass")
    assert record["reviews"] ==[]


#add_review를 실행했을때, day에 floatr값를 넣으면 넘어가는지를 테스트 
def test_add_review_rejects_float_invalid_day():
    record = new_record("주제", "메모")
    with pytest.raises(ValueError):
        add_review(record, 1.0, "pass")
    assert record["reviews"] ==[]

#add_review를 실행했을때, day에 str값을 넣으면 넘어가는지를 테스트 
def test_add_review_rejects_str_invalid_day():
    record = new_record("주제", "메모")
    with pytest.raises(ValueError):
        add_review(record, "1", "pass")
    assert record["reviews"] ==[]


@pytest.mark.parametrize("linked", [False, True])  # 원래 상태와 사례만 나중에 연결한 상태를 확인한다.
def test_open_help_rejects_legacy_record_without_history(linked):  # 도움 이력이 없는 옛 기록은 보존한다.
    record = {"schema_version": 1, "reviews": []}  # 버전 1에는 사례와 도움 이력 칸이 없었다.
    case = {"id": "review-today", "version": 1, "helps": [{"id": "zip"}]}  # 실제로 열 수 있는 도움을 준비한다.
    if linked:  # 사례를 연결해도 과거의 도움 이력은 알 수 없다.
        set_case(record, case["id"], case["version"])  # 사례만 연결된 상황을 만든다.
    before = copy.deepcopy(record)  # 도움을 열기 직전의 상태를 보관한다.
    with pytest.raises(ValueError, match="도움 이력"):  # 누락된 칸의 의미를 설명해야 한다.
        open_help(record, "zip", case)  # 유효한 도움을 요청한다.
    assert record == before  # 빈 목록이나 새 이력을 덧붙이지 않는다.


def test_open_help_rejects_missing_case_with_history_field():  # 도움 목록만 남은 기록도 안전하게 처리한다.
    record = {"opened_helps": []}  # 사례 칸이 누락된 상태를 만든다.
    case = {"id": "review-today", "version": 1, "helps": [{"id": "zip"}]}  # 유효한 사례를 준비한다.
    with pytest.raises(ValueError, match="사례"):  # 연결된 사례가 없음을 알린다.
        open_help(record, "zip", case)  # 사례 칸을 직접 읽어 키 오류가 나면 실패한다.
    assert record == {"opened_helps": []}  # 연결 정보와 이력을 임의로 바꾸지 않는다.
