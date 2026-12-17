#바깥에서 들어오는 데이터를 검사하는 pydantic모델모음(0013)
from pydantic import BaseModel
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