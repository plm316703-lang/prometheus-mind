"""로컬 전용. 대화 이력·파일·도구를 전달하지 않는다."""

import asyncio
import re

import httpx2

from prometheus_mind.practice import TutorRequest, TutorResponse

BASE = "http://127.0.0.1:21567/api"
MODEL = "qwen3:8b"
TIMEOUT = 15
RULE = (
    "파이썬 변수와 출력 수업이다. 한국어로 짧은 질문 한 문장만 작성하고 물음표로 끝내라. "
    "코드, 숫자, 정답, 출력값, 인사, 해설을 쓰지 마라. "
)
ROLES = {
    "tutor": RULE + "힌트를 주는 교사다. 무엇을 확인할지 묻는 열린 질문만 하라. 예시: 출력하는 줄에 무엇을 적었나요?",
    "student": RULE + "너는 모르는 것이 많은 초보 학생이다. 선생님의 설명을 듣고 왜 그런지 질문해라. 설명의 핵심 단어를 작은따옴표로 인용해야 한다. 질문 예시: '상자'는 왜 필요한가요?",
}


def suitable(text: str, body: TutorRequest) -> bool:
    # 코드나 여러 문장이 섞이면 공개하지 않는다. 의미상 정답 여부까지 판별하지는 못한다.
    if not re.search("[가-힣]", text) or not re.fullmatch(r"""[가-힣 ‘’“”'",]{3,100}\?""", text):
        return False
    if any(word in text for word in ("정답", "답은", "출력됩니다", "출력된다")):
        return False
    if body.role == "student":
        terms = re.findall(r"""[‘“'"]([가-힣 ]+)[’”'"]""", text)
        return bool(terms) and all(term.strip() and term in body.input for term in terms)
    return True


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
                               think=False, keep_alive="5m",
                               options={"num_ctx": 2048, "num_predict": 128,
                                        "temperature": 0.2, "seed": 42})
            message = data.get("message")
            if (not isinstance(message, dict) or message.get("tool_calls")
                    or data.get("model") != MODEL or data.get("done") is not True):
                return None
            text = message.get("content")
            if body is None or not isinstance(text, str) or not suitable(text.strip(), body):
                return None
            return TutorResponse(source="ollama", text=text.strip(), model=MODEL)
    except (TimeoutError, httpx2.HTTPError, ValueError):
        return None


if __name__ == "__main__":
    asyncio.run(query())  # 선택적 예열. 학습 입력은 보내지 않는다.
