#pathlib에서 Path만 사용한다
from pathlib import Path
import json

#학습 기록을 저장할 파일 위치(my_data 풀더 안 records.json)
DEFAULT_PATH = Path("my_data")/"records.json"

# 기록 파일을 읽어 리스트로 돌려준다. 파일이 없으면 빈 리스트.
def load_records(path=DEFAULT_PATH):
    if not path.exists() :
        return []
    else: 
        #있다면 path파일을 json으로 출력한다 
        with open(path, encoding="utf-8") as f:
            return json.load(f)