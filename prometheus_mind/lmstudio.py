"""LM Studio 로컬 서버(127.0.0.1)에 튜터·AI 학생 질문을 요청한다. 로컬 전용.

큰 그림
- 질문 글(prompt)과 공개해도 되는지 거르는 규칙(suitable)은 ollama.py와 똑같이 쓴다.
  어느 로컬 AI를 쓰든 화면에 나가는 글의 기준이 같아야 하기 때문이다.
- 다른 점은 요청 형식뿐이다. LM Studio는 OpenAI 호환 주소(/v1)를 쓴다.
- 대화 이력·파일·도구는 보내지 않는다. 내 컴퓨터(127.0.0.1) 밖으로는 요청하지 않는다.
- 15초 안에 알맞은 답이 오지 않으면 None을 돌려준다. 그러면 API가 사전 작성 힌트로 바꾼다 (0018 5항).
"""

import asyncio
import os

import httpx2

from prometheus_mind.ollama import TIMEOUT, prompt, suitable
from prometheus_mind.practice import TutorRequest, TutorResponse

# 주소는 내 컴퓨터로 고정한다. 포트만 LM Studio 설정에 맞춰 바꿀 수 있다 (기본 1234)
PORT = os.environ.get("PROMETHEUS_LMSTUDIO_PORT", "1234")
BASE = f"http://127.0.0.1:{PORT}"
# LM Studio에 이미 불러온(loaded) 모델 이름. `lms ps`나 LM Studio 화면에서 확인한다
MODEL = os.environ.get("PROMETHEUS_LMSTUDIO_MODEL", "qwen/qwen4-35b-a3b")


async def _loaded(client: httpx2.AsyncClient) -> bool:
    # 모델이 이미 메모리에 올라와 있을 때만 묻는다.
    # 안 올라와 있으면 LM Studio가 그 자리에서 불러오느라 15초를 넘기므로, 처음부터 사전 작성 힌트로 넘긴다
    response = await client.get(f"{BASE}/api/v0/models/{MODEL}")
    response.raise_for_status()
    info = response.json()
    return isinstance(info, dict) and info.get("id") == MODEL and info.get("state") == "loaded"


async def query(body: TutorRequest | None = None) -> TutorResponse | None:
    try:
        async with asyncio.timeout(TIMEOUT), httpx2.AsyncClient(
            trust_env=False, follow_redirects=False, timeout=TIMEOUT
        ) as client:
            if not await _loaded(client) or body is None:
                return None  # body가 없으면 예열(모델이 올라와 있는지 확인)만 한다
            response = await client.post(f"{BASE}/v1/chat/completions", json={
                "model": MODEL,
                "messages": prompt(body),
                "stream": False,
                # 생각(reasoning) 단계를 끈다. 켜 두면 짧은 답 대신 생각 글만 쓰다가 길이 제한에 걸린다
                "reasoning_effort": "none",
                "max_tokens": 128,
                "temperature": 0.2,
                "seed": 42,
            })
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict) or "error" in data or data.get("model") != MODEL:
                return None
            choice = (data.get("choices") or [None])[0]
            if not isinstance(choice, dict) or choice.get("finish_reason") != "stop":
                return None  # 길이 제한에 잘린 답은 쓰지 않는다
            message = choice.get("message")
            if not isinstance(message, dict) or message.get("tool_calls"):
                return None
            text = message.get("content")
            if not isinstance(text, str) or not suitable(text.strip(), body):
                return None
            return TutorResponse(source="lmstudio", text=text.strip(), model=MODEL)
    except (TimeoutError, httpx2.HTTPError, ValueError):
        return None
