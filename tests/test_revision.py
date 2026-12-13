import json  # 옛 기록을 그대로 준비한다.
from concurrent.futures import ThreadPoolExecutor  # 여러 요청을 동시에 실행한다.
from threading import Barrier  # 두 요청의 출발 시점을 맞춘다.

import pytest  # 실패와 여러 입력을 검사한다.

from prometheus_mind import store  # 저장 함수와 충돌 오류를 사용한다.
from prometheus_mind.learn import add_review, new_record  # 실제 복습 상황을 만든다.


@pytest.mark.parametrize("day", [3, 7])  # 같은 차수와 다른 차수 모두 옛 사본은 거부한다.
def test_update_record_rejects_stale_copy(tmp_path, day):  # 첫 화면의 결과가 지워지면 안 된다.
    path = tmp_path / "records.json"  # 개인 기록과 분리한다.
    first = new_record("복습", "첫 화면")  # 첫 화면의 기록을 만든다.
    store.save_record(first, path)  # 최초 저장으로 번호를 받는다.
    second = store.load_records(path)[0]  # 두 번째 화면이 사본을 읽는다.
    add_review(first, 3, "fail")  # 먼저 실패를 기록한다.
    store.update_record(first, path)  # 첫 화면의 결과를 저장한다.
    before = path.read_bytes()  # 저장된 원본을 보관한다.
    add_review(second, day, "pass")  # 옛 사본으로 다른 결과를 제출한다.
    with pytest.raises(store.RecordConflictError):  # 충돌을 구분해서 알린다.
        store.update_record(second, path)  # 늦은 저장을 시도한다.
    assert path.read_bytes() == before  # 먼저 저장한 파일을 그대로 둔다.
    assert second["revision"] == 1  # 실패한 사본은 최신 번호를 받지 않는다.
    latest = store.load_records(path)[0]  # 충돌 후 최신본을 다시 읽는다.
    assert latest == first and first["revision"] == 2  # 첫 화면도 새 번호를 받았다.
    add_review(latest, 7, "pass")  # 아직 비어 있는 차수를 기록한다.
    store.update_record(latest, path)  # 최신 사본으로 다시 저장한다.
    assert store.load_records(path)[0]["revision"] == 3  # 성공할 때마다 한 번씩 증가한다.


@pytest.mark.parametrize("version", [1, 2, 3])  # 번호가 없던 세 형식을 검사한다.
def test_update_record_numbers_legacy_on_first_change(tmp_path, version):  # 옛 기록은 처음 고칠 때 번호를 받는다.
    path = tmp_path / "records.json"  # 임시 파일에만 쓴다.
    old = {"id": "old", "schema_version": version, "reviews": []}  # 번호 없는 옛 기록이다.
    path.write_text(json.dumps([old]), encoding="utf-8")  # 기존 파일을 흉내 낸다.
    current = store.load_records(path)[0]  # 저장 없이 읽기만 한다.
    assert current == old  # 읽는 동안 칸을 채우지 않는다.
    add_review(current, 1, "pass")  # 첫 복습을 추가한다.
    store.update_record(current, path)  # 처음으로 수정한다.
    assert current["revision"] == 1 and current["schema_version"] == version  # 원래 형식은 보존한다.
    with pytest.raises(store.RecordConflictError):  # 옛 사본은 이제 충돌한다.
        store.update_record(old, path)  # 번호 없는 사본으로 덮어쓰기를 시도한다.
    assert store.load_records(path) == [current]  # 첫 복습을 보존한다.


def test_update_record_keeps_revision_on_write_error(tmp_path):  # 쓰기 실패 시 번호가 올라가면 안 된다.
    path = tmp_path / "records.json"  # 임시 파일을 정한다.
    record = new_record("복습", "실패")  # 기록을 만든다.
    store.save_record(record, path)  # 정상 기록을 저장한다.
    record["bad"] = object()  # JSON으로 바꿀 수 없는 값을 넣는다.
    with pytest.raises(TypeError):  # 저장 실패를 확인한다.
        store.update_record(record, path)  # 잘못된 내용을 쓴다.
    assert record["revision"] == store.load_records(path)[0]["revision"] == 1  # 양쪽 번호를 유지한다.


@pytest.mark.parametrize("invalid", [True, 1.0, -1, "1", None])  # 정수가 아닌 값과 음수를 확인한다.
def test_update_record_rejects_invalid_revision(tmp_path, invalid):  # 잘못된 번호로 검사를 통과할 수 없다.
    path = tmp_path / "records.json"  # 임시 경로를 정한다.
    record = new_record("번호", "검사")  # 새 기록을 만든다.
    store.save_record(record, path)  # 번호 1을 받는다.
    record["revision"] = invalid  # 잘못된 값으로 바꾼다.
    with pytest.raises(ValueError):  # 잘못된 입력을 거부한다.
        store.update_record(record, path)  # 파일 갱신을 시도한다.


@pytest.mark.parametrize("create", [True, False])  # 신규 저장과 기존 수정 모두 검사한다.
def test_update_record_preserves_parallel_writes(tmp_path, create):  # 다른 기록의 변경도 지켜야 한다.
    path = tmp_path / "records.json"  # 하나의 파일을 공유한다.
    first = new_record("A", "복습")  # 수정할 첫 기록이다.
    second = new_record("B", "복습")  # 동시에 저장할 다른 기록이다.
    store.save_record(first, path)  # 첫 기록을 준비한다.
    if not create:  # 두 요청 모두 수정하는 경우다.
        store.save_record(second, path)  # 두 번째 기록도 준비한다.
    start = Barrier(2, timeout=5)  # 두 요청이 준비된 뒤 함께 출발한다.

    def submit(record, action):  # 별도 스레드에서 저장한다.
        add_review(record, 1, "pass")  # 각 기록에 복습을 추가한다.
        start.wait()  # 상대 요청을 기다린다.
        action(record, path)  # 해당 저장 함수를 호출한다.

    with ThreadPoolExecutor(max_workers=2) as pool:  # 두 요청을 동시에 실행한다.
        a = pool.submit(submit, first, store.update_record)  # 첫 기록을 수정한다.
        b = pool.submit(submit, second, store.save_record if create else store.update_record)  # 다른 기록도 저장한다.
        a.result()  # 첫 요청의 예외를 확인한다.
        b.result()  # 두 번째 요청의 예외를 확인한다.
    assert store.load_records(path) == [first, second]  # 어느 쪽도 사라지지 않아야 한다.
