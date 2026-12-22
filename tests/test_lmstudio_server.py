"""run.sh의 로컬 AI 자동 켜기·끄기. 진짜 LM Studio 대신 가짜 lms를 쓴다."""

import json
import subprocess

import pytest

from prometheus_mind import lmstudio, lmstudio_server as server

TUTOR, SEARCH = "gemma-4-e4b-it-qat", "text-embedding-qwen3-embedding-0.6b"


class FakeLms:  # LM Studio의 상태를 흉내 낸다. 받은 명령은 calls에 모은다
    def __init__(self, running=False, loaded=(), installed=(TUTOR, SEARCH), fail=None, port=1234):
        self.running, self.loaded, self.installed = running, set(loaded), installed
        self.fail, self.port, self.calls = fail, port, []

    def __call__(self, *args, timeout=30):
        if args[:2] == ("server", "status"):
            return json.dumps({"running": self.running, "port": self.port})
        if args[0] == "ps":
            return json.dumps([{"identifier": name} for name in self.loaded])
        if args[0] == "ls":
            return json.dumps([{"modelKey": name} for name in self.installed])
        self.calls.append(" ".join(args[:2]))
        if self.fail in args:
            raise server.LmsError("실패")
        if args[0] == "server":
            self.running = args[1] == "start"
            assert args[1] == "stop" or args[-2:] == ("--bind", "127.0.0.1")
        elif args[0] == "load":
            self.loaded.add(args[1])
        elif args[0] == "unload":
            self.loaded.remove(args[1])
        return ""


@pytest.fixture
def use(monkeypatch, tmp_path):
    for name in ["LOCAL_AI", "LOCAL_AI_START", "LMSTUDIO_PORT", "LMSTUDIO_MODEL", "LMSTUDIO_EMBED_MODEL"]:
        monkeypatch.delenv("PROMETHEUS_" + name, raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda path: False)  # 개발자의 .env를 읽지 않는다

    def install(**kwargs):
        fake = FakeLms(**kwargs)
        monkeypatch.setattr(server, "lms", fake)
        return fake, str(tmp_path / "state")
    return install


def test_starts_everything_and_stops_it(use, capsys):
    fake, state = use()
    assert server.main(["start", state]) == 0
    assert fake.running and fake.loaded == {TUTOR, SEARCH}
    assert "준비 완료" in capsys.readouterr().out
    assert server.main(["stop", state]) == 0
    assert not fake.running and not fake.loaded


def test_never_stops_what_the_user_started(use):
    fake, state = use(running=True, loaded=[TUTOR, "my-model"])
    server.main(["start", state])
    assert fake.calls == [f"load {SEARCH}"]
    server.main(["stop", state])
    assert fake.running and fake.loaded == {TUTOR, "my-model"}


def test_keeps_server_when_user_loaded_another_model_meanwhile(use):
    fake, state = use()
    server.main(["start", state])
    fake.loaded.add("my-model")
    server.main(["stop", state])
    assert fake.running and fake.loaded == {"my-model"}


def test_missing_model_is_not_downloaded(use, capsys):
    fake, state = use(installed=[TUTOR])
    assert server.main(["start", state]) == 0
    assert fake.loaded == {TUTOR} and not any("get" in call for call in fake.calls)
    out = capsys.readouterr().out
    assert SEARCH in out and "준비 완료" not in out


def test_failed_load_still_cleans_up(use, capsys):
    fake, state = use(fail=SEARCH)
    assert server.main(["start", state]) == 1
    assert "미리 써 둔 힌트" in capsys.readouterr().out
    assert server.main(["stop", state]) == 0  # 켜다 만 모델이 목록에 있어도 문제없다
    assert not fake.running and not fake.loaded


@pytest.mark.parametrize("name,value", [("PROMETHEUS_LOCAL_AI", "ollama"), ("PROMETHEUS_LOCAL_AI_START", "0")])
def test_can_be_turned_off(use, monkeypatch, name, value):
    fake, state = use()
    monkeypatch.setenv(name, value)
    assert server.main(["start", state]) == server.main(["stop", state]) == 0
    assert fake.calls == []


def test_other_port_is_left_alone(use):
    fake, state = use(running=True, port=9999)
    assert server.main(["start", state]) == 1
    assert fake.calls == []


def test_without_lm_studio(monkeypatch, tmp_path, capsys, use):
    monkeypatch.setattr(server.shutil, "which", lambda name: None)
    assert server.main(["start", str(tmp_path / "state")]) == 1
    assert "설치되어 있지 않습니다" in capsys.readouterr().out


@pytest.mark.parametrize("result", [subprocess.TimeoutExpired("lms", 1), OSError(), subprocess.CompletedProcess([], 1, "", "")])
def test_lms_problems_become_lms_error(monkeypatch, result):
    def run(*args, **kwargs):
        if isinstance(result, Exception):
            raise result
        return result
    monkeypatch.setattr(server.shutil, "which", lambda name: "/fake/lms")
    monkeypatch.setattr(server.subprocess, "run", run)
    with pytest.raises(server.LmsError):
        server.lms("ps")


def test_model_names_follow_env_read_later(monkeypatch):
    # .env는 프로그램이 뜬 뒤에 읽는다. 그래도 바뀐 이름을 써야 한다. 빈 값은 기본 모델이다
    monkeypatch.setenv("PROMETHEUS_LMSTUDIO_MODEL", "other")
    monkeypatch.setenv("PROMETHEUS_LMSTUDIO_EMBED_MODEL", "")
    assert lmstudio.model() == "other" and lmstudio.embed_model() == SEARCH
