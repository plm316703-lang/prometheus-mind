"""이 컴퓨터의 JSON 기록을 계정 하나로 옮긴다 (0024 4항, AI 작성: Claude, 개발자 검토 전).

파일을 모두 검사한 뒤 한 묶음으로 저장한다. 이미 있는 id는 덮어쓰지 않으므로 두 번 실행해도 중복되지 않는다.
원본 파일은 읽기만 한다. 결과에는 건수만 담고 기록 내용은 담지 않는다.
"""
from collections import Counter
from pathlib import Path

from sqlalchemy import select

from prometheus_mind.practice import read_attempts
from prometheus_mind.record_store import _body
from prometheus_mind.store import _revision, load_records
from prometheus_mind.tables import LearningRecord, LessonAttempt


class ImportRecordsError(Exception):
    """옮길 수 없는 파일이다. 아무것도 저장하지 않았다."""


def _check_records(records):  # 하나라도 이상하면 고치거나 건너뛰지 않고 전체를 멈춘다
    for number, record in enumerate(records, 1):
        record_id = record.get("id") if isinstance(record, dict) else None
        if not isinstance(record_id, str) or not 0 < len(record_id) <= 36:
            raise ImportRecordsError(f"records.json의 {number}번째 기록에 쓸 수 있는 id가 없습니다.")
        try:
            _revision(record)
        except ValueError:
            raise ImportRecordsError(f"records.json의 {number}번째 기록의 수정 번호가 올바르지 않습니다.")
    if len({record["id"] for record in records}) != len(records):
        raise ImportRecordsError("records.json에 같은 id의 기록이 여러 건 있습니다.")


def import_folder(db, user_id, folder, *, apply=False):
    """apply=False면 무엇이 옮겨질지 세기만 한다. {"학습 기록": Counter, "단원 시도": Counter}를 돌려준다."""
    folder = Path(folder)
    paths = folder / "records.json", folder / "attempts.json"
    if not any(path.is_file() for path in paths):
        raise ImportRecordsError("폴더에 records.json이나 attempts.json이 없습니다.")
    records = load_records(paths[0])  # 파일이 손상됐으면 RecordFileError
    _check_records(records)
    try:
        attempts = [row.model_dump(mode="json") for row in read_attempts(paths[1])]
    except ValueError:
        raise ImportRecordsError("attempts.json을 읽을 수 없거나 같은 id가 여러 건 있습니다.") from None

    old_records = {row.record_id: (row.revision, row.body)
                   for row in db.scalars(select(LearningRecord).where(LearningRecord.user_id == user_id))}
    old_attempts = {row.attempt_id: row.body
                    for row in db.scalars(select(LessonAttempt).where(LessonAttempt.user_id == user_id))}
    counts = {"학습 기록": Counter(), "단원 시도": Counter()}
    new_rows = []

    def sort_out(kind, saved, value, make):  # 새 것 / 이미 있고 같음 / 이미 있는데 내용이 다름
        state = "새 기록" if saved is None else "이미 있음" if saved == value else "내용 다름(그대로 둠)"
        counts[kind][state] += 1
        if saved is None:
            new_rows.append(make())

    for record in records:
        value = _revision(record), _body(record)
        sort_out("학습 기록", old_records.get(record["id"]), value, lambda: LearningRecord(
            user_id=user_id, record_id=record["id"], revision=value[0], body=value[1]))
    for attempt in attempts:
        sort_out("단원 시도", old_attempts.get(attempt["id"]), attempt, lambda: LessonAttempt(
            user_id=user_id, attempt_id=attempt["id"], body=attempt))

    if apply:
        try:
            for row in new_rows:  # 파일에 있던 순서대로 번호(seq)를 받게 한 줄씩 보낸다
                db.add(row)
                db.flush()
            db.commit()
        except Exception:
            db.rollback()  # 한 건이라도 실패하면 모두 취소한다
            raise
    return counts
