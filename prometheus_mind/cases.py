#사례를 불러올떄, 예외 클래스 추가 및 정상 작동 확인 
import json
from pathlib import Path
from pydantic import ValidationError
from prometheus_mind.models import Case

class CaseNotFoundError(Exception):
    """요청한 사례파일이 없습니다."""

class CaseFileError(Exception):
    """사례 파일을 읽을 수 없거나 모델 검사에 실패했습니다."""

CASES_DIR = Path(__file__).parents[1] / "cases" # 사례 풀더 경로를 상수로 

def load_case(case_id):
    path = CASES_DIR / f"{case_id}.json"                    # 경로 만들기 
    if not path.exists():
        raise CaseNotFoundError(case_id)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))     #읽기
    except(UnicodeDecodeError, json.JSONDecodeError) as e:
        raise CaseFileError(case_id) from e
    try:
        Case.model_validate(data)                               #검사
    except ValidationError as e:
        raise CaseFileError(case_id) from e
    return data