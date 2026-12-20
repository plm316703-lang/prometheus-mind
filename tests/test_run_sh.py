# run.sh(한 줄 실행 스크립트)의 안전장치를 확인한다 (0017 발표 준비, AI 작성)
# 모든 테스트는 임의의 빈 포트와 임시 폴더의 가짜 기록만 쓴다. 8000·5173이나 개인 기록(my_data/)은 건드리지 않는다.
# 큰 흐름: 포트가 이미 쓰이면 멈추는가 → 설치·시작 실패 때 자기가 켠 것만 정리하는가
#        → (화면 의존성이 깔린 컴퓨터에서만) 정상 시작·중복 실행 거부·Ctrl+C 종료·시연 기록 보존/초기화
import json
import os
import shutil
import signal
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
RUN_SH = ROOT / "run.sh"
DEMO_SOURCE = ROOT / "demo" / "records.json"
WEB_READY = (ROOT / "web" / "node_modules" / ".package-lock.json").exists()  # npm ci를 마친 컴퓨터인지
# Vite 8은 한 프로젝트에 개발 서버를 하나만 허용한다(command-lock). 개발자가 이미 화면을 켜 두었으면
# 실제로 켜 보는 테스트는 건너뛴다. 그 서버는 끄지 않는다.
VITE_RUNNING = subprocess.run(
    ["pgrep", "-f", str(ROOT / "web" / "node_modules" / ".bin" / "vite")], capture_output=True
).returncode == 0 if shutil.which("pgrep") else False
FULL_RUN_SKIP = pytest.mark.skipif(
    not WEB_READY or VITE_RUNNING,
    reason="web/node_modules가 없거나(cd web && npm ci), 이 프로젝트의 Vite가 이미 켜져 있다",
)

pytestmark = pytest.mark.skipif(
    shutil.which("bash") is None or shutil.which("node") is None or shutil.which("uv") is None,
    reason="run.sh는 bash, node, uv가 있어야 실행된다",
)


def free_port():  # 운영체제가 골라 준 빈 포트 번호
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def is_listening(port):  # 그 포트에 누가 듣고 있으면 True
    for host in ("127.0.0.1", "::1"):
        family = socket.AF_INET6 if ":" in host else socket.AF_INET
        with socket.socket(family) as s:
            s.settimeout(0.5)
            if s.connect_ex((host, port)) == 0:
                return True
    return False


def make_env(tmp_path, api_port, web_port, path_prefix=None):  # 임시 폴더와 임의 포트만 쓰도록 환경 변수를 만든다
    env = dict(os.environ)
    env.pop("CODESPACES", None)
    env.update(
        PROMETHEUS_API_PORT=str(api_port),
        PROMETHEUS_WEB_PORT=str(web_port),
        PROMETHEUS_DATA_DIR=str(tmp_path / "local"),
        PROMETHEUS_DEMO_DATA_DIR=str(tmp_path / "demo"),
    )
    if path_prefix:
        env["PATH"] = f"{path_prefix}{os.pathsep}{env['PATH']}"
    return env


def saved_demo(tmp_path):  # "시연 중에 저장한 기록"을 흉내 낸다: 원본에서 한 건을 뺀 목록
    records = json.loads(DEMO_SOURCE.read_text(encoding="utf-8"))[:-1]
    demo_dir = tmp_path / "demo"
    demo_dir.mkdir()
    path = demo_dir / "records.json"
    path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    return path, path.read_bytes()


def run_once(env, *args):  # run.sh를 끝날 때까지 실행한다 (실패해서 곧 끝나야 하는 경우)
    return subprocess.run(
        ["bash", str(RUN_SH), *args], env=env, capture_output=True, text=True, timeout=180
    )


# --- 1. 이미 쓰이는 포트 -------------------------------------------------

@pytest.mark.parametrize("busy", ["api", "web"])
def test_busy_port_stops_and_keeps_demo_records(tmp_path, busy):
    api_port, web_port = free_port(), free_port()
    demo_path, before = saved_demo(tmp_path)
    with socket.socket() as other:  # 다른 사람이 켜 둔 서버 역할
        other.bind(("127.0.0.1", api_port if busy == "api" else web_port))
        other.listen()
        result = run_once(make_env(tmp_path, api_port, web_port), "--demo-reset")
        assert result.returncode != 0
        assert "이미 다른 프로그램이 쓰고 있습니다" in result.stdout
        assert "준비 완료" not in result.stdout
        assert demo_path.read_bytes() == before  # 실패한 실행은 시연 기록을 되돌리지 않는다
        other.settimeout(2)
        with socket.create_connection(("127.0.0.1", other.getsockname()[1]), timeout=2):
            pass  # 다른 사람의 서버는 그대로 살아 있다


# --- 2. 설치·시작 실패 ---------------------------------------------------

def test_npm_failure_exits_nonzero_and_leaves_nothing_running(tmp_path):
    # 가짜 npm은 항상 실패한다. 화면 의존성이 없으면 "npm ci 실패", 있으면 "화면 서버 시작 실패"가 된다.
    # 어느 쪽이든 실패 코드로 끝나고, 이 스크립트가 켰던 API도 남지 않아야 한다.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake_npm = bin_dir / "npm"
    fake_npm.write_text("#!/bin/sh\necho 'fake npm failure' >&2\nexit 1\n")
    fake_npm.chmod(0o755)
    api_port, web_port = free_port(), free_port()
    demo_path, before = saved_demo(tmp_path)
    result = run_once(make_env(tmp_path, api_port, web_port, path_prefix=bin_dir), "--demo")
    assert result.returncode != 0
    assert "준비 완료" not in result.stdout
    assert not is_listening(api_port)
    assert not is_listening(web_port)
    assert demo_path.read_bytes() == before  # --demo는 이미 저장된 시연 기록을 덮어쓰지 않는다


# --- 3. 실제로 켜 보기 (화면 의존성이 깔린 컴퓨터에서만) ----------------------

class Running:  # 백그라운드로 켠 run.sh 하나. 출력을 모으고, Ctrl+C처럼 끌 수 있다
    def __init__(self, env, *args):
        self.proc = subprocess.Popen(
            ["bash", str(RUN_SH), *args], env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, start_new_session=True,  # 새 프로세스 그룹 = 터미널 하나
        )
        self.lines = []
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.proc.stdout:
            self.lines.append(line)

    def output(self):
        return "".join(self.lines)

    def wait_ready(self, timeout=120):
        end = time.time() + timeout
        while time.time() < end:
            if "준비 완료" in self.output():
                return
            if self.proc.poll() is not None:
                break
            time.sleep(0.3)
        raise AssertionError("run.sh가 준비되지 않았다:\n" + self.output())

    def ctrl_c(self):  # 터미널의 Ctrl+C와 같다: 그룹 전체에 SIGINT
        os.killpg(self.proc.pid, signal.SIGINT)
        return self.proc.wait(timeout=30)

    def force_stop(self):  # 테스트가 중간에 실패해도 남기지 않는다
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
            self.proc.wait(timeout=30)


def get_json(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.loads(response.read())


@FULL_RUN_SKIP
def test_demo_start_duplicate_refused_and_ctrl_c_stops(tmp_path):
    api_port, web_port = free_port(), free_port()
    env = make_env(tmp_path, api_port, web_port)
    demo_path, before = saved_demo(tmp_path)
    first = Running(env, "--demo")
    try:
        first.wait_ready()
        out = first.output()
        assert f"http://localhost:{web_port}" in out  # 정해 준 포트 그대로 (--strictPort)
        assert "이전 시연 기록을 그대로 이어 씁니다" in out
        assert get_json(f"http://127.0.0.1:{api_port}/api/health") == {"status": "ok"}
        records = get_json(f"http://localhost:{web_port}/api/records")  # 화면 프록시가 이 API로 간다
        assert len(records) == len(json.loads(before))  # 저장된 시연 기록 그대로 (초기화되지 않음)

        # 같은 포트로 한 번 더 실행하면(중복) 거부하고, 시연 기록도 첫 실행도 그대로다
        second = run_once(env, "--demo-reset")
        assert second.returncode != 0
        assert "이미 다른 프로그램이 쓰고 있습니다" in second.stdout
        assert demo_path.read_bytes() == before
        assert get_json(f"http://127.0.0.1:{api_port}/api/health") == {"status": "ok"}

        assert first.ctrl_c() == 130
        assert "끝났습니다" in first.output()
        assert not is_listening(api_port)
        assert not is_listening(web_port)
    finally:
        first.force_stop()


@FULL_RUN_SKIP
def test_demo_reset_restores_original_records(tmp_path):
    api_port, web_port = free_port(), free_port()
    demo_path, _ = saved_demo(tmp_path)
    run = Running(make_env(tmp_path, api_port, web_port), "--demo-reset")
    try:
        run.wait_ready()
        assert demo_path.read_bytes() == DEMO_SOURCE.read_bytes()
        assert len(get_json(f"http://127.0.0.1:{api_port}/api/records")) == len(
            json.loads(DEMO_SOURCE.read_text(encoding="utf-8"))
        )
        assert run.ctrl_c() == 130
        assert not is_listening(api_port)
        assert not is_listening(web_port)
    finally:
        run.force_stop()
