from prometheus_mind.cases import load_case, CaseNotFoundError, CaseFileError
import pytest
import prometheus_mind.cases
import json  # 실제 사례를 읽어 한 곳만 바꾼 파일을 만든다
from pathlib import Path

CASES_DIR_REAL = prometheus_mind.cases.CASES_DIR  # 바꿔치기 전의 진짜 사례 폴더


#load_case가 정상적으로 작동하고, 맞는 파일인지
def test_load_case_returns_real_case():
    case = load_case("review-today")
    assert case["id"] =="review-today"

# 없는 사례를 불러오라고 하면, load_case는 "찾을 수 없음" 오류를 낸다.
def test_load_case_raises_not_found_for_missing_case():
    with pytest.raises(CaseNotFoundError):
        load_case("no-such-case")

# Json이 깨졌으면 CaseFileError 
def test_load_case_raises_file_error_for_broken_json(tmp_path, monkeypatch):
    (tmp_path / "broken.json").write_text("{ 깨진", encoding="utf-8")       #임시 풀더에 깨진 파일을 만든다.
    monkeypatch.setattr(prometheus_mind.cases, "CASES_DIR", tmp_path)       #사례 풀더를 임시 풀더로 바꿔치기
    with pytest.raises(CaseFileError):
        load_case("broken")

#JSON문법은 맞지만 사례 형식에 맞지 않는 파일을 읽으면 CaseFileError
def test_load_case_raises_file_error_for_invalid_case(tmp_path, monkeypatch):
    data = json.loads((CASES_DIR_REAL / "review-today.json").read_text(encoding="utf-8"))   # 실제 사례를 불러와서
    data["version"] = 0     # version 한 곳만 틀리게 바꾼다 (R8: 잘못된 곳은 하나만)
    (tmp_path / "invalid.json").write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(prometheus_mind.cases, "CASES_DIR", tmp_path)           #사례 풀더를 임시 풀더로 바꿔치기
    with pytest.raises(CaseFileError):
        load_case("invalid")


# 파일을 열 수 없으면(권한 없음, 같은 이름의 폴더 등) CaseFileError (PR #46 리뷰 R1)
def test_load_case_raises_file_error_for_unreadable_file(tmp_path, monkeypatch):
    (tmp_path / "folder.json").mkdir()      # 파일 대신 같은 이름의 폴더를 만든다. 읽으면 OSError (윈도우는 PermissionError, 리눅스는 IsADirectoryError)
    monkeypatch.setattr(prometheus_mind.cases, "CASES_DIR", tmp_path)
    with pytest.raises(CaseFileError):
        load_case("folder")

# exists() 확인 직후 파일이 지워지면 CaseNotFoundError (R1)
def test_load_case_raises_not_found_when_file_disappears(monkeypatch):
    def vanished(self, *args, **kwargs):    # read_text를 "파일이 막 사라졌다"로 바꿔치기한다
        raise FileNotFoundError(self)
    monkeypatch.setattr(Path, "read_text", vanished)
    with pytest.raises(CaseNotFoundError):
        load_case("review-today")           # exists()는 True지만 읽는 순간 없어진 상황
