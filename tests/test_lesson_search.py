"""「더 도움받기」: 질문과 관련 있는 단원 원문 찾기. 진짜 LM Studio에는 연결하지 않는다."""

import pytest
from fastapi.testclient import TestClient

from prometheus_mind import lesson_search, lmstudio, local_ai, practice
from prometheus_mind.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def signed_in(sign_in):
    sign_in(client)  # 튜터는 로그인해야 쓸 수 있다 (0024)


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    async def off(texts):
        return None
    monkeypatch.setattr(local_ai, "embed", off)          # 기본: 로컬 AI 꺼짐
    monkeypatch.setattr(lesson_search, "_vectors", {})   # 테스트끼리 저장해 둔 숫자를 나눠 쓰지 않는다


def ask(lesson_id="while-loops", text="반복이 끝나지 않고 계속 돌아요", **kwargs):
    return client.post("/api/tutor/passages", json=dict(lesson_id=lesson_id, input=text, independent=False) | kwargs)


def fake_embed(near, calls=None):
    """near가 들어 있는 글을 질문과 가장 가깝게 만드는 가짜 임베딩."""
    async def embed(texts):
        if calls is not None:
            calls.append(texts)
        return [[1.0, 0.0] if i == 0 or near in t else [0.0, 1.0] for i, t in enumerate(texts)]
    return embed


def test_without_ai_uses_keywords_and_returns_original_text():
    body = ask().json()
    assert body["method"] == "keyword"
    first = body["passages"][0]
    lesson = practice.load_lesson("while-loops")
    assert first["current"] is True and first["title"] == lesson.title
    assert first["text"] in lesson.explanation or lesson.example in first["text"]


def test_adds_another_lesson_only_when_it_is_closer(monkeypatch):
    title = practice.load_lesson("dicts").title
    monkeypatch.setattr(local_ai, "embed", fake_embed(f"[{title}]"))
    body = ask().json()
    assert body["method"] == "embedding"
    assert [(p["lesson_id"], p["current"]) for p in body["passages"]] == [("dicts", False), ("while-loops", True)]
    assert [p["lesson_id"] for p in ask("dicts").json()["passages"]] == ["dicts"]  # 지금 단원이 가장 가까우면 하나만


def test_nearly_equal_lesson_is_not_added(monkeypatch):
    title = practice.load_lesson("dicts").title
    async def embed(texts):  # 딕셔너리가 아주 조금만 더 가깝다 (1.0과 약 0.995)
        return [[1.0, 0.0] if i == 0 or f"[{title}]" in t else [1.0, 0.1] for i, t in enumerate(texts)]
    monkeypatch.setattr(local_ai, "embed", embed)
    assert [p["lesson_id"] for p in ask().json()["passages"]] == ["while-loops"]


def test_lessons_are_embedded_once(monkeypatch):
    calls = []
    monkeypatch.setattr(local_ai, "embed", fake_embed("while", calls))
    ask(), ask(text="다른 질문이에요")
    assert len(calls[0]) == len(lesson_search.pieces()) + 1 and len(calls[1]) == 1


def test_wrong_number_of_vectors_falls_back(monkeypatch):
    async def short(texts):
        return [[1.0]]
    monkeypatch.setattr(local_ai, "embed", short)
    assert ask().json()["method"] == "keyword"


def test_pieces_never_contain_answers():
    text = "\n".join(p.text for p in lesson_search.pieces())
    for lesson_id in practice.registered_lessons():
        lesson = practice.load_lesson(lesson_id)
        for secret in [lesson.task, lesson.independent_task, *lesson.hints]:
            assert secret not in text


def test_rejects():
    assert ask(independent=True).status_code == 403
    assert ask("unknown").status_code == 404
    for bad in [dict(input=" "), dict(input="가" * 4001), dict(code="x"), dict(independent=0)]:
        assert ask(**bad).status_code == 422


def test_ollama_choice_does_not_ask_lmstudio(monkeypatch):
    monkeypatch.undo()
    monkeypatch.setenv("PROMETHEUS_LOCAL_AI", "ollama")
    async def forbidden(*args, **kwargs):
        pytest.fail("LM Studio에 물으면 안 된다")
    monkeypatch.setattr(lmstudio, "embed", forbidden)
    assert ask().json()["method"] == "keyword"


@pytest.mark.parametrize(("state", "data", "expected"), [
    ("loaded", [{"index": 1, "embedding": [3, 4]}, {"index": 0, "embedding": [1, 2]}], [[1.0, 2.0], [3.0, 4.0]]),
    ("not-loaded", [], None),
    ("loaded", [{"index": 0, "embedding": [1, 2]}], None),                                   # 하나가 빠짐
    ("loaded", [{"index": 0, "embedding": [1]}, {"index": 1, "embedding": [1, 2]}], None),   # 크기가 다름
    ("loaded", [{"index": 0}, {"index": 1}], None),
])
def test_lmstudio_embed(monkeypatch, state, data, expected):
    import asyncio
    http = lmstudio.httpx2
    async def get(self, endpoint):
        assert endpoint == f"http://127.0.0.1:1234/api/v0/models/{lmstudio.embed_model()}"
        return http.Response(200, json={"id": lmstudio.embed_model(), "state": state}, request=http.Request("GET", endpoint))
    async def post(self, endpoint, json):
        assert state == "loaded", "모델이 꺼져 있으면 학습자 글을 보내지 않는다"
        assert json == {"model": lmstudio.embed_model(), "input": ["가", "나"]}
        return http.Response(200, json={"data": data}, request=http.Request("POST", endpoint))
    monkeypatch.setattr(http.AsyncClient, "get", get)
    monkeypatch.setattr(http.AsyncClient, "post", post)
    assert asyncio.run(lmstudio.embed(["가", "나"])) == expected
