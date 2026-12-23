"""단원에 없는 질문을 가려내는 규칙. 진짜 질문을 막지 않는 것을 가장 꼼꼼히 확인한다 (실제 AI는 부르지 않는다)."""

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prometheus_mind import lesson_scope, lesson_search, lmstudio, local_ai, practice
from prometheus_mind.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def signed_in(sign_in):
    sign_in(client)  # 튜터는 로그인해야 쓸 수 있다 (0024)
FAR, CLOSE = [0.0, 1.0], [1.0, 0.0]  # 단원 글은 모두 [1, 0]이다. FAR은 점수 0, CLOSE는 점수 1


@pytest.fixture
def ai(monkeypatch):
    """질문의 가까움과 AI가 고를 번호를 정해 주고, 무엇을 물었는지 적어 둔다."""
    state = {"question": FAR, "choice": "3", "chosen": [], "asked": []}

    async def embed(texts):
        return None if state["question"] is None else [state["question"]] + [CLOSE] * (len(texts) - 1)

    async def choose(system, question):
        state["chosen"].append((system, question))
        return state["choice"]

    async def query(body, related=""):
        state["asked"].append(body.input)
        return practice.TutorResponse(source="lmstudio", text="무엇이 다른가요?", model="m")

    for name, fake in (("embed", embed), ("choose", choose), ("query", query)):
        monkeypatch.setattr(local_ai, name, fake)
    monkeypatch.setattr(lesson_search, "_vectors", {})
    return state


def ask(text="오늘 점심 뭐 먹지?", **kwargs):
    body = dict(role="tutor", lesson_id="lists", input=text, independent=False) | kwargs
    return client.post("/api/tutor", json=body).json()


@pytest.mark.parametrize("choice", ["2", "3"])
def test_outside_question_gets_notice_without_asking_tutor(ai, choice):
    ai["choice"] = choice
    answer = ask()
    assert answer["source"] == "outside" and answer["model"] is None and "「리스트」" in answer["text"]
    assert ai["asked"] == []  # 튜터에게 묻지 않으므로 지어낼 일이 없다
    system, question = ai["chosen"][0]
    assert question == "[지금 단원] 리스트\n[질문] 오늘 점심 뭐 먹지?"
    assert all(practice.load_lesson(i).title in system for i in practice.registered_lessons())


@pytest.mark.parametrize("change", [
    dict(choice="1"),       # AI가 단원 안이라고 했다
    dict(choice=None),      # AI가 꺼졌거나 번호가 아닌 답을 했다
    dict(question=CLOSE),   # 검색 점수가 높다
    dict(question=None),    # 검색 모델이 꺼져 있다
])
def test_one_sign_is_not_enough_to_block(ai, change):
    ai.update(change)
    assert ask()["source"] == "lmstudio"


@pytest.mark.parametrize("text", ["모르겠어요", "왜 안 돼요?", "오류가 나요", "결과가 이상해요"])
def test_calls_for_help_are_never_judged(ai, text):
    assert ask(text)["source"] == "lmstudio" and ai["chosen"] == []


def test_question_about_an_error_is_never_judged(ai):
    assert ask("KeyError 뜻이 뭐예요?")["source"] == "lmstudio" and ai["chosen"] == []


def test_ai_student_is_never_judged(ai):
    assert ask(role="student")["source"] == "lmstudio" and ai["chosen"] == []


def test_slow_judge_does_not_block(ai, monkeypatch):
    from prometheus_mind import practice_api

    async def slow(system, question):
        await asyncio.sleep(5)
    monkeypatch.setattr(local_ai, "choose", slow)
    monkeypatch.setattr(practice_api, "SEARCH_LIMIT", 0.05)
    assert ask()["source"] == "lmstudio"


def test_notice_cannot_be_saved_as_an_ai_answer(ai):
    with pytest.raises(ValueError):
        practice.TutorResponse(**ask())  # 학습 기록의 ai_sources는 이 모양만 받는다


@pytest.mark.parametrize("state,content,expected", [
    ("loaded", " 3 ", "3"), ("loaded", "세 번", None), ("loaded", "", None), ("loaded", None, None), ("not-loaded", "3", None)])
def test_lmstudio_choose(monkeypatch, state, content, expected):
    http = lmstudio.httpx2

    async def get(self, endpoint):
        return http.Response(200, json={"id": lmstudio.model(), "state": state}, request=http.Request("GET", endpoint))

    async def post(self, endpoint, json):
        assert state == "loaded", "모델이 꺼져 있으면 학습자 글을 보내지 않는다"
        assert endpoint == "http://127.0.0.1:1234/v1/chat/completions" and json["reasoning_effort"] == "none"
        return http.Response(200, json={"choices": [{"message": {"content": content}}]}, request=http.Request("POST", endpoint))
    monkeypatch.setattr(http.AsyncClient, "get", get)
    monkeypatch.setattr(http.AsyncClient, "post", post)
    assert asyncio.run(lmstudio.choose("지시", "질문")) == expected


def test_other_providers_are_not_asked_to_choose(monkeypatch):
    async def forbidden(*args):
        raise AssertionError("LM Studio를 고르지 않았으면 묻지 않는다")
    monkeypatch.setattr(lmstudio, "choose", forbidden)
    monkeypatch.setenv("PROMETHEUS_LOCAL_AI", "ollama")
    assert asyncio.run(local_ai.choose("지시", "질문")) is None


def test_eval_questions_are_valid():
    rows = json.loads((Path(__file__).parents[1] / "evals/scope_questions.json").read_text(encoding="utf-8"))
    assert {q["set"] for q in rows} == {"연습", "확인"} and len({q["input"] for q in rows}) >= len(rows) - 1
    assert {q["lesson_id"] for q in rows} <= set(practice.registered_lessons())
