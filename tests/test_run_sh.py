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
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from prometheus_mind.demo import DEMO_EMAIL, DEMO_PASSWORD

# run.sh는 bash 스크립트(Mac·Linux·Codespaces용)다. Windows에는 bash 경로 규칙·sleep·pgrep이 없어서
# 코드가 아니라 환경 때문에 실패한다 → 파일 전체를 건너뛴다 (Windows는 README의 "터미널 두 개" 방식으로 실행)
# 아래 pgrep 호출보다 먼저 있어야 한다 (Windows에서 pgrep을 부르면 파일을 읽는 순간 오류)
if sys.platform == "win32":
    pytest.skip("run.sh는 bash 전용이라 Windows에서는 확인하지 않습니다", allow_module_level=True)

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
        PROMETHEUS_LOCAL_AI_START="0",  # 테스트가 진짜 LM Studio를 켜지 않게 한다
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


# --- 2-1. 포트 주인을 확인할 수 없거나, 늦게 켜진 다른 API가 있을 때 ------------

def test_missing_lsof_stops_before_anything_starts(tmp_path):
    # lsof만 빠진 PATH를 만든다: 필요한 도구만 링크해 둔 폴더 하나를 PATH로 쓴다
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for tool in ("dirname", "uv", "node", "npm", "curl"):
        found = shutil.which(tool)
        if found is None:
            pytest.skip(f"{tool}이 없다")
        (bin_dir / tool).symlink_to(found)
    api_port, web_port = free_port(), free_port()
    demo_path, before = saved_demo(tmp_path)
    env = make_env(tmp_path, api_port, web_port)
    env["PATH"] = str(bin_dir)
    result = subprocess.run(
        [shutil.which("bash"), str(RUN_SH), "--demo-reset"], env=env, capture_output=True, text=True, timeout=60
    )
    assert result.returncode != 0
    assert "lsof가 없습니다" in result.stdout
    assert "apt-get install -y lsof" in result.stdout  # 무엇을 설치해야 하는지 알려 준다
    assert "준비 완료" not in result.stdout
    assert not is_listening(api_port)
    assert not is_listening(web_port)
    assert demo_path.read_bytes() == before


class FakeApi:  # 사전 검사가 끝난 뒤에 늦게 켜진 "다른 사람의 API" 역할. health에 ok로 답한다
    def __init__(self, port):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = b'{"status":"ok"}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):  # 테스트 출력을 어지럽히지 않는다
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def test_foreign_api_after_precheck_never_starts_web(tmp_path):
    # 가짜 uv: sync는 바로 성공, run은 "느리게 켜지는 API"처럼 포트를 잡지 않고 기다리기만 한다.
    # 그 사이 테스트가 같은 포트에 다른 API(FakeApi)를 켠다. run.sh는 이것이 자기 것이 아님을 알아채고
    # 화면 서버(npm run dev)를 한 번도 켜지 않은 채 실패해야 한다.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    marker = tmp_path / "uv-run.pid"
    npm_log = tmp_path / "npm.log"
    (bin_dir / "uv").write_text(
        '#!/bin/sh\ncase "$1" in\n  sync) exit 0 ;;\n  run) case "$*" in *prometheus_mind.demo*) exit 0 ;; esac; echo $$ > "$FAKE_UV_MARKER"; exec sleep 300 ;;\nesac\nexit 1\n'
    )
    (bin_dir / "npm").write_text(
        '#!/bin/sh\necho "$*" >> "$FAKE_NPM_LOG"\n[ "$1" = ci ] && exit 0\nexit 1\n'  # ci는 성공한 척, 그 밖(run dev)은 기록만
    )
    for tool in ("uv", "npm"):
        (bin_dir / tool).chmod(0o755)
    api_port, web_port = free_port(), free_port()
    demo_path, before = saved_demo(tmp_path)
    env = make_env(tmp_path, api_port, web_port, path_prefix=bin_dir)
    env.update(FAKE_UV_MARKER=str(marker), FAKE_NPM_LOG=str(npm_log))

    proc = subprocess.Popen(
        ["bash", str(RUN_SH), "--demo"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, start_new_session=True,
    )
    fake_api = None
    try:
        end = time.time() + 60
        while not (marker.exists() and marker.read_text().strip()):  # 사전 검사를 통과하고 API를 켜기 시작했다
            assert proc.poll() is None, proc.stdout.read()
            assert time.time() < end, "run.sh가 API를 켜는 단계까지 가지 못했다"
            time.sleep(0.1)
        fake_api = FakeApi(api_port)  # 이제서야 다른 API가 8000(여기서는 임의 포트)을 잡는다
        out, _ = proc.communicate(timeout=90)
        assert proc.returncode != 0
        assert "다른 프로그램이 쓰고 있어" in out
        assert "준비 완료" not in out
        npm_calls = npm_log.read_text() if npm_log.exists() else ""
        assert "run dev" not in npm_calls  # 화면 서버는 한 번도 켜지 않았다
        assert not is_listening(web_port)
        assert get_json(f"http://127.0.0.1:{api_port}/api/health") == {"status": "ok"}  # 다른 사람의 API는 그대로
        slow_api_pid = int(marker.read_text())
        for _ in range(50):  # 이 스크립트가 켠 (느린) API 프로세스는 정리되었다
            try:
                os.kill(slow_api_pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.1)
        else:
            raise AssertionError("run.sh가 켠 API 프로세스가 남아 있다")
        assert demo_path.read_bytes() == before  # 저장된 시연 기록은 그대로
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=30)
        if fake_api is not None:
            fake_api.close()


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


def get_json(url, cookie=None):
    request = urllib.request.Request(url, headers={"Cookie": cookie} if cookie else {})
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.loads(response.read())


def demo_login(port):  # 시연 계정으로 로그인하고 쿠키를 돌려준다 (0024 6항)
    body = json.dumps({"email": DEMO_EMAIL, "password": DEMO_PASSWORD}).encode()
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/auth/login", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.headers["Set-Cookie"].split(";")[0]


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
        records = get_json(f"http://localhost:{web_port}/api/records", demo_login(api_port))  # 화면 프록시가 이 API로 간다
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
def test_remote_serves_only_built_screen(tmp_path):  # 원격 접속: Tailscale 주소는 되고, 저장소 파일은 안 보인다
    api_port, web_port = free_port(), free_port()
    app = Running(make_env(tmp_path, api_port, web_port), "--demo", "--remote")

    def fetch(path, host):
        request = urllib.request.Request(f"http://127.0.0.1:{web_port}{path}", headers={"Host": host})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    try:
        app.wait_ready()
        assert f"tailscale serve {web_port}" in app.output()
        host = "my-mac.example.ts.net"
        assert fetch("/api/health", host) == (200, b'{"status":"ok"}')
        assert fetch("/", host)[0] == 200
        assert fetch("/", "evil.example.com")[0] == 403  # 모르는 주소로 온 요청은 거부한다
        # 개발 서버라면 파일 내용이 나온다. 여기서는 파일 대신 404나 첫 화면만 나와야 한다
        secret = tmp_path / "demo" / "demo.db"
        for file in (secret, ROOT / "demo" / "records.json"):
            assert file.exists()
            assert fetch(f"/@fs{file}", host)[1] != file.read_bytes()
        assert app.ctrl_c() == 130
        assert not is_listening(web_port)
    finally:
        app.force_stop()


@FULL_RUN_SKIP
def test_demo_reset_restores_original_records(tmp_path):
    api_port, web_port = free_port(), free_port()
    demo_path, _ = saved_demo(tmp_path)
    attempts = demo_path.with_name("attempts.json")
    attempts.write_text("[]")
    run = Running(make_env(tmp_path, api_port, web_port), "--demo-reset")
    try:
        run.wait_ready()
        assert demo_path.read_bytes() == DEMO_SOURCE.read_bytes()
        assert attempts.read_bytes() == DEMO_SOURCE.with_name("attempts.json").read_bytes()
        assert len(get_json(f"http://127.0.0.1:{api_port}/api/attempts", demo_login(api_port))) == 3
        assert len(get_json(f"http://127.0.0.1:{api_port}/api/records", demo_login(api_port))) == len(
            json.loads(DEMO_SOURCE.read_text(encoding="utf-8"))
        )
        assert run.ctrl_c() == 130
        assert not is_listening(api_port)
        assert not is_listening(web_port)
    finally:
        run.force_stop()


# --- 4. 시연 초기화가 실패하거나 같은 폴더를 두 번 쓸 때 (#59) ---------------------

def failing_npm(tmp_path):  # 항상 실패하는 가짜 npm (API는 켜지지만 화면은 켜지지 못한다)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake_npm = bin_dir / "npm"
    fake_npm.write_text("#!/bin/sh\necho 'fake npm failure' >&2\nexit 1\n")
    fake_npm.chmod(0o755)
    return bin_dir


def test_demo_reset_failure_restores_saved_demo(tmp_path):
    # --demo-reset이 기록을 초기화한 뒤 화면 서버 시작에 실패하면, 초기화 전 기록(기록·시도)으로 되돌린다
    api_port, web_port = free_port(), free_port()
    demo_path, before = saved_demo(tmp_path)
    attempts = demo_path.with_name("attempts.json")
    attempts.write_text('[{"id": "saved-attempt"}]')
    demo_db = demo_path.with_name("demo.db")
    demo_db.write_bytes(b"saved-db")
    env = make_env(tmp_path, api_port, web_port, path_prefix=failing_npm(tmp_path))
    backup_root = tmp_path / "tmp"
    backup_root.mkdir()
    env["TMPDIR"] = str(backup_root)
    result = run_once(env, "--demo-reset")
    assert result.returncode != 0
    assert "준비 완료" not in result.stdout
    assert demo_path.read_bytes() == before
    assert attempts.read_text() == '[{"id": "saved-attempt"}]'
    assert demo_db.read_bytes() == b"saved-db"
    assert list(backup_root.glob("prometheus-demo-backup.*")) == []  # 사본은 남기지 않는다 (uv의 잠금 파일은 상관없다)
    assert not (demo_path.parent / ".run.lock").exists()  # 잠금도 풀었다
    assert not is_listening(api_port)


def test_same_demo_folder_in_use_is_refused_even_on_other_ports(tmp_path):
    # 다른 포트로 켠 run.sh가 같은 시연 폴더를 쓰고 있으면(잠금 주인이 살아 있으면) 초기화하지 않고 멈춘다
    api_port, web_port = free_port(), free_port()
    demo_path, before = saved_demo(tmp_path)
    lock = demo_path.parent / ".run.lock"
    lock.mkdir()
    holder = subprocess.Popen(["sleep", "60"])  # 살아 있는 다른 run.sh 역할
    try:
        (lock / "pid").write_text(str(holder.pid))
        result = run_once(make_env(tmp_path, api_port, web_port), "--demo-reset")
        assert result.returncode != 0
        assert "같은 기록 폴더" in result.stdout
        assert demo_path.read_bytes() == before
        assert (lock / "pid").read_text() == str(holder.pid)  # 남의 잠금은 건드리지 않는다
        assert not is_listening(api_port)
    finally:
        holder.kill()
        holder.wait()


def test_stale_lock_from_finished_run_is_taken_over(tmp_path):
    # 주인이 이미 끝난 잠금(강제 종료 등)은 지우고 진행한다. 진행한 뒤 실패해도 기록은 되돌린다
    api_port, web_port = free_port(), free_port()
    demo_path, before = saved_demo(tmp_path)
    lock = demo_path.parent / ".run.lock"
    lock.mkdir()
    finished = subprocess.Popen(["true"])
    finished.wait()
    (lock / "pid").write_text(str(finished.pid))
    result = run_once(make_env(tmp_path, api_port, web_port, path_prefix=failing_npm(tmp_path)), "--demo-reset")
    assert "같은 기록 폴더" not in result.stdout
    assert "시연 기록을 처음 상태" in result.stdout  # 잠금을 넘어 초기화 단계까지 갔다
    assert demo_path.read_bytes() == before  # 화면을 켜지 못해 되돌렸다
    assert not lock.exists()


# --- 5. 화면 서버의 부모(npm)만 강제로 죽었을 때 (#60) ----------------------------

def parent_of(pid):
    out = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return int(out) if out else None


@FULL_RUN_SKIP
def test_npm_killed_leaves_no_server_and_same_ports_restart(tmp_path):
    api_port, web_port = free_port(), free_port()
    env = make_env(tmp_path, api_port, web_port)
    run = Running(env, "--demo")
    try:
        run.wait_ready()
        # 화면 포트를 듣는 프로세스(vite)에서 위로 올라가, run.sh 바로 아래의 npm 프로세스를 찾는다
        vite = int(subprocess.run(["lsof", "-nP", "-t", f"-iTCP:{web_port}", "-sTCP:LISTEN"],
                                  capture_output=True, text=True).stdout.split()[0])
        npm = vite
        while parent_of(npm) not in (run.proc.pid, None, 1):
            npm = parent_of(npm)
        assert parent_of(npm) == run.proc.pid
        os.kill(npm, signal.SIGKILL)  # 정리할 틈 없이 부모만 죽인다
        assert run.proc.wait(timeout=60) != 0
        for _ in range(100):
            if not is_listening(api_port) and not is_listening(web_port):
                break
            time.sleep(0.1)
        assert not is_listening(api_port), "API가 남았다"
        assert not is_listening(web_port), "화면 서버(vite)가 남았다"
    finally:
        run.force_stop()

    again = Running(env, "--demo")  # 같은 포트로 다시 켤 수 있다
    try:
        again.wait_ready()
        assert again.ctrl_c() == 130
        assert not is_listening(web_port)
    finally:
        again.force_stop()


# --- 6. 로컬 AI 자동 켜기 (가짜 lms) --------------------------------------------

FAKE_LMS = '''#!/bin/sh
# LM Studio의 lms를 흉내 낸다. 켜고 끈 명령만 기록하고, 켠 모델은 파일로 기억한다
case "$1 $2" in
  "server status") echo '{"running":false,"port":1234}'; exit 0 ;;
  "ls --json") echo '[{"modelKey":"tutor-m"},{"modelKey":"search-m"}]'; exit 0 ;;
  "ps --json")
    out=""; for f in "$FAKE_LMS_DIR"/m-*; do [ -e "$f" ] && out="$out,{\\"identifier\\":\\"${f##*/m-}\\"}"; done
    echo "[${out#,}]"; exit 0 ;;
esac
echo "$1 $2" >> "$FAKE_LMS_DIR/log"
case "$1" in load) touch "$FAKE_LMS_DIR/m-$2" ;; unload) rm "$FAKE_LMS_DIR/m-$2" ;; esac
'''


@FULL_RUN_SKIP
def test_local_ai_starts_with_app_and_stops_with_ctrl_c(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "lms").write_text(FAKE_LMS)
    (bin_dir / "lms").chmod(0o755)
    env = make_env(tmp_path, free_port(), free_port(), path_prefix=bin_dir)
    env.update(PROMETHEUS_LOCAL_AI_START="1", PROMETHEUS_LOCAL_AI="lmstudio", FAKE_LMS_DIR=str(tmp_path),
               PROMETHEUS_LMSTUDIO_MODEL="tutor-m", PROMETHEUS_LMSTUDIO_EMBED_MODEL="search-m", TMPDIR=str(tmp_path))
    run = Running(env, "--demo")
    try:
        run.wait_ready()
        end = time.time() + 20
        while "로컬 AI 준비 완료" not in run.output() and time.time() < end:
            time.sleep(0.1)
        log = tmp_path / "log"
        assert log.read_text().splitlines() == ["server start", "load tutor-m", "load search-m"]
        assert run.ctrl_c() == 130
        assert log.read_text().splitlines()[3:] == ["unload tutor-m", "unload search-m", "server stop"]
        assert not list(tmp_path.glob("prometheus-local-ai.*"))  # 켠 목록 파일도 지운다
    finally:
        run.force_stop()
