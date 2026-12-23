import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request

from prometheus_mind import attempt_store, lesson_scope, lesson_search, local_ai, practice
from prometheus_mind.auth_api import current_user, saving_user, tutor_login
from prometheus_mind.db import get_db
from prometheus_mind.lesson_scope import OutsideNotice
from prometheus_mind.lesson_search import PassageRequest, PassageResponse
from prometheus_mind.practice import Attempt, AttemptRequest, Lesson, TutorRequest, TutorResponse

router = APIRouter(prefix="/api")
SEARCH_LIMIT = 3  # 단원 글을 찾는 데 쓸 수 있는 최대 시간(초). 튜터 답이 늦어지지 않게 한다


@router.get("/lessons/{id}")
def lesson(id: practice.LessonId) -> Lesson:
    try:
        return practice.load_lesson(id)
    except practice.UnknownLesson:
        raise HTTPException(404, "단원을 찾을 수 없습니다.")
    except (OSError, ValueError):
        raise HTTPException(500, "단원 파일을 확인해 주세요.")


async def ask(body: TutorRequest) -> TutorResponse | OutsideNotice | None:
    """튜터에게 묻기 전에 관련 있는 단원 글을 찾아 함께 준다 (로컬 RAG: 찾기 → 자료 주기 → 답하기).

    단원에 없는 질문이면 튜터에게 묻지 않고 그렇다고 알려 준다.
    """
    related = ""
    if body.role == "tutor":
        try:
            async with asyncio.timeout(SEARCH_LIMIT):
                found = await lesson_search.find(
                    PassageRequest(lesson_id=body.lesson_id, input=body.input, error=body.error, independent=False), local_ai.embed)
                # 글자 비교로 찾은 단원은 자주 틀려서 튜터에게 주지 않는다. 오류 설명은 이름으로 찾으므로 늘 준다
                related = "\n\n".join(f"「{p.title}」 {p.text}" for p in found.passages
                                      if p.kind == "error" or found.method == "embedding")
                # 오류 설명을 찾았으면 단원 안의 질문이다
                if found.passages[0].kind == "lesson" and await lesson_scope.is_outside(body, local_ai.embed, local_ai.choose):
                    return lesson_scope.notice(body)
        except (TimeoutError, OSError, ValueError):
            pass  # 찾지 못해도 튜터는 지금 단원만 보고 답할 수 있다
    return await local_ai.query(body, related)


@router.post("/tutor", dependencies=[Depends(tutor_login)])
async def tutor(body: TutorRequest, request: Request) -> TutorResponse | OutsideNotice:
    if body.independent:
        raise HTTPException(403, "독립 수행 중에는 도움을 받을 수 없습니다.")
    unit = lesson(body.lesson_id)
    async with asyncio.TaskGroup() as group:
        task = group.create_task(ask(body))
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
@router.post("/tutor/passages", dependencies=[Depends(tutor_login)])
async def passages(body: PassageRequest) -> PassageResponse:
    if body.independent:
        raise HTTPException(403, "독립 수행 중에는 도움을 받을 수 없습니다.")
    lesson(body.lesson_id)  # 없는 단원이면 404
    try:
        return await lesson_search.find(body, local_ai.embed)
    except (OSError, ValueError):
        raise HTTPException(500, "단원 파일을 확인해 주세요.")


@router.get("/attempts")
def attempts(user=Depends(current_user), db=Depends(get_db)) -> list[Attempt]:
    try:
        return attempt_store.list_attempts(db, user.id)
    except ValueError:
        raise HTTPException(500, "저장된 학습 시도를 읽을 수 없습니다.")


@router.post("/attempts")
def save(body: AttemptRequest, user=Depends(saving_user), db=Depends(get_db)) -> Attempt:
    try:
        return attempt_store.save_attempt(db, user.id, body)
    except practice.Conflict as exc:
        raise HTTPException(409, str(exc))
    except practice.UnknownLesson:
        raise HTTPException(404, "단원을 찾을 수 없습니다.")
    except (ValueError, OSError):
        raise HTTPException(500, "단원 파일 또는 저장된 학습 시도를 확인해 주세요.")
