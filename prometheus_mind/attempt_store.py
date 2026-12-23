"""계정별 단원 시도를 DB에 저장한다 (0024, AI 작성: Claude, 개발자 검토 전).

시도는 한 번 저장하면 고치지 않는다. 같은 id로 같은 내용이 다시 오면(재전송) 기존 기록을 돌려준다.
"""
import json
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from prometheus_mind.practice import Attempt, AttemptRequest, Conflict, load_lesson
from prometheus_mind.tables import LessonAttempt


def _attempt(row: LessonAttempt) -> Attempt:
    # 엄격한 모델은 파이썬 글자를 시각으로 바꿔 주지 않으므로 JSON 글자로 검사한다. 어긋나면 ValueError
    return Attempt.model_validate_json(json.dumps(row.body))


def list_attempts(db, user_id: str) -> list[Attempt]:
    query = select(LessonAttempt).where(LessonAttempt.user_id == user_id).order_by(LessonAttempt.seq)
    return [_attempt(row) for row in db.scalars(query)]


def _already_saved(db, user_id: str, body: AttemptRequest) -> Attempt | None:
    row = db.scalar(select(LessonAttempt).where(
        LessonAttempt.user_id == user_id, LessonAttempt.attempt_id == body.id))
    if row is None:
        return None
    saved = _attempt(row)
    if saved.model_dump(exclude={"created_at", "schema_version"}) != body.model_dump():
        raise Conflict("이미 다른 내용으로 저장한 시도입니다.")
    return saved


def save_attempt(db, user_id: str, body: AttemptRequest) -> Attempt:
    if saved := _already_saved(db, user_id, body):
        return saved
    if load_lesson(body.lesson_id).version != body.lesson_version:
        raise Conflict("단원 버전이 달라졌습니다.")
    attempt = Attempt(**body.model_dump(), schema_version=1, created_at=datetime.now(timezone.utc))
    db.add(LessonAttempt(user_id=user_id, attempt_id=attempt.id, body=attempt.model_dump(mode="json")))
    try:
        db.commit()
    except IntegrityError:  # 같은 요청이 동시에 와서 다른 쪽이 먼저 저장했다
        db.rollback()
        if saved := _already_saved(db, user_id, body):
            return saved
        raise
    return attempt
