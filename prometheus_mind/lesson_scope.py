"""단원에 없는 질문인지 알아본다 (AI 작성: Claude).

큰 그림
- 단원에 없는 것을 물으면 튜터가 아는 척하거나, 상관없는 준비된 힌트로 정답을 알려 주곤 했다.
  그래서 튜터에게 묻기 전에 먼저 가려내고, 지어내지 않는다고 말한다.
- 진짜 질문을 막는 것이 단원 밖 질문을 놓치는 것보다 나쁘다. 그래서 두 가지가 모두 "없다"고 할 때만 막는다.
  1. 검색 점수가 낮다: 어느 단원 글과도 뜻이 가깝지 않다.
  2. 로컬 AI가 단원 목록을 보고 "없는 내용"으로 분류했다. 답은 쓰지 않고 번호만 고르게 한다.
- 오류나 "모르겠어요" 같은 도움 요청은 묻지도 않고 통과시킨다.
- 로컬 AI가 꺼져 있거나 답이 이상하면 막지 않는다.
이 파일은 어떤 AI를 쓰는지 모른다. 점수를 매길 함수와 번호를 고를 함수를 밖에서 받는다.
"""

from collections.abc import Awaitable, Callable
from typing import Literal

from prometheus_mind import lesson_search
from prometheus_mind.error_guide import TROUBLE
from prometheus_mind.practice import Strict, Text, TutorRequest, load_lesson, registered_lessons

# (지시, 질문)을 받아 고른 번호를 돌려주는 함수. 쓸 수 없으면 None을 돌려준다
Choose = Callable[[str, str], Awaitable[str | None]]

# 점수만으로는 가를 수 없었다: 진짜 질문이 0.44이기도 하고, "너는 몇 살이야?"가 0.70이기도 했다.
# 그래서 이 점수는 "확실히 단원과 가까운 질문"을 AI에게 묻지 않고 통과시키는 데 쓴다.
# 2026-12-22에 evals/lesson_scope.py로 잰 값이다 (모델을 바꾸면 다시 재야 한다)
NEAR = 0.55


class OutsideNotice(Strict):
    """단원에 없는 질문에 주는 안내. 학습 기록의 AI 답(TutorResponse)과 다른 모양이라 기록에 섞이지 않는다."""
    source: Literal["outside"] = "outside"
    text: Text
    model: None = None


def rule() -> str:
    units = "\n\n".join(f"「{unit.title}」 {unit.explanation}" for unit in map(load_lesson, registered_lessons()))
    return (
        "너는 파이썬 초보 학습 프로그램에 들어온 질문을 분류한다. 답은 쓰지 말고 번호 하나만 써라.\n"
        f"[배우는 단원]\n{units}\n"
        "[분류]\n"
        "1: 배우는 단원의 내용, 코드, 오류, 과제에 관한 질문. "
        "\"모르겠어요\", \"힌트 주세요\"처럼 무엇인지 말하지 않은 도움 요청도 1이다.\n"
        "2: 프로그래밍 질문이지만 배우는 단원에 없는 내용.\n"
        "3: 프로그래밍과 상관없는 말.\n"
        "확실하지 않으면 1을 써라."
    )


async def is_outside(body: TutorRequest, embed: lesson_search.Embed, choose: Choose) -> bool:
    if body.role != "tutor" or TROUBLE.search(body.input):
        return False
    scores = await lesson_search.embedding_scores(body.input, [p.searchable for p in lesson_search.pieces()], embed)
    if scores is None or max(scores) >= NEAR:
        return False
    title = load_lesson(body.lesson_id).title
    return await choose(rule(), f"[지금 단원] {title}\n[질문] {body.input}") in ("2", "3")


def notice(body: TutorRequest) -> OutsideNotice:
    title = load_lesson(body.lesson_id).title
    return OutsideNotice(text=f"이 질문의 답은 단원에서 찾지 못했습니다. 틀린 말을 지어내지 않으려고 답하지 않겠습니다. "
                              f"지금 배우는 「{title}」에서 막힌 점이 있으면 물어보세요.")
