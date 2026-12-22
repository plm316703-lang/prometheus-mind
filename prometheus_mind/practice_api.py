import asyncio

from fastapi import APIRouter, HTTPException, Request

from prometheus_mind import lesson_search, local_ai, practice
from prometheus_mind.lesson_search import PassageRequest, PassageResponse
from prometheus_mind.practice import Attempt, AttemptRequest, Lesson, TutorRequest, TutorResponse

router = APIRouter(prefix="/api")


@router.get("/lessons/{id}")
def lesson(id: practice.LessonId) -> Lesson:
    try:
        return practice.load_lesson(id)
    except practice.UnknownLesson:
        raise HTTPException(404, "단원을 찾을 수 없습니다.")
    except (OSError, ValueError):
        raise HTTPException(500, "단원 파일을 확인해 주세요.")


@router.post("/tutor")
async def tutor(body: TutorRequest, request: Request) -> TutorResponse:
    if body.independent:
        raise HTTPException(403, "독립 수행 중에는 도움을 받을 수 없습니다.")
    unit = lesson(body.lesson_id)
    async with asyncio.TaskGroup() as group:
        task = group.create_task(local_ai.query(body))
        while not task.done():
            if await request.is_disconnected():
                task.cancel()
                break
            await asyncio.wait([task], timeout=0.1)
    if task.cancelled():
        raise HTTPException(499, "요청이 취소되었습니다.")
    hint = unit.hints[0] if body.role == "tutor" else unit.student_question
    return task.result() or TutorResponse(source="hint", text=hint, model=None)


# 「더 도움받기」: 질문과 관련 있는 단원 원문을 출처와 함께 돌려준다
@router.post("/tutor/passages")
async def passages(body: PassageRequest) -> PassageResponse:
    if body.independent:
        raise HTTPException(403, "독립 수행 중에는 도움을 받을 수 없습니다.")
    lesson(body.lesson_id)  # 없는 단원이면 404
    try:
        return await lesson_search.find(body, local_ai.embed)
    except (OSError, ValueError):
        raise HTTPException(500, "단원 파일을 확인해 주세요.")


@router.get("/attempts")
def attempts() -> list[Attempt]:
    try:
        return practice.list_attempts()
    except (ValueError, OSError):
        raise HTTPException(500, "학습 시도 파일을 읽을 수 없습니다.")


@router.post("/attempts")
def save(body: AttemptRequest) -> Attempt:
    try:
        return practice.save_attempt(body)
    except practice.Conflict as exc:
        raise HTTPException(409, str(exc))
    except practice.UnknownLesson:
        raise HTTPException(404, "단원을 찾을 수 없습니다.")
    except (ValueError, OSError):
        raise HTTPException(500, "단원 또는 학습 시도 파일을 확인해 주세요.")
