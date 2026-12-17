#바깥에서 들어오는 데이터를 검사하는 pydantic모델모음(0013)
from pydantic import BaseModel, Field, StrictInt, model_validator  # StrictInt: "1"·True·1.0 같은 값을 정수로 바꿔 주지 않고 거부하는 정수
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