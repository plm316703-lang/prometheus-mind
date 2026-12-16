# 기록 파일이 손상되었을 때 store.py가 RecordFileError 하나로 알리고 원본을 보존하는지 확인한다 (0014)
import json  # 원래 오류 종류(JSONDecodeError)를 확인한다

import pytest  # 오류 확인(pytest.raises)과 여러 입력 반복(parametrize)

from prometheus_mind.learn import new_record  # 저장 시험에 쓸 정상 기록을 만든다
from prometheus_mind.store import RecordFileError, load_records, save_record, update_record


# JSON으로 읽을 수 없는 파일 (0014 표의 1·2번째 줄)
UNREADABLE = [
    pytest.param(b'[{"id": "a",}]', id="syntax-error"),          # 쉼표 뒤에 칸이 없다
    pytest.param(b"", id="empty-file"),                          # 빈 파일
    pytest.param(b"\xef\xbb\xbf[]", id="utf8-bom"),              # 메모장이 앞에 BOM을 붙인 파일
    pytest.param(b"[\xff]", id="not-utf8"),                      # UTF-8이 아닌 바이트
]

# JSON으로는 읽히지만 최상위가 목록이 아닌 파일 (0014 표의 3번째 줄)
NOT_A_LIST = [
    pytest.param(b"{}", id="dict"),
    pytest.param(b"null", id="null"),
    pytest.param(b'"text"', id="string"),
    pytest.param(b"1", id="int"),
    pytest.param(b"1.5", id="float"),
    pytest.param(b"true", id="true"),
    pytest.param(b"false", id="false"),
]

DAMAGED = UNREADABLE + NOT_A_LIST  # 손상으로 보는 모든 경우


def _write_file(tmp_path, data):  # 테스트 폴더에 기록 파일을 바이트 그대로 만든다
    path = tmp_path / "records.json"  # 테스트마다 따로 생기는 임시 폴더
    path.write_bytes(data)  # 글자가 아니라 바이트 그대로 쓴다 (인코딩 오류를 만들기 위해)
    return path


# 손상 오류는 ValueError가 아니다 → except ValueError가 손상을 400으로 잘못 보내지 못한다 (0014 결정 1)
def test_record_file_error_is_not_value_error():
    assert not issubclass(RecordFileError, ValueError)


# 손상된 파일을 읽으면 종류와 관계없이 RecordFileError 하나로 알린다
@pytest.mark.parametrize("data", DAMAGED)
def test_load_records_raises_record_file_error(tmp_path, data):
    path = _write_file(tmp_path, data)
    with pytest.raises(RecordFileError):
        load_records(path)
    assert path.read_bytes() == data  # 읽기만 했으므로 원본은 그대로다


# 원래 오류를 __cause__로 연결해 둔다 (디버깅할 때 진짜 원인을 볼 수 있게)
@pytest.mark.parametrize(
    "data, cause",
    [
        (b'[{"id": "a",}]', json.JSONDecodeError),  # 문법 오류
        (b"[\xff]", UnicodeDecodeError),  # 인코딩 오류
    ],
)
def test_record_file_error_keeps_original_cause(tmp_path, data, cause):
    path = _write_file(tmp_path, data)
    with pytest.raises(RecordFileError) as caught:  # 잡은 오류를 caught에 담는다
        load_records(path)
    assert isinstance(caught.value.__cause__, cause)  # from으로 연결한 원래 오류


# 오류 메시지에 파일 경로와 기록 내용이 들어가지 않는다 (0014 결정 1)
@pytest.mark.parametrize(
    "data",
    [
        b'[{"answer": "secret-note",}]',  # 문법 오류인데 기록 내용이 들어 있는 파일
        b'{"answer": "secret-note"}',  # 최상위가 목록이 아닌데 기록 내용이 들어 있는 파일
    ],
)
def test_record_file_error_message_hides_path_and_content(tmp_path, data):
    path = _write_file(tmp_path, data)
    with pytest.raises(RecordFileError) as caught:
        load_records(path)
    message = str(caught.value)  # 사용자에게 보일 수 있는 메시지
    assert str(tmp_path) not in message  # 경로가 없다
    assert "secret-note" not in message  # 기록 내용이 없다


# 손상된 파일에 정상 기록을 저장하려 해도 거부하고, 원본 바이트는 그대로 둔다
@pytest.mark.parametrize("data", DAMAGED)
def test_save_record_keeps_damaged_file(tmp_path, data):
    path = _write_file(tmp_path, data)
    record = new_record("리스트", "점프 투 파이썬")  # 다른 입력 오류가 나지 않는 정상 기록
    with pytest.raises(RecordFileError):
        save_record(record, path)
    assert path.read_bytes() == data  # 원본을 덮어쓰지 않았다
    assert "revision" not in record  # 실패했으니 번호도 받지 않았다
    assert not (tmp_path / "records.json.tmp").exists()  # 임시 파일도 만들지 않았다


# 손상된 파일에 정상 기록을 갱신하려 해도 거부하고, 원본 바이트는 그대로 둔다
@pytest.mark.parametrize("data", DAMAGED)
def test_update_record_keeps_damaged_file(tmp_path, data):
    path = _write_file(tmp_path, data)
    record = new_record("리스트", "점프 투 파이썬")  # ID가 있는 정상 기록
    record["revision"] = 1  # 정상 범위의 수정 번호 (번호 검사 오류가 대신 나지 않게)
    with pytest.raises(RecordFileError):
        update_record(record, path)
    assert path.read_bytes() == data  # 원본을 덮어쓰지 않았다
    assert record["revision"] == 1  # 실패했으니 번호도 그대로다
    assert not (tmp_path / "records.json.tmp").exists()  # 임시 파일도 만들지 않았다


# 손상이 아닌 경우는 지금처럼 동작한다: 빈 목록 파일은 빈 목록
def test_load_records_reads_empty_list_file(tmp_path):
    path = _write_file(tmp_path, b"[]")  # 정상 파일
    assert load_records(path) == []
