from prometheus_mind.models import HumanWriter #시험할 사람 작성자 모델


# 0010 형식에 맞는 사람 작성자는 모델이 받아들인다
def test_human_writer_accepts_valid_data():
    data = {"type": "human", "name": "plm316703-lang", "did": "사례·정답·기준과 이유 작성, 힌트 선택, 최종 확인"} # 사례 파일 authors의 사람 작성자 한명
    writer = HumanWriter.model_validate(data) # 딕셔너리를 검사해서 모델로 만든다. 
    assert writer.name == data["name"]    # 모델의 name 칸이 넣은 딕셔너리의 name 값과 같다
    