#바깥에서 들어오는 데이터를 검사하는 pydantic모델모음(0013)
from pydantic import BaseModel
from typing import Literal

class HumanWriter(BaseModel): #사람 작성자(0010 형식: type, name, did)
    type: Literal["human"]   #human값만 허용 됨
    name: str   #GitHub아이디 같은 이름
    did: str    #이 작성자가 한일 

  