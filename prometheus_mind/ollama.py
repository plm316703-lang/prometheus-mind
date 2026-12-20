"""로컬 전용. 대화 이력·파일·도구를 전달하지 않는다."""

import asyncio

import httpx2

from prometheus_mind.practice import TutorRequest, TutorResponse

BASE = "http://127.0.0.1:11434/api"
MODEL = "qwen3:8b"
TIMEOUT = 15
ROLES = {
    "tutor": "파이썬 변수와 출력 수업 교사다. 정답 코드 없이 다음 한 단계 힌트만 한국어로 짧게 말하라.",
    "student": "파이썬 변수와 출력을 배우는 학생이다. 설명에서 궁금한 점 하나만 한국어로 짧게 질문하라.",
}


async def _post(client, endpoint, **payload):
    response = await client.post(f"{BASE}/{endpoint}", json={"model": MODEL, **payload})
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or "error" in data:
        raise ValueError
    return data


async def query(body: TutorRequest | None = None) -> TutorResponse | None:
    try:
        async with asyncio.timeout(TIMEOUT), httpx2.AsyncClient(
            trust_env=False, follow_redirects=False, timeout=TIMEOUT
        ) as client:
            # 같은 이름으로 등록된 원격 모델도 입력 전송 전에 거른다.
            info = await _post(client, "show")
            if info.get("remote_model") or info.get("remote_host") or not info.get("model_info"):
                return None
            messages = [] if body is None else [
                {"role": "system", "content": ROLES[body.role]},
                {"role": "user", "content": body.input},
            ]
            data = await _post(client, "chat", messages=messages, stream=False,
                               think=False, options={"num_predict": 180})
            message = data.get("message")
            if (not isinstance(message, dict) or message.get("tool_calls")
                    or data.get("model") != MODEL or data.get("done") is not True):
                return None
            return TutorResponse(source="ollama", text=message.get("content"), model=MODEL)
    except (TimeoutError, httpx2.HTTPError, ValueError):
        return None


if __name__ == "__main__":
    asyncio.run(query())  # 선택적 예열. 학습 입력은 보내지 않는다.
