#pathlib에서 Path만 사용한다
from pathlib import Path
from threading import Lock  # 한 프로세스의 저장 요청을 차례로 처리한다.
import json
import os #환경 변수를 읽는 기본 모듈


_file_lock = Lock()  # 읽기와 두 저장 함수가 같은 잠금을 사용한다.


class RecordConflictError(ValueError):  # 오래된 사본은 다른 입력 오류와 구분한다.
    """다른 사본이 먼저 저장되어 최신 기록을 다시 읽어야 한다."""

class DuplicateRecordError(ValueError):
    """같은 ID의 기록이 이미 저장되어 있다."""

class RecordFileError(Exception):  # 파일 손상은 요청 쪽 잘못(4xx)이 아니라 서버 쪽 문제(500)라서 ValueError가 아닌 Exception의 자식으로 둔다 (0014)
    """기록 파일 전체를 기록 목록으로 읽을 수 없다."""  # 몸통 = 설명 한 줄. 기능은 Exception에게 물려받는다

def _revision(record):  # 기록 형식 버전과 수정 번호를 구분한다.
    number = record.get("revision", 0)  # 번호가 없는 옛 기록은 0으로 비교한다.
    if type(number) is not int or number < 0:  # True나 1.0도 정수 번호로 받지 않는다.
        raise ValueError("수정 번호는 0 이상의 정수여야 합니다.")  # 잘못된 번호를 알린다.
    return number  # 원본을 바꾸지 않고 번호만 돌려준다.


# 기록 파일을 읽어 리스트로 돌려준다. 파일이 없으면 빈 리스트.
def load_records(path=None):
    if path is None :
        path = default_path()
    with _file_lock:  # Windows에서 파일을 교체하는 동안 읽기와 겹치지 않게 한다.
        return _read_records(path)  # 잠금을 잡은 상태에서 읽는다.


def _read_records(path):  # 이미 잠금을 잡은 함수끼리 공유하므로 다시 잠그지 않는다.
    if not path.exists() :
        return []
    # 파일이 있으면 JSON을 읽어 파이썬 리스트로 돌려준다
    try:
        with open(path, encoding="utf-8") as f:
            records = json.load(f)
    except(UnicodeDecodeError, json.JSONDecodeError) as e:      # 두 오류를 잡아 e에 담는다
        raise RecordFileError("문법, 인코딩 오류가 발생하였습니다.") from e # 손상 오류로 바꿔 알리고 원래 오류를 연결한다
    if not isinstance(records, list):
        raise RecordFileError("records는 리스트여야 합니다.")
    return records


# 기록 목록 전체를 파일에 안전하게 쓴다 (임시 파일에 먼저 쓰고 바꿔치기)
def _write_records(records, path):  # 잠금을 잡은 저장 함수에서만 호출한다.
    #만일 풀더가 없다면 만든다.(이미 있으면 그냥 넘어감)
    path.parent.mkdir(parents=True, exist_ok=True)
    #임시 파일 경로: records.json -> records.json.tmp(같은 풀더)
    tmp = path.with_name(path.name + ".tmp")

    #진짜 파일 대신 임시 파일에 전부 쓴다. 쓰다가 오류가 나도 진짜 파일은 그대로 
    with open(tmp, "w", encoding="utf-8") as f:    #기존 기록을 지우고 새로쓰기 
        json.dump(records, f, ensure_ascii=False, indent=2)
    #끝까지 다 쓴 경우에만 여기 도착 -> 임시 파일을 진짜 파일 자리로 바꿔치기    
    tmp.replace(path)                                          

def _matching_indices(records, record_id):  # 같은 ID를 가진 기록의 위치를 모두 찾는다.
    return [i for i, saved in enumerate(records) if saved.get("id") == record_id]  # 첫 건 뒤에 숨은 중복도 확인한다.


def save_record(record, path=None):  # 새 기록 한 건을 목록 끝에 추가한다.
    if path is None:  # 따로 지정한 경로가 없으면
        path = default_path()  # 설정된 기록 파일을 사용한다.
    with _file_lock:  # 읽기부터 파일 교체까지 다른 저장을 기다리게 한다.
        records = _read_records(path)  # 직전 요청이 저장한 목록을 읽는다.
        if "id" in record and _matching_indices(records, record["id"]):  # 잠금 안에서 이미 저장된 ID인지 확인한다.
            raise DuplicateRecordError("중복 ID입니다. 이미 저장된 기록입니다.")  # 파일과 제출한 기록을 그대로 둔다.
        records.append({**record, "revision": 1})  # 첫 번호를 붙인 사본으로 저장을 준비한다.
        _write_records(records, path)  # 쓰기가 실패하면 다음 줄로 넘어가지 않는다.
        record["revision"] = 1  # 성공한 뒤에만 호출자가 가진 기록에도 번호를 붙인다.


def update_record(record, path=None):  # 읽었던 번호가 아직 최신일 때만 같은 기록을 바꾼다.
    if path is None:  # 따로 지정한 경로가 없으면
        path = default_path()  # 설정된 기록 파일을 사용한다.
    with _file_lock:  # 번호 비교와 쓰기 사이에 다른 요청이 끼어들지 못하게 한다.
        records = _read_records(path)  # 잠금을 얻은 다음 최신 목록을 읽는다.
        matches = _matching_indices(records, record["id"])  # 요청한 ID의 개수부터 확인한다.
        if not matches:  # 없는 ID는 새로 추가하지 않는다.
            raise ValueError("파일에 같은 ID의 기록이 없습니다.")  # 기존 오류를 유지한다.
        if len(matches) > 1:  # 수정 번호가 일치해도 대상을 확정할 수 없다.
            raise DuplicateRecordError("중복 ID가 있어 수정할 기록을 정할 수 없습니다.")  # 원본을 보존한다.
        index = matches[0]  # 한 건만 있을 때 그 위치를 사용한다.
        current = _revision(records[index])  # 파일에 있는 최신 번호를 확인한다.
        if _revision(record) != current:  # 수정하려는 사본과 최신 번호가 다르면
            raise RecordConflictError("기록이 변경되었습니다. 최신 기록을 다시 읽어 주세요.")  # 덮어쓰기를 막는다.
        next_number = current + 1  # 성공할 경우에 사용할 번호를 계산한다.
        records[index] = {**record, "revision": next_number}  # 새 번호가 붙은 사본을 준비한다.
        _write_records(records, path)  # 기존 파일을 새 목록으로 교체한다.
        record["revision"] = next_number  # 성공한 뒤에만 호출자의 번호도 갱신한다.


# 기록 파일 위치를 돌려준다 (환경 변수가 있으면 그 폴더, 없으면 저장소의 my_data)
def default_path():
    data_dir = os.environ.get("PROMETHEUS_DATA_DIR")              # 환경 변수를 읽는다 (없으면 None)
    if data_dir:                                                   # 값이 있으면
        path = Path(data_dir)                                      # 글자를 Path로 바꿔 담아 둔다 (아직 돌려주지 않음)
        if not path.is_absolute():                                 # 상대 경로면 (예: ./custom_data)
            path = Path(__file__).parent.parent / path             # 실행 위치가 아니라 저장소 폴더 기준으로 바꾼다
        return path / "records.json"                               # 그 폴더 / records.json
    return Path(__file__).parent.parent / "my_data" / "records.json"   # 없으면 저장소 / my_data / records.json
