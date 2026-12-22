"""학습자의 질문과 가장 관련 있는 단원 원문을 찾는다 (로컬 RAG 2단계, AI 작성: Claude).

큰 그림
1. 단원의 설명을 문단으로 나누고 예제를 더해 "조각"을 만든다.
2. 질문과 조각이 얼마나 가까운지 점수를 매긴다.
   - 로컬 AI가 켜져 있으면 임베딩(글의 뜻을 숫자 목록으로 바꾼 것)으로 비교한다.
   - 꺼져 있으면 글자가 얼마나 겹치는지로 비교한다. 정확도는 낮지만 AI 없이도 된다.
3. 질문이 오류에 관한 것이면 그 오류의 설명을 맨 앞에 둔다 (error_guide.py, 이름으로 정확히 찾는다).
4. 지금 단원에서 하나를 고르고, 다른 단원에 확실히 더 가까운 조각이 있으면 함께 보여 준다.

원문을 그대로 돌려주므로 AI가 내용을 틀리게 바꿀 일이 없다.
기대 출력·준비된 힌트·과제는 조각에 넣지 않는다. 정답이 샐 수 있기 때문이다.
이 파일은 어떤 AI를 쓰는지 모른다. 임베딩 함수(embed)를 밖에서 받는다.
"""

import math
from collections.abc import Awaitable, Callable
from typing import Literal, NamedTuple

from pydantic import Field

from prometheus_mind.error_guide import find_guide, guide_text
from prometheus_mind.practice import LessonId, Strict, Text, load_lesson, registered_lessons

# 글 목록을 받아 숫자 목록들을 돌려주는 함수. 쓸 수 없으면 None을 돌려준다
Embed = Callable[[list[str]], Awaitable[list[list[float]] | None]]
# 검색 모델(Qwen3 Embedding)은 질문 앞에 "무엇을 찾는지"를 적어 주면 더 잘 찾는다
QUERY = "Instruct: Given a Korean beginner's Python question, retrieve the lesson passage that answers it\nQuery: "

# 임베딩 점수가 이만큼은 더 높아야 다른 단원을 보여 준다. 비슷한 점수로 엉뚱한 단원이 끼는 것을 막는다.
# 질문 24개로 잰 값이다: 불필요한 추가 0/24, 놓침 1/88 (검색 모델을 바꾸면 다시 재야 한다)
MARGIN = 0.03


class PassageRequest(Strict):
    lesson_id: LessonId
    input: Text = Field(max_length=4000)
    error: str | None = Field(default=None, max_length=1000)  # 방금 실행에서 난 오류
    independent: bool


class Passage(Strict):
    kind: Literal["lesson", "error"]
    lesson_id: LessonId | None  # 오류 설명이면 None
    title: Text      # 출처로 보여 줄 단원 이름이나 오류 이름
    text: Text       # 단원 원문이나 오류 설명
    current: bool    # 지금 배우는 단원인가


class PassageResponse(Strict):
    passages: list[Passage]
    method: Literal["embedding", "keyword"]  # 어떻게 찾았는지


class Piece(NamedTuple):
    lesson_id: str
    title: str
    text: str

    @property
    def searchable(self) -> str:
        return f"[{self.title}] {self.text}"  # 단원 이름도 함께 비교한다


def pieces() -> list[Piece]:
    found = []
    for lesson_id in registered_lessons():
        lesson = load_lesson(lesson_id)
        for text in [*lesson.explanation.split("\n\n"), "예제 코드\n" + lesson.example]:
            if text.strip():
                found.append(Piece(lesson_id, lesson.title, text.strip()))
    return found


# ---- 점수 매기기 ----

def _pairs(text: str) -> set[str]:
    joined = "".join(text.lower().split())
    return {joined[i:i + 2] for i in range(len(joined) - 1)}  # "반복문" → {"반복", "복문"}


def keyword_scores(query: str, texts: list[str]) -> list[float]:
    wanted = _pairs(query)
    # 긴 글은 우연히 더 많이 겹치므로 길이로 나눠 공평하게 한다
    return [len(wanted & _pairs(t)) / math.sqrt(len(_pairs(t)) or 1) for t in texts]


def _cosine(a: list[float], b: list[float]) -> float:
    size = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b)) / size if size else 0.0


_vectors: dict[str, list[float]] = {}  # 조각 → 숫자 목록. 단원은 바뀌지 않으므로 서버가 켜져 있는 동안 한 번만 만든다


async def embedding_scores(query: str, texts: list[str], embed: Embed) -> list[float] | None:
    missing = [t for t in dict.fromkeys(texts) if t not in _vectors]
    answer = await embed([QUERY + query, *missing])
    if answer is None or len(answer) != len(missing) + 1:
        return None
    _vectors.update(zip(missing, answer[1:]))
    return [_cosine(answer[0], _vectors[t]) for t in texts]


# ---- 찾기 ----

async def find(body: PassageRequest, embed: Embed) -> PassageResponse:
    found = pieces()
    texts = [p.searchable for p in found]
    scores = await embedding_scores(body.input, texts, embed)
    method: Literal["embedding", "keyword"] = "embedding"
    if scores is None:
        scores, method = keyword_scores(body.input, texts), "keyword"

    ranked = sorted(zip(scores, found), key=lambda pair: pair[0], reverse=True)
    here = next(pair for pair in ranked if pair[1].lesson_id == body.lesson_id)
    chosen = [here]
    other = next((pair for pair in ranked if pair[1].lesson_id != body.lesson_id), None)
    if other and method == "embedding" and other[0] > here[0] + MARGIN:
        chosen.insert(0, other)   # 확실히 더 가까우니 먼저 보여 준다
    elif other and method == "keyword" and other[0] > here[0]:
        chosen.append(other)      # 글자 비교는 자주 틀리므로 지금 단원을 먼저 보여 준다
    passages = [Passage(kind="lesson", lesson_id=p.lesson_id, title=p.title, text=p.text,
                        current=p.lesson_id == body.lesson_id) for _, p in chosen]
    if guide := find_guide(body.input, body.error):
        # 읽을 것이 너무 많아지지 않게, 오류 설명과 가장 가까운 단원 글 하나만 보여 준다
        error = Passage(kind="error", lesson_id=None, title=guide[0].id, text=guide_text(*guide), current=False)
        passages = [error, passages[0]]
    return PassageResponse(method=method, passages=passages)
