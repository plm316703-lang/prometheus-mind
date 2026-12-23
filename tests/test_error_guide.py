"""오류 설명 자료(content/python/errors.json)와, 질문에서 오류를 알아보는 규칙을 확인한다."""

import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from prometheus_mind import error_guide, lesson_search, local_ai, ollama, practice
from prometheus_mind.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def signed_in(sign_in):
    sign_in(client)  # 튜터는 로그인해야 쓸 수 있다 (0024)
GUIDES = error_guide.load_guides()
TYPE_ERROR = 'TypeError (2번째 줄): can only concatenate str (not "int") to str'


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    async def off(texts):
        return None
    monkeypatch.setattr(local_ai, "embed", off)
    monkeypatch.setattr(lesson_search, "_vectors", {})


@pytest.mark.parametrize("guide,case", [(g, c) for g in GUIDES for c in g.cases], ids=lambda x: getattr(x, "id", None))
def test_example_really_raises_this_error(guide, case):
    # 설명이 지어낸 말이 되지 않게, 예시 코드를 진짜 Python으로 돌려 오류 이름과 문장을 확인한다
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", case.code],
                          capture_output=True, text=True, encoding="utf-8", timeout=5)
    last = done.stderr.strip().splitlines()[-1]
    assert last.startswith(guide.id + ": ") and case.message in last


def test_every_error_named_in_lessons_has_a_guide():
    import re
    ids = [g.id for g in GUIDES]
    assert len(ids) == len(set(ids))
    lessons = [practice.load_lesson(i) for i in practice.registered_lessons()]
    named = {name for u in lessons for name in re.findall(r"[A-Z][A-Za-z]*Error", u.explanation)}
    assert named and named <= set(ids)


@pytest.mark.parametrize("question,error,expected", [
    ("TypeError가 나요", None, "TypeError"),
    ("typeerror 뜻이 뭐예요?", None, "TypeError"),
    ("list index out of range 라고 나와요", None, "IndexError"),   # 영어 문장만 붙여 넣은 경우
    ("왜 안 돼요?", TYPE_ERROR, "TypeError"),                      # 이름을 몰라도 방금 난 오류로 안다
    ("NameError가 뭐예요?", TYPE_ERROR, "NameError"),              # 질문에 적은 오류가 먼저다
    ("append가 뭐예요?", TYPE_ERROR, None),                        # 상관없는 질문에는 지난 오류를 꺼내지 않는다
    ("오류가 나요", None, None),                                   # 어떤 오류인지 모르면 지어내지 않는다
    ("오류가 나요", "EOFError (1번째 줄): 입력값을 모두 썼어요", None),  # 설명이 없는 오류
])
def test_find_guide(question, error, expected):
    found = error_guide.find_guide(question, error)
    assert (found and found[0].id) == expected


def test_guide_text_explains_the_message_the_learner_saw():
    guide, case = error_guide.find_guide("TypeError가 나요", TYPE_ERROR)
    text = error_guide.guide_text(guide, case)
    assert guide.meaning in text and guide.check in text and "`can only concatenate str` →" in text


def ask(text, **kwargs):
    body = dict(lesson_id="lists", input=text, independent=False) | kwargs
    return client.post("/api/tutor/passages", json=body)


def test_error_comes_first_even_without_ai():
    passages = ask("왜 안 돼요?", error=TYPE_ERROR).json()["passages"]
    assert [(p["kind"], p["title"]) for p in passages] == [("error", "TypeError"), ("lesson", "리스트")]
    assert passages[0]["lesson_id"] is None
    assert all(p["kind"] == "lesson" for p in ask("append가 뭐예요?", error=TYPE_ERROR).json()["passages"])
    assert ask("왜 안 돼요?", error="가" * 1001).status_code == 422
    assert ask("왜 안 돼요?", error=TYPE_ERROR, independent=True).status_code == 403


def request(text, **kwargs):
    return practice.TutorRequest(**(dict(role="tutor", lesson_id="lists", input=text, code="scores = [80]\nprint(scores[3])",
                                         error="IndexError (2번째 줄): list index out of range", independent=False) | kwargs))


def test_tutor_sees_the_real_error_only_when_asked_about_it():
    assert "[방금 난 오류]\nIndexError (2번째 줄)" in ollama.prompt(request("왜 안 돼요?"))[1]["content"]
    system, user = ollama.prompt(request("append가 뭐예요?"))
    assert "IndexError" not in user["content"] and ollama.ERROR_RULE not in system["content"]
    assert ollama.ERROR_RULE in ollama.prompt(request("왜 안 돼요?"))[0]["content"]


def test_tutor_gets_error_guide_even_without_ai_search(monkeypatch):
    seen = []

    async def query(body, related=""):
        seen.append(related)
    monkeypatch.setattr(local_ai, "query", query)
    client.post("/api/tutor", json=request("왜 안 돼요?").model_dump(exclude_none=True))
    assert seen[0].startswith("「IndexError」") and "「리스트」" not in seen[0]  # 글자 비교로 찾은 단원은 주지 않는다


def test_tutor_may_suggest_looking_but_not_fixing():
    assert ollama.suitable("2번째 줄에서 `len(scores)`는 얼마인가요?", request("왜 안 돼요?"))
    assert ollama.suitable("`type(scores)`를 확인해 볼까요?", request("왜 안 돼요?"))
    for fix in ["`len(total)`은 얼마인가요?", "`int(scores)`로 바꿔 볼까요?", "`scores[2]`로 바꿔 볼까요?"]:
        assert not ollama.suitable(fix, request("왜 안 돼요?"))
