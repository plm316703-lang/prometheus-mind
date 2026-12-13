#store.py의 load_records, save_record, update_record를 테스트를  
from prometheus_mind.store import load_records, save_record, update_record, default_path
from prometheus_mind.learn import new_record
from pathlib import Path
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


#환경 변수가 없으면, 저장소에 my_data/records.json에 저장
def test_default_path_without_env(monkeypatch):
    monkeypatch.delenv("PROMETHEUS_DATA_DIR", raising=False) # 이 테스트 동안만 PROMETHEUS_DATA_DIR 없애기,  raising=False: 원래 없어도 오류 내지 말라는 뜻
    result = default_path()          # 실행: 기록 위치를 받는다
    assert result == Path(__file__).parent.parent / "my_data" / "records.json"   # 확인: 저장소/my_data/records.json 인가


# 환경 변수가 있으면, 그 폴더의 records.json을 기록 위치로 쓴다
def test_default_path_with_env(monkeypatch, tmp_path):
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", str(tmp_path))   # 준비: 환경 변수에 임시 폴더 주소를 넣는다
    result = default_path()                                    # 실행: 기록 위치를 받는다
    assert result == tmp_path / "records.json"                 # 확인: 임시 폴더/records.json 인가


# 환경 변수를 임시 폴더로 정해 두고, save_record(record)를 경로 없이 부르면 그 임시 폴더에 저장되는가
def test_save_record_without_path_uses_env_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", str(tmp_path))   # 준비: 기록 위치를 임시 폴더로
    record = new_record("dkdk", "fkfk")                        # 준비: 기록 하나
    save_record(record)                                        # 실행: 경로 없이 저장
    assert (tmp_path / "records.json").exists()                # 확인: 임시 폴더에 파일이 생겼나

# 환경 변수가 상대 경로면, 어디서 실행하든 저장소 기준으로 해석한다
def test_default_path_uses_repo_base_relative_env(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)                                  # 실행 위치를 저장소 밖의 임시 폴더로 옮김
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", "./custom_data")   # 환경 변수에 상대 경로를 넣음

    repo_root = Path(__file__).parent.parent                     # 이 테스트 파일에서 두 번 위로 = 저장소 폴더
    expected = repo_root / "custom_data" / "records.json"        # 저장소 기준의 올바른 기록 위치

    assert default_path() == expected                            # 실제 결과가 기대 위치와 같아야 통과


# 환경 변수가 빈 문자열이면, 없을 때처럼 저장소의 my_data를 쓴다 (저장소 맨 위에 records.json이 생기지 않게)
def test_default_path_empty_env_uses_my_data(monkeypatch):
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", "")                # 준비: 환경 변수를 빈 문자열로
    result = default_path()                                      # 실행: 기록 위치를 받는다
    assert result == Path(__file__).parent.parent / "my_data" / "records.json"   # 확인: 저장소/my_data/records.json 인가
