from prometheus_mind.cases import load_case, CaseNotFoundError, CaseFileError
import pytest
import prometheus_mind.cases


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

#모델 검사에 실패하면 CaseFileError
def test_load_case_rises_file_error_for_incalid_case(tmp_path, monkeypatch):
    (tmp_path / "invalid.json").write_text('{"id": "invalid"}', encoding="utf-8")   #JSON문법은 맞지만 칸이 모자란 파일 생성
    monkeypatch.setattr(prometheus_mind.cases, "CASES_DIR", tmp_path)       #사례 풀더를 임시 풀더로 바꿔치기
    with pytest.raises(CaseFileError):
        load_case("invalid")
#JSON문법은 맞지만 사례 형식에 맞지 않는 파일을 읽으면 CaseFileError
def test_load_case_raises_file_error_for_invalid_case(tmp_path, monkeypatch):
    (tmp_path / "invalid.json").write_text('{"id": "invalid"}', encoding="utf-8")    #JSON문법은 맞지만 칸이 모자란 파일 생성
    monkeypatch.setattr(prometheus_mind.cases, "CASES_DIR", tmp_path)           #사례 풀더를 임시 풀더로 바꿔치기
    with pytest.raises(CaseFileError):
        load_case("invalid")