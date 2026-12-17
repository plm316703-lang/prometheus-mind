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
    except FileNotFoundError as e:      # exists() 확인 직후 파일이 지워진 경우: 결과적으로 없는 사례라서 404 쪽 (PR #46 리뷰 R1)
        raise CaseNotFoundError(case_id) from e
    except OSError as e:                # 권한 없음, 같은 이름의 폴더 등 파일을 열 수 없는 경우 (R1)
        raise CaseFileError(case_id) from e
    except(UnicodeDecodeError, json.JSONDecodeError, RecursionError) as e:   # 글자·JSON이 깨졌거나 너무 깊게 중첩된 경우
        raise CaseFileError(case_id) from e
    try:
        Case.model_validate(data)                               #검사
    except ValidationError as e:
        raise CaseFileError(case_id) from e
    return data