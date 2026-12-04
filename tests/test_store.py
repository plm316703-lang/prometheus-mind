#store.py의 load_records, save_record를 테스트를  
from prometheus_mind.store import load_records, save_record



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

