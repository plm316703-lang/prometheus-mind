#바깥에서 들어오는 데이터를 검사하는 pydantic모델모음(0013)
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator  # StrictInt: "1"·True·1.0 같은 값을 정수로 바꿔 주지 않고 거부하는 정수
# ConfigDict: 모델 설정(예: 모르는 칸 거부, /docs 예시)을 적는 도구
from typing import Literal
from datetime import date



class HumanWriter(BaseModel): #사람 작성자(0010 형식: type, name, did)
    type : Literal["human"]   #human값만 허용 됨
    name : str   #GitHub아이디 같은 이름
    did : str    #이 작성자가 한일 

class AiWriter(BaseModel): #AI 작성자
    type : Literal["ai"]     #"ai"값만 허용
    service : str           # 서비스 이름(예 : claude, codex)
    model : str | None      # 모델 이름. 확인되지 않으면 None으로 적는다 (0010). 칸 자체는 꼭 있어야 함
    did : str               # 이 AI가 한 일

class CaseQuestion(BaseModel):
    question : str                              #질문글
    written_by : list[HumanWriter | AiWriter] = Field(min_length=1)   # 작성자 목록, 사람또는 AI인지 구분. 작성자 없는 질문은 거부 (R4)

class CaseRecord(BaseModel):    #사례 문제 속 학습 기록 한 건 
    name : str
    studied_on : date
    done_days : list[StrictInt]                   # 이미 한 복습 일차. "1"이나 True를 정수로 바꿔 통과시키지 않는다 (PR #46 리뷰 R2)

class CaseProblem(BaseModel):    # 사례의 문제 부분
    today : date                 # 문제 속 "오늘". 기록의 studied_on과 같은 날짜 형식으로 검사한다
    rule : str                   # 복습 규칙 설명 글
    records : list[CaseRecord] = Field(min_length=1)   # 기록 목록. 기록이 하나도 없으면 풀 문제가 없으므로 거부한다
    questions : list[CaseQuestion]                     # 질문 목록. 한 개 한 개는 CaseQuestion 모양이어야 한다

class CaseAnswer(BaseModel):    # 정답 한칸 : 어떤 기록의 몇 일차를 오늘 복습해야 하는지 
    record : str                                  # 기록 이름 (problem.records의 name과 같은 값, 예: "A")
    days : list[StrictInt] = Field(min_length=1)  # "1"·True는 거부한다 (R2). 오늘 해야 할 복습 일차 목록. 하나도 없으면 정답 칸의 의미가 없으므로 거부한다

class CaseSource(BaseModel):
    title : str
    url : str

class CaseHelp(BaseModel):
    id : str
    kind : Literal["criterion", "syntax"]
    text : str
    back_to_case : str
    example : str | None
    written_by : list[HumanWriter | AiWriter] = Field(min_length=1)   # 작성자 없는 힌트는 거부 (R4)
    source : CaseSource


#공개 사례 파일 하나 전체 (0007, 0010)
class Case(BaseModel):
    id : str                                   # 사례 이름 (예: "review-today")
    version : StrictInt = Field(ge=1)          # 사례 버전. 1부터 시작하므로 0이나 음수는 거부한다. "1"·True도 거부 (R2)
    title : str                                # 화면에 보여 줄 사례 제목
    authors : list[HumanWriter | AiWriter] = Field(min_length=1)   # 사례 전체의 작성자 명단. 작성자 없는 공개 사례는 거부한다
    problem : CaseProblem                      # 문제 "하나"
    answer : list[CaseAnswer]                  # 정답 칸 목록. 오늘 복습할 것이 없는 사례도 있을 수 있어 빈 목록은 허용한다
    helps : list[CaseHelp]                     # 힌트 목록

    @model_validator(mode="after")      # 칸 검사가 모두 끝난 뒤, 칸끼리 대조하는 검사 (0010)
    def check_writers_in_authors(self):  # 질문·힌트의 작성자는 모두 전체 명단(authors)에 있어야 한다
        # [3·4번] 명단 정리: 사람은 이름만, AI는 서비스명만 대조하므로 그 값만 모은다 (did·model은 위치마다 달라도 된다)
        human_names = []    #명단에 있는 사람 목록
        ai_services = []    #명단에 있는 AI서비스명
        for writer in self.authors:
            if isinstance(writer, HumanWriter):
                human_names.append(writer.name)
            elif isinstance(writer, AiWriter):
                ai_services.append(writer.service)

        # [5번] 대조할 작성자 모으기: 질문마다, 힌트마다 그 작성자 목록을 (어디의 작성자인지 설명과 함께) 모은다
        places = []   # (위치 설명, 작성자 목록) 쌍의 목록
        for number, question in enumerate(self.problem.questions):   # enumerate: 몇 번째 질문인지 번호도 함께 꺼낸다
            places.append((f"질문 {number}", question.written_by))
        for help_ in self.helps:
            places.append((f"힌트 '{help_.id}'", help_.written_by))

        # [6·7번] 한 명씩 명단과 대조: 없으면 ValueError (Pydantic이 ValidationError로 바꿔 알린다)
        for place, writers in places:
            for writer in writers:
                if isinstance(writer, HumanWriter) and writer.name not in human_names:
                    raise ValueError(f"{place}의 작성자 '{writer.name}'이(가) 전체 명단(authors)에 없다")
                if isinstance(writer, AiWriter) and writer.service not in ai_services:
                    raise ValueError(f"{place}의 AI 작성자 '{writer.service}'이(가) 전체 명단(authors)에 없다")
        return self


# ---------------------------------------------------------------
# POST /api/records 요청·응답 모델 (0017 발표 준비, AI 작성)
# 요청 모델은 "화면이 보낼 수 있는 칸"만 정의한다. id·created_at·revision은 서버가 만들므로 칸이 없다.
# extra="forbid": 정의하지 않은 칸(예: id, revision)이 오면 무시하지 않고 422로 거부한다.
# 학습 규칙(결과 값, 작성자, 도움 ID 검사)은 learn.py 함수가 그대로 맡는다. 여기서는 모양만 검사한다.
# ---------------------------------------------------------------
CASE_ID_PATTERN = r"^[a-z0-9-]+$"  # 사례 ID 형식. GET /api/cases와 같다. "../" 같은 경로 문자가 파일 이름에 들어가지 못하게 막는다


class CaseRef(BaseModel):  # 기록이 푼 사례 (사례 ID와 버전)
    model_config = ConfigDict(extra="forbid")
    id : str = Field(pattern=CASE_ID_PATTERN, description="푼 사례의 ID (cases/ 폴더의 파일 이름, 예: review-today)")
    version : StrictInt = Field(ge=1, description="푼 사례의 버전. 현재 사례 파일의 version과 같아야 한다")


class QuestionIn(BaseModel):  # 질문 한 건: 질문 → 내 설명 → 받은 피드백 (학습 순환 ②③④)
    model_config = ConfigDict(extra="forbid")
    question : str = Field(description="받은 질문")
    answer : str = Field(description="AI 없이 내 말로 쓴 설명")
    feedback : str = Field(description="설명에 대해 받은 피드백")
    written_by : list[HumanWriter | AiWriter] | None = Field(
        default=None, min_length=1,
        description="질문 작성자 목록 (사람 또는 AI). 모르면 생략하거나 null. 빈 목록은 거부",
    )


class ExerciseIn(BaseModel):  # 응용 과제 한 개 (학습 순환 ⑤)
    model_config = ConfigDict(extra="forbid")
    task : str = Field(description="직접 풀어 본 과제")
    expected : str = Field(description="통과 기준 한 줄")
    result : Literal["pass", "fail"] = Field(description="직접 시험한 결과. pass 또는 fail만 허용")
    note : str = Field(description="풀이 메모")


class NewRecordRequest(BaseModel):  # 첫 학습(①~⑤)을 마친 기록 한 건을 저장해 달라는 요청
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={  # /docs의 "Try it out"에 미리 채워지는 예시
            "examples": [
                {
                    "topic": "오늘 복습할 기록 고르기",
                    "source_note": "cases/review-today.json, 점프 투 파이썬 날짜 계산",
                    "case": {"id": "review-today", "version": 1},
                    "questions": [
                        {
                            "question": "오늘 복습 목록에는 어떤 기록의 몇 일 차가 나와야 할까요?",
                            "answer": "A의 1일 차와 C의 1일 차예요. A는 1일 차 예정일(9일)이 지났는데 아직 안 했어요.",
                            "feedback": "맞아요. 밀린 복습도 오늘 목록에 들어간다는 점을 잘 짚었어요.",
                            "written_by": [{"type": "ai", "service": "Claude", "model": None, "did": "질문 작성"}],
                        }
                    ],
                    "opened_helps": ["overdue"],
                    "exercise": {
                        "task": "기록 목록과 오늘 날짜를 받아 복습할 차수를 돌려주는 함수 작성",
                        "expected": "사례 표를 넣으면 A의 [1], C의 [1]이 나온다",
                        "result": "pass",
                        "note": "timedelta로 예정일을 계산하고 zip으로 차수와 짝지었다",
                    },
                    "open_questions": ["시간대가 다른 두 컴퓨터에서 오늘 날짜가 다르면 어떻게 하지?"],
                }
            ]
        },
    )
    topic : str = Field(min_length=1, description="공부한 주제 (①)")
    source_note : str = Field(description="참고 자료 메모 (①)")
    case : CaseRef | None = Field(default=None, description="푼 사례. 사례 없이 공부했으면 생략하거나 null")
    questions : list[QuestionIn] = Field(min_length=1, description="질문·설명·피드백 목록 (②③④). 첫 학습을 마쳤으면 한 건 이상")
    opened_helps : list[str] = Field(default=[], description="연 도움 ID를 연 순서대로 (④). case가 있어야 하고, 그 사례에 있는 ID만 허용")
    exercise : ExerciseIn = Field(description="응용 과제 (⑤). 첫 학습 완료에는 결과(result)가 꼭 필요하다 (MVP 4.2)")
    open_questions : list[str] = Field(default=[], description="아직 모르는 것")


class ReviewOut(BaseModel):  # 저장된 복습 한 건 (응답용)
    day : int = Field(description="복습 차수 (1·3·7)")
    done_at : str = Field(description="복습한 시각 (시간대 포함 ISO 8601)")
    result : Literal["pass", "fail", "skip"] = Field(description="복습 결과")


class QuestionOut(BaseModel):  # 저장된 질문 한 건 (응답용)
    question : str
    answer : str
    feedback : str
    written_by : list[HumanWriter | AiWriter] | None = Field(description="질문 작성자. 모르면 null")


class ExerciseOut(BaseModel):  # 저장된 과제 (응답용)
    task : str
    expected : str
    result : Literal["pass", "fail"]
    note : str


class SavedCaseRef(BaseModel):  # 저장된 사례 연결 (응답용)
    id : str
    version : int


class SavedRecord(BaseModel):  # 저장에 성공한 기록 한 건 (201 응답). 칸 이름과 뜻은 MVP 4.2와 같다
    id : str = Field(description="서버가 만든 기록 ID (UUID)")
    schema_version : int = Field(description="기록 구조 버전. 새 기록은 4")
    revision : int = Field(description="수정 번호. 처음 저장하면 1")
    created_at : str = Field(description="서버가 만든 시각 (시간대 포함 ISO 8601). 복습 기준일")
    topic : str
    source_note : str
    case : SavedCaseRef | None
    questions : list[QuestionOut]
    opened_helps : list[str]
    exercise : ExerciseOut
    reviews : list[ReviewOut] = Field(description="복습 목록. 새 기록은 빈 목록")
    open_questions : list[str]


# ---------------------------------------------------------------
# POST /api/records/{record_id}/reviews 요청 모델 (0017 발표 준비, AI 작성)
# 화면이 보낼 수 있는 칸은 차수(day)와 결과(result) 두 개뿐이다.
# done_at(복습한 시각)은 learn.add_review가 서버 시계로 만든다. 그래서 칸이 없고, 보내면 422다 (MVP M4).
# 같은 차수 중복, 완료 뒤 skip 같은 학습 규칙은 learn.add_review가 맡는다. 여기서는 모양만 검사한다.
# ---------------------------------------------------------------
class NewReviewRequest(BaseModel):  # 기록 한 건에 복습 결과 한 건을 덧붙여 달라는 요청
    model_config = ConfigDict(
        extra="forbid",  # done_at·revision 같은 정의하지 않은 칸은 422로 거부한다
        json_schema_extra={"examples": [{"day": 1, "result": "pass"}]},  # /docs의 "Try it out" 예시
    )
    # StrictInt: "1"·true·1.0을 1로 바꿔 주지 않는다 (0013의 day 엄격 검사). Literal[1, 3, 7]은 true·1.0을 통과시켜서 쓰지 않는다
    day : StrictInt = Field(
        json_schema_extra={"enum": [1, 3, 7]},  # /docs에 허용 값을 보여 준다 (실제 검사는 아래 check_day)
        description="복습 차수. 첫 학습한 날로부터 1·3·7일 차 중 하나",
    )
    result : Literal["pass", "fail", "skip"] = Field(
        description="AI 없이 다시 풀어 본 결과. skip(건너뜀)은 완료로 치지 않아 나중에 pass/fail을 낼 수 있다 (0008)",
    )

    @field_validator("day")  # day 칸의 정수 검사가 끝난 뒤 한 번 더 검사한다
    @classmethod
    def check_day(cls, value):  # 1·3·7이 아니면 422로 거부한다
        if value not in (1, 3, 7):
            raise ValueError("복습 차수는 1, 3, 7 중 하나여야 합니다.")
        return value
