import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from prometheus_mind import ollama, practice
from prometheus_mind.api import app

client = TestClient(app)
url = "/api/attempts"
unit = dict(id="variables", version=1, title="변수", goal="출력", explanation="설명",
            example="print(1)", task="출력", starter_code="", expected_output="1",
            hints=["첫 힌트"], student_question="왜?", independent_task="다시",
            independent_expected_output="2", concepts=["print"], sources=[], inputs=[])  # concepts·sources: 결정 0020
question = dict(role="tutor", lesson_id="variables", independent=False, input="현재 입력")


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", str(tmp_path / "normal"))
    monkeypatch.setattr(ollama.httpx2.AsyncClient, "post", forbidden)
    monkeypatch.setattr(ollama.httpx2.AsyncClient, "get", forbidden)  # LM Studio 모델 확인도 막는다


@pytest.fixture
def fake_unit(tmp_path, monkeypatch):
    monkeypatch.setattr(practice, "UNITS", tmp_path)
    (tmp_path / "variables.json").write_text(json.dumps(unit))


async def forbidden(*args, **kwargs):
    pytest.fail("허용되지 않은 연결")


def attempt():
    return dict(id=str(uuid4()), lesson_id="variables", lesson_version=1,
                code="print(1)", failures=["오류"], output="1", explanation_before="전",
                explanation_after="후", helps=["힌트"], ai_sources=[
                    dict(source="hint", model=None, text="첫 힌트")],
                independent_code="print(2)", independent_output="2",
                independent_result="pass", open_questions=["다음은?"])


def test_lesson(fake_unit, tmp_path):
    path = "/api/lessons/variables"
    assert client.get(path).json() == unit
    assert client.get("/api/lessons/unknown").status_code == 404
    for bad in [dict(id="other"), dict(version=True), dict(hints=[]), dict(goal=" ")]:
        (tmp_path / "variables.json").write_text(json.dumps(unit | bad))
        assert client.get(path).status_code == 500


def test_save(fake_unit, tmp_path, monkeypatch):
    body = attempt()
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda _: client.post(url, json=body).json(), range(8)))
    row = results[0]
    assert row["schema_version"] == 1 and row["created_at"].endswith("Z")
    assert all(result == row for result in results)
    assert client.post(url, json=body | {"code": "다른 내용"}).status_code == 409
    assert client.post(url, json=attempt() | {"lesson_version": 2}).status_code == 409
    assert client.get("/api/records").json() == []
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", str(tmp_path / "demo"))
    assert client.get(url).json() == []
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", str(tmp_path / "normal"))
    assert TestClient(app).get(url).json() == [row]
    assert {k: row[k] for k in body} == body


def test_corrupt_and_replace_failure(fake_unit, tmp_path, monkeypatch):
    assert client.post(url, json=attempt()).is_success
    path = tmp_path / "normal/attempts.json"
    original = path.read_bytes()

    def fail(*args):
        raise OSError

    monkeypatch.setattr(practice.os, "replace", fail)
    assert client.post(url, json=attempt()).status_code == 500
    assert path.read_bytes() == original
    path.write_bytes(b"[")
    assert client.get(url).status_code == client.post(url, json=attempt()).status_code == 500
    assert path.read_bytes() == b"["


def ask(**kwargs):
    return client.post("/api/tutor", json=question | kwargs)


def check_messages(messages, role):
    system, user = messages[0]["content"], messages[1]["content"]
    assert [m["role"] for m in messages] == ["system", "user"]
    if role == "student":
        assert system == ollama.ROLES["student"].format(title=unit["title"]) and user == question["input"]
    else:
        assert unit["explanation"] in system and user.endswith("[질문] " + question["input"])


def test_blocked():
    assert ask(independent=True).status_code == 403
    for bad in [dict(independent=0), dict(history=[]), dict(input=" "), dict(role="system")]:
        assert ask(**bad).status_code == 422


@pytest.mark.parametrize("role", ["student", "tutor"])
def test_local(fake_unit, monkeypatch, role, caplog):
    monkeypatch.setenv("PROMETHEUS_LOCAL_AI", "ollama")  # 예전 Ollama 경로
    calls = []

    async def post(self, endpoint, json):
        calls.append((endpoint, json))
        assert not self.follow_redirects and not self.trust_env
        payload = ({"model_info": {"size": 8}} if endpoint.endswith("/show") else
                   {"message": {"content": "‘입력’은 무엇인가요?"}, "done": True, "model": ollama.MODEL})
        return ollama.httpx2.Response(200, json=payload, request=ollama.httpx2.Request("POST", endpoint))

    monkeypatch.setattr(ollama.httpx2.AsyncClient, "post", post)
    assert ask(role=role).json() == dict(source="ollama", text="‘입력’은 무엇인가요?", model="qwen3:8b")
    assert [c[0] for c in calls] == ["http://127.0.0.1:21567/api/" + x for x in ("show", "chat")]
    assert calls[0][1] == {"model": "qwen3:8b"}
    payload = calls[1][1]
    check_messages(payload["messages"], role)
    assert "tools" not in payload and payload["think"] is False
    assert question["input"] not in caplog.text


def test_timeout_and_remote(fake_unit, monkeypatch):
    monkeypatch.setenv("PROMETHEUS_LOCAL_AI", "ollama")  # 예전 Ollama 경로
    cancelled = []

    async def slow(*args, **kwargs):
        try:
            await asyncio.sleep(10)
        finally:
            cancelled.append(True)

    assert ollama.TIMEOUT == 15
    monkeypatch.setattr(ollama, "TIMEOUT", 0.05)
    monkeypatch.setattr(ollama, "_post", slow)
    assert ask().json() == dict(source="hint", model=None, text="첫 힌트")
    assert cancelled

    async def remote(client, endpoint, **kwargs):
        assert endpoint == "show" and not kwargs
        return {"remote_host": "cloud", "model_info": {"size": 8}}

    monkeypatch.setattr(ollama, "_post", remote)
    assert ask(role="student").json() == dict(source="hint", model=None, text="왜?")


@pytest.mark.parametrize("bad", [
    "일본어です?", "print(name)?", "정답은 민인가요?", "질문 없음", "왜? 어떻게?",
    "‘없는 말’은 무엇인가요?", "다른 설명인가요?",
])
def test_student_filter(bad):
    body = practice.TutorRequest(**(question | {"role": "student"}))
    assert not ollama.suitable(bad, body)
    assert ollama.suitable("‘입력’은 무엇인가요?", body)


def test_repository_lesson_and_attempt():
    # 실제 배포할 파일을 읽는다. 저장 위치만 임시 폴더로 격리한다.
    response = client.get("/api/lessons/variables")
    assert response.status_code == 200
    lesson = response.json()
    assert lesson["id"] == "variables"
    body = attempt() | {"lesson_version": lesson["version"], "first_code": "print("}
    saved = client.post(url, json=body)
    assert saved.status_code == 200
    row = saved.json()
    assert row["first_code"] == "print(" and row["code"] == "print(1)"
    assert client.post(url, json=body).json() == row
    assert client.post(url, json=body | {"first_code": ""}).status_code == 409
    assert client.get(url).json() == [row]


def test_legacy_attempt_omits_first_code(fake_unit, tmp_path):
    body = attempt()
    row = client.post(url, json=body).json()
    assert "first_code" not in row
    assert client.post(url, json=body).json() == row
    assert client.post(url, json=body | {"first_code": ""}).status_code == 409
    assert client.post(url, json=attempt() | {"first_code": None}).status_code == 422
    assert client.post(url, json=attempt() | {"first_code": ""}).json()["first_code"] == ""
    assert client.get(url).json()[0] == row
    assert json.loads((tmp_path / "normal/attempts.json").read_bytes())[0] == row


def test_missing_required_unit(fake_unit, tmp_path):
    (tmp_path / "variables.json").unlink()
    for response in [client.get("/api/lessons/variables"), ask()]:
        assert response.status_code == 500
        assert response.json() == {"detail": "단원 파일을 확인해 주세요."}
    response = client.post(url, json=attempt())
    assert response.status_code == 500
    assert response.json() == {"detail": "단원 또는 학습 시도 파일을 확인해 주세요."}
    assert client.post(url, json=attempt() | {"lesson_id": "unknown"}).status_code == 404
    assert client.get(url).json() == []


def test_diagram(fake_unit):
    node = dict(id="a", label="변수", shape="circle", x=10, y=5, size=80)
    nodes = [node, node | dict(id="b", label="출력", shape="rectangle")]
    edge = dict(source="a", target="b")
    graph = dict(nodes=nodes, edges=[edge])
    old = client.post(url, json=attempt()).json()
    body = attempt() | dict(diagram_before=graph, diagram_after=dict(nodes=[node], edges=[]))
    row = client.post(url, json=body).json()
    assert client.get(url).json() == [old, row]
    assert "diagram_before" not in old
    assert row["diagram_before"] == graph and row["diagram_after"] == body["diagram_after"]
    for invalid in [dict(nodes=[node]), dict(nodes=[node, node]), dict(edges=[edge, edge]),
                    dict(edges=[edge | dict(target="a")]), dict(nodes=[node | dict(size=0), nodes[1]])]:
        assert client.post(url, json=attempt() | dict(diagram_before=graph | invalid)).status_code == 422
    assert ask(independent=True, role="student", diagram=graph).status_code == 403
    request = practice.TutorRequest(**(question | dict(role="student", diagram=graph)))
    data = json.loads(ollama.prompt(request)[1]["content"])
    assert data == {"도형": [["원", "변수"], ["사각형", "출력"]],
                    "화살표(출발,도착)": [["변수", "출력"]], "설명": request.input}
    assert ollama.suitable("'변수'와 '출력'을 왜 연결했나요?", request)
    assert not ollama.suitable("'출력'과 '변수'를 왜 연결했나요?", request)


@pytest.mark.parametrize(("start", "end"), [("count", "print"), ("count", "output"), ("1", "2"), ("1", "3")])
def test_quoted_diagram_question(fake_unit, monkeypatch, start, end):
    monkeypatch.setenv("PROMETHEUS_LOCAL_AI", "ollama")  # 예전 Ollama 경로 (거르는 규칙은 LM Studio와 같다)
    node = dict(id="a", label=start, shape="circle", x=10, y=5, size=80)
    graph = dict(nodes=[node, node | dict(id="b", label=end)], edges=[dict(source="a", target="b")])
    payload = dict(role="student", diagram=graph)
    text = f"‘{start}’에서 '{end}'까지 왜 연결했나요?"

    async def post(client, endpoint, **kwargs):
        if endpoint == "show":
            return {"model_info": {"size": 8}}
        return {"message": {"content": text}, "done": True, "model": ollama.MODEL}

    monkeypatch.setattr(ollama, "_post", post)
    assert ask(**payload).json() == dict(source="ollama", text=text, model=ollama.MODEL)
    request = practice.TutorRequest(**(question | payload))
    for bad in [f"'{end}'와 '{start}'는 왜 연결했나요?", f"'{start}'와 'other'는 왜 연결했나요?",
                f"'{start}' '{end}'?", "print " + text, "3 " + text, "정답 " + text,
                "print(1) " + text, text + " 왜?", "가" * 100 + text, "'추가' " + text]:
        assert not ollama.suitable(bad, request)
    text = text.replace(start, "없는도형")
    assert ask(**payload).json() == dict(source="hint", text=unit["student_question"], model=None)


# --- LM Studio (기본 로컬 AI) -------------------------------------------------
from prometheus_mind import lmstudio, local_ai  # noqa: E402


def lm_reply(content="‘입력’은 무엇인가요?", finish="stop", model=None, state="loaded"):
    """LM Studio 서버를 흉내 내는 get·post. 보낸 요청은 calls에 모은다."""
    calls = []

    async def get(self, endpoint):
        calls.append(("GET", endpoint, None))
        assert not self.follow_redirects and not self.trust_env
        info = {"id": lmstudio.model(), "state": state}
        return lmstudio.httpx2.Response(200, json=info, request=lmstudio.httpx2.Request("GET", endpoint))

    async def post(self, endpoint, json):
        calls.append(("POST", endpoint, json))
        payload = {"model": model or lmstudio.model(),
                   "choices": [{"finish_reason": finish, "message": {"role": "assistant", "content": content}}]}
        return lmstudio.httpx2.Response(200, json=payload, request=lmstudio.httpx2.Request("POST", endpoint))

    return calls, get, post


@pytest.mark.parametrize("role", ["student", "tutor"])
def test_lmstudio(fake_unit, monkeypatch, role):
    calls, get, post = lm_reply()
    monkeypatch.setattr(lmstudio.httpx2.AsyncClient, "get", get)
    monkeypatch.setattr(lmstudio.httpx2.AsyncClient, "post", post)
    assert ask(role=role).json() == dict(source="lmstudio", text="‘입력’은 무엇인가요?", model=lmstudio.model())
    assert calls[0][1] == f"http://127.0.0.1:1234/api/v0/models/{lmstudio.model()}"
    assert calls[1][1] == "http://127.0.0.1:1234/v1/chat/completions"
    payload = calls[1][2]
    check_messages(payload["messages"], role)
    assert payload["reasoning_effort"] == "none" and "tools" not in payload


@pytest.mark.parametrize("bad", [
    dict(state="not-loaded"),         # 모델이 안 올라와 있으면 묻지 않는다
    dict(finish="length"),            # 길이 제한에 잘린 답
    dict(model="other"),              # 다른 모델이 답함
    dict(content="정답은 21인가요?"),  # 공개하면 안 되는 글
])
def test_lmstudio_falls_back(fake_unit, monkeypatch, bad):
    calls, get, post = lm_reply(**bad)
    monkeypatch.setattr(lmstudio.httpx2.AsyncClient, "get", get)
    monkeypatch.setattr(lmstudio.httpx2.AsyncClient, "post", post)
    assert ask().json() == dict(source="hint", model=None, text="첫 힌트")
    if "state" in bad:
        assert [c[0] for c in calls] == ["GET"]  # 학습 입력은 보내지 않았다


def test_local_ai_choice(fake_unit, monkeypatch):
    # ollama를 고르면 LM Studio에는 묻지 않고, 모르는 값이면 어디에도 묻지 않는다
    async def forbidden_get(*args, **kwargs):
        pytest.fail("LM Studio에 물으면 안 된다")

    asked = []

    async def fake_ollama(body, related=""):
        asked.append(body.role)
        return None

    monkeypatch.setattr(lmstudio.httpx2.AsyncClient, "get", forbidden_get)
    monkeypatch.setattr(ollama, "query", fake_ollama)
    for value in ("ollama", "cloud"):
        monkeypatch.setenv("PROMETHEUS_LOCAL_AI", value)
        assert ask().json()["source"] == "hint"
    assert asked == ["tutor"]  # ollama일 때 한 번만 물었다
    assert local_ai.provider() is None


# --- 튜터가 지금 단원과 학습자 코드를 본다 (로컬 RAG 1단계) ----------------------
def tutor_request(**kwargs):
    return practice.TutorRequest(**(dict(role="tutor", lesson_id="while-loops", input="반복이 안 끝나요",
                                         code="money = 0\nwhile money < 10000:\n    print(money)", independent=False) | kwargs))


def test_tutor_prompt_has_lesson_and_code_but_no_answers():
    lesson = practice.load_lesson("while-loops")
    text = "\n".join(m["content"] for m in ollama.prompt(tutor_request()))
    assert lesson.title in text and lesson.explanation in text and "while money < 10000" in text
    assert "변수와 출력" not in text                       # 예전에는 모든 단원이 이 수업으로 안내됐다
    for secret in [lesson.expected_output, lesson.independent_task, lesson.independent_expected_output, *lesson.hints]:
        assert secret not in text


@pytest.mark.parametrize("good", [
    "`money`의 값이 반복문 안에서 어떻게 변하고 있는지 확인해 보셨나요?",
    "`while money<10000`에서 조건은 언제 거짓이 될까요?",   # 띄어쓰기만 다른 학습자 코드
    "money는 한 바퀴를 돌 때마다 어떻게 달라지나요?",
])
def test_tutor_hint_allows_known_code(good):
    assert ollama.suitable(good, tutor_request())


@pytest.mark.parametrize("bad", [
    "`money = money + 3000`을 넣어 보시겠어요?",           # 처음 나온 코드 = 정답일 수 있다
    "money = money 더하기를 넣어 보시겠어요?",              # 백틱 없이 쓴 식
    "`total`을 확인해 보셨나요?", "total을 확인해 보셨나요?",  # 어디에도 없는 이름
    "정답은 무엇일까요?", "확인해 보세요.", "왜 그럴까요? 다시 볼까요?",
    "값을 真正히 바꾸고 있나요?", "값을 `money 확인해 보셨나요?", "첫 줄\n둘째 줄인가요?", "가" * 160 + "?",
])
def test_tutor_hint_rejects(bad):
    assert not ollama.suitable(bad, tutor_request())


def test_tutor_code_is_limited():
    assert ask(code="가" * 4001).status_code == 422


# --- 찾은 단원 글을 튜터에게도 준다 (로컬 RAG 3단계) ------------------------------
def test_untouched_starter_code_is_not_shown_as_learner_code():
    # 시작 코드의 안내문에 끌려가 "나머지" 질문에 기온을 묻던 문제
    starter = practice.load_lesson("conditionals").starter_code
    user = ollama.prompt(tutor_request(lesson_id="conditionals", code=starter + "\n"))[1]["content"]
    assert "현재 기온을 먼저 출력하고" not in user and "아직 작성하지 않음" in user
    user = ollama.prompt(tutor_request(lesson_id="conditionals", code=starter + "\nprint(temp)"))[1]["content"]
    assert "print(temp)" in user  # 한 줄이라도 쓰면 학습자의 코드다


@pytest.fixture
def ask_with_related(monkeypatch):
    """튜터 대신 받은 관련 글을 모으고, 검색(embed)은 테스트마다 바꿔 끼운다."""
    from prometheus_mind import lesson_search, local_ai
    seen = []

    async def query(body, related=""):
        seen.append(related)
        return practice.TutorResponse(source="lmstudio", text="무엇이 남나요?", model="m")

    def run(embed, role="tutor"):
        monkeypatch.setattr(local_ai, "query", query)
        monkeypatch.setattr(local_ai, "embed", embed)
        monkeypatch.setattr(lesson_search, "_vectors", {})
        answer = ask(lesson_id="conditionals", role=role, input="나머지는 어떻게 구해요?").json()
        assert answer["source"] == "lmstudio"  # 검색이 어떻게 되든 튜터는 답한다
        return seen.pop()
    return run


def test_related_lesson_is_given_to_tutor(ask_with_related):
    title = practice.load_lesson("operators").title

    async def embed(texts):  # 연산자 단원을 질문과 가장 가깝게 만든다
        return [[1.0, 0.0] if i == 0 or f"[{title}]" in t else [0.0, 1.0] for i, t in enumerate(texts)]
    related = ask_with_related(embed)
    assert related.startswith(f"「{title}」")
    user = ollama.prompt(tutor_request(), related)[1]["content"]
    assert related in user and user.index(related) < user.index("[질문]")


def test_tutor_answers_even_when_search_fails(ask_with_related, monkeypatch):
    from prometheus_mind import practice_api

    async def off(texts):
        return None  # 검색 모델이 꺼져 있으면 글자 비교 결과는 튜터에게 주지 않는다

    async def slow(texts):
        await asyncio.sleep(10)

    async def broken(texts):
        raise ValueError
    monkeypatch.setattr(practice_api, "SEARCH_LIMIT", 0.05)
    assert [ask_with_related(e) for e in (off, slow, broken)] == ["", "", ""]


def test_student_role_does_not_search(ask_with_related):
    async def never(texts):
        pytest.fail("AI 학생은 단원을 찾지 않는다")
    assert ask_with_related(never, role="student") == ""


def test_hidden_material_name_is_not_shown():
    assert not ollama.suitable("관련 글에서 찾아보셨나요?", tutor_request())


def test_eval_questions_are_valid():
    # 진짜 모델로 재는 시험 질문(evals/)이 없는 단원을 가리키거나 한쪽으로 치우치지 않게 한다
    from pathlib import Path
    questions = json.loads((Path(__file__).parent.parent / "evals/tutor_questions.json").read_text(encoding="utf-8"))
    assert [q["set"] for q in questions].count("연습") == [q["set"] for q in questions].count("확인") == 14
    for q in questions:
        assert q["lesson_id"] in practice.registered_lessons() and q["about"]
        practice.TutorRequest(role="tutor", lesson_id=q["lesson_id"], input=q["input"], code=q.get("code"), independent=False)
