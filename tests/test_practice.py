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
            independent_expected_output="2")
question = dict(role="tutor", lesson_id="variables", independent=False, input="현재 입력")


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", str(tmp_path / "normal"))
    monkeypatch.setattr(ollama.httpx2.AsyncClient, "post", forbidden)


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


def test_blocked():
    assert ask(independent=True).status_code == 403
    for bad in [dict(independent=0), dict(history=[]), dict(input=" "), dict(role="system")]:
        assert ask(**bad).status_code == 422


@pytest.mark.parametrize("role", ["student", "tutor"])
def test_local(fake_unit, monkeypatch, role, caplog):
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
    assert payload["messages"] == [{"role": "system", "content": ollama.ROLES[role]},
                                   {"role": "user", "content": question["input"]}]
    assert "tools" not in payload and payload["think"] is False
    assert question["input"] not in caplog.text


def test_timeout_and_remote(fake_unit, monkeypatch):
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
