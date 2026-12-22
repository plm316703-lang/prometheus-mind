"""어느 로컬 AI에 물을지 고른다.

- 기본은 LM Studio (2026-12-20 개발자 승인, 0018 5항 보충)
- PROMETHEUS_LOCAL_AI=ollama 로 켜면 예전처럼 Ollama(127.0.0.1:21567, qwen3:8b)에 묻는다
- 모르는 값이면 실수로 엉뚱한 곳에 묻지 않도록 아무 AI에도 묻지 않는다 (사전 작성 힌트만 나간다)
"""

import asyncio
import os

from prometheus_mind import lmstudio, ollama
from prometheus_mind.practice import TutorRequest, TutorResponse

PROVIDERS = {"lmstudio": lmstudio, "ollama": ollama}


def provider():
    return PROVIDERS.get(os.environ.get("PROMETHEUS_LOCAL_AI", "lmstudio"))


async def query(body: TutorRequest | None = None, related: str = "") -> TutorResponse | None:
    # related: 질문과 관련 있는 단원 글. 튜터가 엉뚱한 질문을 하지 않도록 함께 보여 준다
    chosen = provider()
    return None if chosen is None else await chosen.query(body, related)


async def embed(texts: list[str]) -> list[list[float]] | None:
    # 단원 검색용. LM Studio를 고른 경우에만 묻는다. None이면 글자 비교로 찾는다
    return await lmstudio.embed(texts) if provider() is lmstudio else None


async def choose(system: str, question: str) -> str | None:
    # 단원에 있는 질문인지 번호로 고르게 한다. 단원 검색과 짝이라서 LM Studio를 고른 경우에만 묻는다
    return await lmstudio.choose(system, question) if provider() is lmstudio else None


if __name__ == "__main__":
    asyncio.run(query())  # 선택적 예열. 학습 입력은 보내지 않는다.
