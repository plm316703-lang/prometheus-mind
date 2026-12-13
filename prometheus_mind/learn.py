#학습 기록 한건(딕셔너리)를 만들고 다루는 파일(화면 저장은 모름)
import uuid  #겹치지 않는 고유 번호(uuid)를 만드는 기본 모듈을 가져옴 
from datetime import datetime, timedelta #datetime 모듈 안의 datetime 도구만 가져온다 


#기록 한 건(딕셔너리)를 만드는 함수 
def new_record(topic, source_note):
    record_id = str(uuid.uuid4())   #고유 번호를 만들고-> 문자열로 바꿔서, record_id에 담는다.
    created_at= datetime.now().astimezone().isoformat() #지금 시각 + 내 컴퓨터의 시간 + 문자열로 변환(json에 저장 가능)
    return {
        "id" : record_id,               #기록만의 고유 번호
        "schema_version" : 4,           # 저장 시 수정 번호를 받는 형식이다 (0011).
        "created_at" : created_at,      #기록한 시간
        "topic":topic,                  #공부한 주제
        "source_note":source_note,      #참고자료 메모
        "questions" : [],               #질문, 답, 피드백 묶음 여러개 
        "exercise" : None,              # 과제 한개, 한 개만 들어갈 칸은 None
        "reviews" : [],                 #복습 결과 여러개 
        "open_questions" : [],          #아직 모르는 것들 
        "opened_helps" :[],             # 학습자가 실제로 연 힌트 ID 목록 (연 순서대로)
        "case" : None ,                 # 푼 사례 Id와 버전(사례 없이 만든 기록이면 None) 
        }


def _require_text(value, field):  # 작성자 정보의 필수 문자열을 검사한다.
    if not isinstance(value, str) or not value.strip():  # 글자가 없거나 공백뿐이면 거부한다.
        raise ValueError(f"작성자의 {field} 칸에 내용을 입력하세요.")  # 문제가 된 칸을 알려 준다.


def _copy_writers(written_by):  # 검사를 마친 작성자만 새 목록에 복사한다.
    if written_by is None:  # 작성자를 모르는 질문도 저장할 수 있다.
        return None  # 출처를 추측하지 않는다.
    if not isinstance(written_by, list) or not written_by:  # 알려진 작성자는 한 명 이상이어야 한다.
        raise ValueError("작성자는 한 명 이상의 목록으로 입력하세요.")  # 미상과 빈 목록을 구분한다.
    writers = []  # 원본과 분리된 목록을 만든다.
    for writer in written_by:  # 입력한 순서대로 검사한다.
        if not isinstance(writer, dict):  # 한 명의 정보는 딕셔너리로 받는다.
            raise ValueError("작성자 한 명의 정보는 딕셔너리여야 합니다.")  # 잘못된 형식을 알린다.
        kind = writer.get("type")  # 사람인지 AI인지 확인한다.
        did = writer.get("did")  # 질문 작성에 기여한 내용을 읽는다.
        _require_text(did, "did")  # 역할은 공통 필수 항목이다.
        if kind == "human":  # 사람은 이름으로 구분한다.
            _require_text(writer.get("name"), "name")  # 이름이 있는지 검사한다.
            writers.append({"type": kind, "name": writer["name"], "did": did})  # 새 사전에 사람 정보를 담는다.
        elif kind == "ai":  # AI는 서비스와 모델을 구분한다.
            _require_text(writer.get("service"), "service")  # 서비스 이름은 필수다.
            model = writer.get("model")  # 모델을 모르면 None으로 둔다.
            if model is not None:  # 입력한 모델만 검사한다.
                _require_text(model, "model")  # 빈 모델 이름은 거부한다.
            writers.append({"type": kind, "service": writer["service"], "model": model, "did": did})  # 당시 AI 정보를 복사한다.
        else:  # 지원하는 두 유형에 해당하지 않는다.
            raise ValueError("작성자 유형은 human 또는 ai여야 합니다.")  # 허용하는 유형을 알려 준다.
    return writers  # 모든 작성자가 유효할 때만 목록을 돌려준다.


# 질문과 작성자 정보, 학습자의 설명, 받은 피드백을 한 묶음으로 기록에 추가한다.
def add_question(record, question, answer, feedback, written_by=None):  # 기존 호출은 작성자 미상으로 받는다.
    item = {
        "written_by": _copy_writers(written_by),  # 질문을 붙이기 전에 작성자를 검사하고 복사한다.
        "question" : question,  #질문을 담는 칸
        "answer" : answer,      #내가 쓴 설명 담는칸
        "feedback" : feedback,   #피드백을 담는칸
    }
    record["questions"].append(item) #questions 리스트 끝에 item을 붙인다. 

#new_record의 exercise에 과제내용, 통과기록 한줄, 직접 시험 결과, 풀이내용 묶음으로 만들어 붙힌다.
def set_exercise(record, task, expected, result, note):
    # result 값에 pass와 fail이 없으면 오류를 내고 멈춘다 
    if result not in("pass","fail"):
        raise ValueError("결과는 'pass' 또는 'fail' 이어야 합니다.")
    exercise = {
            "task" : task,                  #과제내용
            "expected" : expected,          #통과기준 한줄
            "result" : result,              #직접 시험결과 
            "note" : note,                  #풀이 내용 
    }
    record["exercise"]=exercise     #exercise칸의 None을 과제 묶음으로 바꾼다

#"아직 모르는 것 한 문장을 기록의 open_questions 칸에 붙인다"
def add_open_question(record,question):
    #open_questions 리스트 끝에 그대로 붙인다
    record["open_questions"].append(question)

#완료된(skip이 아닌) 복습 차수 목록을 돌려준다.
def completed_days(record):
    done = []                               # 완료된 차수를 모을 빈 리스트
    for review in record["reviews"]:        # 복습 묶음을 하나씩 꺼낸다
        if review["result"] != "skip":      # skip은 완료가 아니므로 뺀다 (0008 5항)
            done.append(review["day"])      # 그 묶음의 차수(1·3·7)를 붙인다
    return done                             # 완료된 차수 목록을 돌려준다


#기록 하나의 복습 예정일 3개를 계산 
def review_due_dates(record):
    created = datetime.fromisoformat(record["created_at"]) # 문자열 → datetime으로 되돌린다
    start = created.date()      #시각은 버리고 날짜만 꺼낸다 
    oneday = start + timedelta(days=1)  #하루 뒤 날짜 
    threeday = start + timedelta(days=3) #3일 뒤 
    sevenday = start + timedelta(days= 7) #7일 뒤 
    return [oneday, threeday, sevenday]

#  기록 하나에서 예정일이 오늘이거나 지났고, 아직 하지 않은 복습 차수(1·3·7)를 찾는다
def pending_days(record, today):
    days =[]                                                    # 찾은 차수를 모을 빈 리스트
    done = completed_days(record)                               # 이미 완료한 차수 목록 (skip 제외)
    for day,due  in zip([1, 3, 7], review_due_dates(record)):   # 차수와 예정일을 짝지어 하나씩 꺼낸다
        if due <= today and day not in done:                    # 예정일이 오늘이거나 지났으면 그리고 done 안에 day가 없으면 
            days.append(day)                                    # 그 차수를 리스트에 붙인다
        
    return days # 반복문 통과후에 값을 돌려줌

#여러 기록 중 오늘 복습할 차수가 있는 기록만 모아 돌려준다
def due_reviews(records, today):
    result = []                                                     # 복습할 기록을 모을 빈 리스트 
    for record in records:                                          # 기록을 하나씩 꺼낸다.
        days = pending_days(record, today)                          # 그 기록에서 남은 복습 차수를 받는다
        if days:                                                    # 남은 차수가 하나라도 있으면
                result.append({"record":record, "days":days})       # 기록과 차수를 묶어서 붙인다.
    return result                                                   # 모든 결과를 돌려준다 

#복습 한번의 차수(day)와 결과(result)를 한 묶음으로 만들어 reviews끝에 붙인다. 
def add_review(record, day, result):
    # result가 pass, fail, skip 중 하나가 아니면 오류를 내고 멈춘다
    if result not in("pass", "fail","skip"):    
        raise ValueError("결과는 'pass' 또는 'fail' 또는 'skip' 이어야 합니다.")
    # 복습 차수는 int만 허용한다. True와 1.0은 값 비교에서 1과 같으므로(True == 1, 1.0 == 1) 자료형을 먼저 검사한다
    if type(day) != int:
        raise ValueError("복습 차수는 int값만 들어갈 수 있습니다.")
    # 복습 차수는 1·3·7일차만 있다
    if day not in(1, 3, 7):
        raise ValueError("복습 차수는 1, 3, 7 중 하나여야 합니다")
    done = completed_days(record)                       # 이미 완료한 차수 목록 (skip 제외)
    if day in done:                                     #이미 있는 기록인지 확인하고 ValueError로 보냄
        raise ValueError("이미 기록된 복습 차수입니다.")
    done_at= datetime.now().astimezone().isoformat()    #복습 시간 완료 시간 대입
    review = {
        "day" : day,                      # 몇일차 복습인지
        "done_at" : done_at,             # 복습 완료 시간 입력
        "result" : result,               # pass, fail, skip 중 하나
    }
    record["reviews"].append(review)     #reviews에 차수와 결과의 묶음을 추가한다. 


# 사례에 있는 도움 ID만 opened_helps에 연 순서대로 붙인다 (다시 연 것도 기록, 0007 1항)
def open_help(record, help_id, case):
    opened = record.get("opened_helps")  # 옛 기록은 도움 이력 칸이 없으므로 안전하게 조회한다.
    if not isinstance(opened, list):  # 정상적인 빈 목록과 이력을 알 수 없는 상태를 구분한다.
        raise ValueError("도움 이력을 기록할 수 없습니다. 새 학습 기록에서 도움을 열어 주세요.")  # 원본을 유지한다.
    if record.get("case") is None:  # 사례 칸이 없거나 아직 연결하지 않은 경우다.
        raise ValueError("기록에 연결된 사례가 없습니다.")  # 어떤 정보가 필요한지 알린다.
    if record["case"] != {"id": case["id"], "version": case["version"]}:  # 연결된 사례와 버전을 확인한다.
        raise ValueError("기록의 사례와 다른 사례입니다.")
    ids = []                                    #사례에 있는 도움 ID를 모을 빈 리스트
    for item in case["helps"]:                  #사례의 도움을 하나씩 꺼낸다
        ids.append(item["id"])                  #그 도움의 id를 ids에 붙인다
    if help_id not in ids:                      #열려는 ID가 사례에 없으면
        raise ValueError("이 사례에 없는 도움입니다.")   #막고 멈춘다 (opened_helps는 그대로)
    opened.append(help_id)  # 모든 검사를 통과한 도움만 원래 목록에 붙인다.

# 기록이 어느 사례의 몇 번째 버전을 푼 것인지 case 칸에 넣는다 (0007 2항)
def set_case(record, case_id, version):
    case = {
        "id" : case_id,             # 사례 ID (예: "review-today")
        "version" : version,        # 사례 버전 (정수, 1부터)
    }
    # 힌트를 연 뒤에는 다른 사례로 바꿀 수 없다 (연 힌트가 다른 사례 것처럼 남지 않게)
    # 옛 기록(schema 1)에는 opened_helps 칸이 없으므로 .get으로 꺼낸다 (없으면 None = 연 힌트 없음)
    if record.get("opened_helps") and record["case"] != case:
        raise ValueError("힌트를 연 뒤에는 다른 사례로 바꿀 수 없습니다.")
    record["case"] = case           # None이던 case 칸을 묶음으로 바꾼다

