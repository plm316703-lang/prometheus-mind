#pathlib에서 Path만 사용한다
from pathlib import Path
import json

#학습 기록을 저장할 파일 위치(my_data 풀더 안 records.json)
DEFAULT_PATH = Path("my_data") / "records.json"

# 기록 파일을 읽어 리스트로 돌려준다. 파일이 없으면 빈 리스트.
def load_records(path=DEFAULT_PATH):
    if not path.exists() :
        return []
    # 파일이 있으면 JSON을 읽어 파이썬 리스트로 돌려준다
    with open(path, encoding="utf-8") as f:
        return json.load(f)

# 기록 하나를 파일에 추가로 저장한다. (기존 기록을 읽고 → 끝에 붙이고 → 전체를 다시 쓴다)
def save_record(record, path=DEFAULT_PATH):
    records = load_records(path)    #기존 기록 리스트를 불러온다.
    records.append(record)          #기존 기록 리스트 끝에 새 기록을 붙인다(아직 파일에는 안씀)

    #만일 풀더가 없다면 만든다.(이미 있으면 그냥 넘어감)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:    #기존 기록을 지우고 새로쓰기 
        json.dump(records, f, ensure_ascii=False, indent=2)