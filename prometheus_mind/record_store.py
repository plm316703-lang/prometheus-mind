# ============================================================
# 계정별 학습 기록을 DB에 읽고 쓰는 파일 (0024, AI 작성: Claude, 개발자 검토 전)
#
# 큰 그림: store.py의 JSON 함수와 하는 일은 같고, 두 가지가 다르다.
#   1. 모든 함수가 user_id를 받아 "그 사람의 기록"만 다룬다
#   2. 프로세스 잠금 대신 DB가 충돌(0011)과 중복(0012)을 막는다
# 수정 번호의 기준은 revision 칸이다. body에는 넣지 않고 읽을 때 붙인다.
# ============================================================
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from prometheus_mind.store import DuplicateRecordError, RecordConflictError, RecordFileError, _revision
from prometheus_mind.tables import LearningRecord


class RecordNotFoundError(ValueError):
    """이 사람에게 그 id의 기록이 없다. 남의 기록이어도 똑같이 알린다."""


def _body(record):  # DB의 body에 넣을 내용: 수정 번호만 뺀 사본
    return {key: value for key, value in record.items() if key != "revision"}


def _record(row):  # DB의 한 줄 → 예전과 같은 모양의 기록
    if not isinstance(row.body, dict):  # 손상된 줄을 숨기거나 건너뛰지 않는다 (0014)
        raise RecordFileError("저장된 기록을 읽을 수 없습니다.")
    # 번호가 0이면 옛 기록에 번호가 없던 것이므로 칸을 만들지 않는다 (0007 4항)
    return {**row.body, "revision": row.revision} if row.revision else dict(row.body)


def _mine(user_id):  # 모든 조회가 여기서 시작한다. 주인 조건을 빠뜨리지 않게 한곳에 둔다
    return select(LearningRecord).where(LearningRecord.user_id == user_id)


def _rows(db, query):
    try:
        return db.scalars(query).all()
    except ValueError as error:  # body가 JSON 글자가 아닐 때 (SQLite)
        raise RecordFileError("저장된 기록을 읽을 수 없습니다.") from error


def load_records(db, user_id):  # 이 사람의 기록 전체. 저장한 순서대로
    return [_record(row) for row in _rows(db, _mine(user_id).order_by(LearningRecord.seq))]


def load_record(db, user_id, record_id):  # 이 사람의 기록 한 건. 없으면 None
    rows = _rows(db, _mine(user_id).where(LearningRecord.record_id == record_id))
    return _record(rows[0]) if rows else None


def save_record(db, user_id, record):  # 새 기록 한 건. 성공하면 record에 번호 1을 붙인다
    db.add(LearningRecord(user_id=user_id, record_id=record["id"], revision=1, body=_body(record)))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # 거부 이유가 중복이 아닐 수도 있다 (예: 그 사이 계정이 삭제됨). 다시 확인하고 알린다
        if load_record(db, user_id, record["id"]) is None:
            raise
        raise DuplicateRecordError("중복 ID입니다. 이미 저장된 기록입니다.")
    record["revision"] = 1


def update_record(db, user_id, record):  # 읽었던 번호가 아직 최신일 때만 고친다
    current = _revision(record)
    # 번호 확인과 저장을 SQL 한 문장으로 한다. 두 요청이 겹쳐도 한쪽만 조건에 맞는다
    result = db.execute(
        update(LearningRecord)
        .where(LearningRecord.user_id == user_id, LearningRecord.record_id == record["id"],
               LearningRecord.revision == current)
        .values(revision=current + 1, body=_body(record))
        .execution_options(synchronize_session=False)  # 아래 commit이 읽어 둔 옛 줄을 버리므로 따로 맞추지 않는다
    )
    if result.rowcount != 1:  # 바뀐 줄이 없다 = 기록이 없거나, 다른 요청이 먼저 고쳤다
        db.rollback()
        if load_record(db, user_id, record["id"]) is None:
            raise RecordNotFoundError("같은 ID의 기록이 없습니다.")
        raise RecordConflictError("기록이 변경되었습니다. 최신 기록을 다시 읽어 주세요.")
    db.commit()
    record["revision"] = current + 1
