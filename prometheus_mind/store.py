#pathlib에서 Path만 사용한다
from pathlib import Path
import json
import os #환경 변수를 읽는 기본 모듈


# 기록 파일을 읽어 리스트로 돌려준다. 파일이 없으면 빈 리스트.
def load_records(path=None):
    if path is None :
        path = default_path()
    if not path.exists() :
        return []
    # 파일이 있으면 JSON을 읽어 파이썬 리스트로 돌려준다
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# 기록 목록 전체를 파일에 안전하게 쓴다 (임시 파일에 먼저 쓰고 바꿔치기)
def write_records(records, path):
    #만일 풀더가 없다면 만든다.(이미 있으면 그냥 넘어감)
    path.parent.mkdir(parents=True, exist_ok=True)
    #임시 파일 경로: records.json -> records.json.tmp(같은 풀더)
    tmp = path.with_name(path.name + ".tmp")

    #진짜 파일 대신 임시 파일에 전부 쓴다. 쓰다가 오류가 나도 진짜 파일은 그대로 
    with open(tmp, "w", encoding="utf-8") as f:    #기존 기록을 지우고 새로쓰기 
        json.dump(records, f, ensure_ascii=False, indent=2)
    #끝까지 다 쓴 경우에만 여기 도착 -> 임시 파일을 진짜 파일 자리로 바꿔치기    
    tmp.replace(path)                                          

# 기록 하나를 파일에 추가로 저장한다. (기존 기록을 읽고 → 끝에 붙이고 → 전체를 다시 쓴다)
def save_record(record, path=None):
    if path is None :
        path = default_path()
    records = load_records(path)    #기존 기록 리스트를 불러온다.
    records.append(record)          #기존 기록 리스트 끝에 새 기록을 붙인다(아직 파일에는 안씀)
    write_records(records, path)    # 새 기록이 붙은 목록 전체를 파일에 쓴다
    

#기록하나를  파일에서 찾아 값을 교환한다. 
def update_record(record, path = None):
    if path is None :
        path = default_path()
    records = load_records(path)        #기존 기록 리스트를 불러온다.
    found = False                       #깃발(flag) 변수 · 같은 id를 찾았는지 표시하는 깃발 (출발할 땐 못 찾음)
    for i, old in enumerate(records):   #기존에 값을 꺼내 대입하기 위한 찾기
        if old["id"] == record["id"]:   #파일 속 기록의 ID가 바뀐 기록의 ID와 같으면 
            records[i] = record         #그자리에 record를 주입한다.
            found = True                # 같은 id를 찾았으니 깃발을 "찾음"으로 바꾼다
    if not found :                      # 끝까지 봤는데 못 찾았으면 파일을 쓰기 전에 멈춘다
        raise ValueError("파일에 같은 ID의 기록이 없습니다.")
    write_records(records, path)        # 바꿔 끼운 목록 전체를 파일에 쓴다


# 기록 파일 위치를 돌려준다 (환경 변수가 있으면 그 폴더, 없으면 저장소의 my_data)
def default_path():
    data_dir = os.environ.get("PROMETHEUS_DATA_DIR")              # 환경 변수를 읽는다 (없으면 None)
    if data_dir:                                                   # 값이 있으면
        path = Path(data_dir)                                      # 글자를 Path로 바꿔 담아 둔다 (아직 돌려주지 않음)
        if not path.is_absolute():                                 # 상대 경로면 (예: ./custom_data)
            path = Path(__file__).parent.parent / path             # 실행 위치가 아니라 저장소 폴더 기준으로 바꾼다
        return path / "records.json"                               # 그 폴더 / records.json
    return Path(__file__).parent.parent / "my_data" / "records.json"   # 없으면 저장소 / my_data / records.json
