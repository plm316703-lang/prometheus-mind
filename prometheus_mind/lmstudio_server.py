"""run.sh를 켤 때 LM Studio 서버와 모델 두 개를 자동으로 켜고, 끌 때 정리한다 (AI 작성: Claude).

큰 그림
- start: LM Studio의 명령 도구(lms)로 서버 → 튜터 모델 → 검색 모델 순서로 켠다.
         이미 켜져 있는 것은 건너뛰고, 새로 켜는 것만 "켠 목록" 파일에 적는다.
- stop:  켠 목록에 적힌 것만 끈다. 사용자가 LM Studio에서 직접 켠 것은 건드리지 않는다.

지키는 것
- 모델을 내려받지 않는다. 컴퓨터에 없으면 안내만 한다.
- 실패해도 앱은 계속 켜진다. 튜터는 미리 써 둔 힌트로 대신한다.
- 서버는 내 컴퓨터(127.0.0.1)에서만 받게 켠다.

쓰는 법 (run.sh가 부른다): python -m prometheus_mind.lmstudio_server start|stop <켠 목록 파일>
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from prometheus_mind import lmstudio

CONTEXT = "16384"  # 튜터 모델이 한 번에 읽을 길이. 4명이 동시에 물어도 한 명당 4096토큰씩 쓴다
PARALLEL = "4"     # 동시에 답할 수 있는 수
FALLBACK = "튜터는 미리 써 둔 힌트로 동작합니다."


class LmsError(Exception):
    """lms 명령이 없거나, 실패했거나, 너무 오래 걸렸다."""


def lms(*args: str, timeout: int = 30) -> str:
    # 터미널에서 찾을 수 없으면 LM Studio가 설치하는 기본 위치를 본다
    path = shutil.which("lms") or shutil.which(str(Path.home() / ".lmstudio/bin/lms"))
    if path is None:
        raise LmsError("LM Studio가 설치되어 있지 않습니다")
    try:
        done = subprocess.run([path, *args], capture_output=True, text=True, timeout=timeout,
                              stdin=subprocess.DEVNULL)  # 질문이 나와도 기다리지 않는다
    except (OSError, subprocess.TimeoutExpired):
        raise LmsError(f"lms {args[0]} 명령이 끝나지 않았습니다") from None
    if done.returncode != 0:
        raise LmsError(f"lms {args[0]} 명령이 실패했습니다")
    return done.stdout


def _json(*args: str):
    try:
        return json.loads(lms(*args))
    except ValueError:
        raise LmsError(f"lms {args[0]}의 답을 읽지 못했습니다") from None


def _loaded() -> set[str]:
    return {row["identifier"] for row in _json("ps", "--json")}


def _server() -> dict:
    return _json("server", "status", "--json", "--quiet")


# ---- 켜기 ----

def start(state: Path) -> None:
    if os.environ.get("PROMETHEUS_LOCAL_AI", "lmstudio") != "lmstudio":
        return  # Ollama 등을 고른 경우에는 LM Studio를 켜지 않는다
    if os.environ.get("PROMETHEUS_LOCAL_AI_START", "1") == "0":
        return  # 자동으로 켜지 않도록 설정했다

    def remember(line: str) -> None:
        # 켜기 "전에" 적는다. 켜는 도중에 Ctrl+C를 눌러도 stop이 무엇을 끌지 알 수 있다
        with state.open("a", encoding="utf-8") as file:
            file.write(line + "\n")

    print("🤖 로컬 AI를 켜는 중입니다. 앱은 먼저 써도 됩니다.", flush=True)
    server = _server()
    if server["running"] and str(server["port"]) != lmstudio.port():
        raise LmsError(f"LM Studio 서버가 다른 포트({server['port']})에서 켜져 있습니다")
    if not server["running"]:
        remember("server")
        lms("server", "start", "--port", lmstudio.port(), "--bind", "127.0.0.1", timeout=60)

    installed = {row["modelKey"] for row in _json("ls", "--json")}
    loaded = _loaded()
    missing = []
    for name, options in [(lmstudio.model(), ["-c", CONTEXT, "--parallel", PARALLEL]), (lmstudio.embed_model(), [])]:
        if name in loaded:
            continue
        if name not in installed:
            missing.append(name)
            continue
        remember(f"model {name}")
        lms("load", name, "--identifier", name, *options, "-y", timeout=180)

    if missing:
        print(f"⚠️  LM Studio에 없는 모델: {', '.join(missing)}\n"
              "   LM Studio에서 내려받거나 .env의 모델 이름을 확인하세요. 그 기능은 AI 없이 동작합니다.", flush=True)
    else:
        print("🤖 로컬 AI 준비 완료 (튜터와 단원 검색)", flush=True)


# ---- 끄기 ----

def stop(state: Path) -> None:
    ours = state.read_text(encoding="utf-8").splitlines() if state.exists() else []
    failed = []
    for line in ours:
        if line.startswith("model "):
            name = line.removeprefix("model ")
            try:
                if name in _loaded():  # 켜는 도중에 멈췄으면 아직 없을 수 있다
                    lms("unload", name)
            except LmsError:
                failed.append(name)
    if "server" in ours and not failed:
        # 그사이 사용자가 다른 모델을 켰으면 쓰는 중일 수 있으니 서버를 남긴다
        if _loaded():
            print("🤖 LM Studio에서 다른 모델을 쓰고 있어 서버는 켜 둡니다.", flush=True)
        else:
            lms("server", "stop")
    if failed:
        raise LmsError(f"끄지 못한 모델: {', '.join(failed)}. LM Studio에서 확인하세요")
    if ours:
        print("🤖 자동으로 켠 로컬 AI를 정리했습니다.", flush=True)


def main(argv: list[str]) -> int:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).parent.parent / ".env")  # API와 같은 설정을 쓴다. 이미 있는 환경 변수가 우선한다
    command, state = argv
    try:
        {"start": start, "stop": stop}[command](Path(state))
        return 0
    except (LmsError, KeyError, TypeError) as error:
        reason = error if isinstance(error, LmsError) else "lms의 답이 예상과 다릅니다"
        print(f"⚠️  로컬 AI: {reason}." + (f" {FALLBACK}" if command == "start" else ""), flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
