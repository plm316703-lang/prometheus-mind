#바깥에서 들어오는 데이터를 검사하는 pydantic모델모음(0013)
from pydantic import BaseModel, Field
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
    written_by : list[HumanWriter | AiWriter]   # 작성자 목록, 사람또는 AI인지 구분

class CaseRecord(BaseModel):    #사례 문제 속 학습 기록 한 건 
    name : str
    studied_on : date
    done_days : list[int]

class CaseProblem(BaseModel):    # 사례의 문제 부분
    today : date                 # 문제 속 "오늘". 기록의 studied_on과 같은 날짜 형식으로 검사한다
    rule : str                   # 복습 규칙 설명 글
    records : list[CaseRecord] = Field(min_length=1)   # 기록 목록. 기록이 하나도 없으면 풀 문제가 없으므로 거부한다
    questions : list[CaseQuestion]                     # 질문 목록. 한 개 한 개는 CaseQuestion 모양이어야 한다

class CaseAnswer(BaseModel):    # 정답 한칸 : 어떤 기록의 몇 일차를 오늘 복습해야 하는지 
    record : str                                  # 기록 이름 (problem.records의 name과 같은 값, 예: "A")
    days : list[int] = Field(min_length=1)        # 오늘 해야 할 복습 일차 목록. 하나도 없으면 정답 칸의 의미가 없으므로 거부한다

class CaseSource(BaseModel):
    title : str
    url : str

class CaseHelp(BaseModel):
    id : str
    kind : Literal["criterion", "syntax"]
    text : str
    back_to_case : str
    example : str | None
    written_by : list[HumanWriter | AiWriter]
    source : CaseSource


#공개 사례 파일 하나 전체 (0007, 0010)
class Case(BaseModel):
    id : str                                   # 사례 이름 (예: "review-today")
    version : int = Field(ge=1)                # 사례 버전. 1부터 시작하므로 0이나 음수는 거부한다
    title : str                                # 화면에 보여 줄 사례 제목
    authors : list[HumanWriter | AiWriter] = Field(min_length=1)   # 사례 전체의 작성자 명단. 작성자 없는 공개 사례는 거부한다
    problem : CaseProblem                      # 문제 "하나"
    answer : list[CaseAnswer]                  # 정답 칸 목록. 오늘 복습할 것이 없는 사례도 있을 수 있어 빈 목록은 허용한다
    helps : list[CaseHelp]                     # 힌트 목록
