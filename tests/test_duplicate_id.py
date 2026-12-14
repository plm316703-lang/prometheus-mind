import json  # 중복이 이미 생긴 파일을 준비한다.
from concurrent.futures import ThreadPoolExecutor  # 동시에 들어오는 저장 요청을 만든다.
from threading import Barrier  # 두 요청을 같은 시점에 출발시킨다.

import pytest  # 중복 오류를 확인한다.

from prometheus_mind.learn import new_record  # 실제 형식의 기록을 만든다.
from prometheus_mind.store import load_records, save_record, update_record, DuplicateRecordError  # 저장 결과를 검사한다.


def test_save_record_rejects_same_id_twice(tmp_path):  # 같은 기록을 두 번 저장하는 문제를 재현한다.
    path = tmp_path / "records.json"  # 개인 파일을 건드리지 않는다.
    record = new_record("복습", "원본")  # 새 ID를 만든다.
    save_record(record, path)  # 첫 저장은 성공한다.
    before = path.read_bytes()  # 첫 저장 결과를 보관한다.
    with pytest.raises(ValueError, match="중복"):  # 동일한 ID의 두 번째 저장은 거부한다.
        save_record(record, path)  # 같은 객체를 다시 보낸다.
    assert path.read_bytes() == before  # 파일은 한 건인 상태 그대로다.
    assert record["revision"] == 1  # 제출한 기록의 번호도 유지한다.


def test_save_record_rejects_parallel_requests_with_same_id(tmp_path):  # 같은 ID가 동시에 들어온다.
    path = tmp_path / "records.json"  # 두 요청이 파일을 공유한다.
    record = new_record("복습", "처음")  # 공통 ID를 준비한다.
    start = Barrier(2, timeout=5)  # 두 요청이 준비될 때까지 기다린다.

    def submit(note):  # 서로 다른 내용으로 같은 ID를 제출한다.
        candidate = {**record, "source_note": note}  # 요청별 사본을 만든다.
        start.wait()  # 함께 출발한다.
        try:  # 한 요청만 성공해야 한다.
            save_record(candidate, path)  # 공통 저장 함수를 호출한다.
        except ValueError as error:  # 중복으로 거절한 요청을 검사한다.
            assert "중복" in str(error)  # 다른 오류를 성공으로 세지 않는다.
            assert "revision" not in candidate  # 실패한 요청은 번호를 받지 않는다.
            return None  # 실패한 요청을 구분한다.
        return candidate  # 저장된 사본을 돌려준다.

    with ThreadPoolExecutor(max_workers=2) as pool:  # 두 요청을 병렬로 보낸다.
        results = list(pool.map(submit, ["A", "B"]))  # 두 결과를 기다린다.
    assert results.count(None) == 1  # 정확히 한 요청만 거절한다.
    assert load_records(path) == [item for item in results if item is not None]  # 성공한 한 건만 남긴다.


@pytest.mark.parametrize("count", [2, 3])  # 두 건을 초과하는 경우도 확인한다.
def test_update_record_rejects_ambiguous_id(tmp_path, count):  # 대상이 여러 건이면 선택하지 않는다.
    path = tmp_path / "records.json"  # 임시 파일을 사용한다.
    record = {**new_record("복습", "원본"), "revision": 1}  # 첫 번째 사본과 번호가 같다.
    copies = [{**record, "revision": n} for n in range(1, count + 1)]  # 같은 ID에 다른 번호도 섞는다.
    original = json.dumps(copies).encode()  # 손상된 파일의 원래 내용을 보관한다.
    path.write_bytes(original)  # 과거에 생긴 중복을 재현한다.
    record["topic"] = "수정 시도"  # 첫 번째 사본에만 반영되는 오류를 확인한다.
    with pytest.raises(DuplicateRecordError, match="중복"):  # 번호가 맞아도 대상이 모호하면 거부한다.
        update_record(record, path)  # 중복 ID로 갱신한다.
    assert path.read_bytes() == original  # 자동으로 삭제하거나 덮어쓰지 않는다.
    assert record["revision"] == 1  # 실패한 갱신은 수정 번호를 올리지 않는다.


def test_update_record_allows_unique_id_among_other_duplicates(tmp_path):  # 무관한 ID의 중복은 별개다.
    path = tmp_path / "records.json"  # 임시 파일을 준비한다.
    other = new_record("중복", "다른 기록")  # 이미 중복된 ID다.
    path.write_text(json.dumps([other, other]), encoding="utf-8")  # 기존 중복 두 건을 둔다.
    target = new_record("유일", "수정 대상")  # 다른 ID를 만든다.
    save_record(target, path)  # 유일한 ID는 저장할 수 있다.
    update_record(target, path)  # 해당 ID의 갱신도 허용한다.
    assert target["revision"] == 2  # 정상 갱신은 번호를 올린다.
    assert load_records(path) == [other, other, target]  # 기존 중복은 그대로 보존한다.


# 같은 기록을 두번 저장하면 DuplicateRecordError가 나는지 
def test_save_record_raises_duplicate_error_for_same_id(tmp_path):
    path = tmp_path / "records.json"  # 개인 파일을 건드리지 않는다.
    record = new_record("복습", "원본")  # 새 ID를 만든다.
    save_record(record, path)  # 첫 저장은 성공한다.
    before = path.read_bytes()  # 첫 저장 결과를 보관한다.
    with pytest.raises(DuplicateRecordError, match="중복"):  # 동일한 ID의 두 번째 저장은 거부한다.
        save_record(record, path)  # 같은 객체를 다시 보낸다.
    assert path.read_bytes() == before  # 파일은 한 건인 상태 그대로다.
    assert record["revision"] == 1  # 제출한 기록의 번호도 유지한다.