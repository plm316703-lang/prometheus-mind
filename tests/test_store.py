#store.py의 load_records, save_record, update_record를 테스트를  
from prometheus_mind.store import load_records, save_record, update_record
from prometheus_mind.learn import new_record
import pytest



# 파일이 없으면 빈리스트를 돌려주는지 확인
def test_load_records_returns_empty_list_when_file_missing(tmp_path):
    result = load_records(tmp_path / "records.json")   #빈 임시 풀더 안의 없는 파일 
    assert result == []                                #빈 리스트여야 통과 

#저장한 기록을 다시 읽으면 그대로 나오는지 확인
def test_save_record_then_load_returns_it(tmp_path):
    path = tmp_path / "records.json"          #임시 풀더 안의 파일경로
    record = {"topic":"pytest배우기"}         #직접 값 대입(시험용)

    save_record(record, path)           #값 저장
    result = load_records(path)         #값 다시 읽기
    assert result == [record]           #저장한 기록 하나가 들어있어야 통과 

def test_failed_save_keeps_existing_records(tmp_path):
    path = tmp_path / "records.json"          #임시 풀더 안의 파일경로
    record = {"topic":"pytest배우기"}          #직접 값 대입(시험용)

    save_record(record, path)                  #값 저장 
         
    with pytest.raises(TypeError):
        save_record({"topic":"꺠진 기록", "bad":object()},path)

    result = load_records(path)                 #실패한 저장 뒤에 다시 읽기
    assert result ==[record]                    #첫 기록만 그대로 있어야 통과 

# 저장된 기록에 복습 결과를 붙여 다시 저장하면, 새로 추가되지 않고 같은 기록이 바뀌는지 테스트
def test_update_record_replaces_same_id_instead_of_adding(tmp_path):
    path = tmp_path / "records.json"          #임시 풀더 안의 파일경로
    record = new_record("리스트", "점프 투 파이썬")             # 월요일: 기록을 만들고 
    save_record(record, path)                                 #     파일에 저장

    record["reviews"].append(                                 # 화요일: 1일 차 복습 결과를 붙인다.
        {"day":1, "done_at":"2026-12-08T20:00:00+09:00","result" : "pass"}
    )
    update_record(record,path)                                # 바뀐 기록을 파일에 반영
    records=load_records(path)                                 # 수요일: 파일을 다시 읽는다.
    assert len(records) == 1                                  # 기록은 여전히 한건
    assert records[0]["id"] == record["id"]                   # 같은 기록이어야 한다
    assert len(records[0]["reviews"]) == 1                    # 복습 결과 한건이 파일에 남아 있어야 한다.
    
#파일에 없는 id의 기록으로 update_record를 부르면 막히고, 파일은 그대로 인지 확인 
def test_update_record_raises_when_id_not_found(tmp_path):
    path = tmp_path / "records.json"               #임시 풀더 안의 경로 
    saved = new_record("리스트", "점프 투 파이썬")   #사물함에 넣은 노트(A)
    save_record(saved,path)                        #사물함에 넣기

    other = new_record("반복문", "점프 투 파이썬")   #사물함의 넣지 않은 노트(D) 
    with pytest.raises(ValueError):                # 이 안에서 ValueError 나야 통과
        update_record(other, path)                 #D를 들고 update_record 심부름 보내기

    records = load_records(path)                   #사물함 줄을 다시 꺼내 보면
    assert len(records) == 1                       #노트가 여전히 1인지 확인