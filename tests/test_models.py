from prometheus_mind.models import HumanWriter, AiWriter #시험할 사람 작성자 모델
from pydantic import ValidationError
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