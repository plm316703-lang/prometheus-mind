"""단원에 없는 질문을 잘 가려내는지 시험한다 (AI 작성: Claude).

쓰는 법: LM Studio와 모델 두 개를 켠 뒤  uv run python -m evals.lesson_scope [연습|확인]
- 막힘: 진짜 질문인데 단원에 없다고 했다. 가장 나쁜 실수라서 0이어야 한다.
- 놓침: 단원에 없는 질문인데 그대로 통과했다.
- 단원 안의 질문으로는 튜터 시험 질문(tutor_questions.json)도 함께 쓴다.
"""

import asyncio
import json
import sys
from pathlib import Path

from prometheus_mind import local_ai
from prometheus_mind.lesson_scope import is_outside
from prometheus_mind.practice import TutorRequest

HERE = Path(__file__).parent


def questions(chosen: str | None) -> list[dict]:
    tutor = json.loads((HERE / "tutor_questions.json").read_text(encoding="utf-8"))
    rows = [dict(q, kind="튜터 시험 질문", inside=True) for q in tutor]
    rows += json.loads((HERE / "scope_questions.json").read_text(encoding="utf-8"))
    return [q for q in rows if not chosen or q["set"].endswith(chosen)]  # "오류-연습"도 연습이다


async def main(chosen: str | None) -> None:
    if await local_ai.embed(["확인"]) is None or await local_ai.choose("1만 써라.", "1") is None:
        sys.exit("LM Studio에서 모델 두 개를 먼저 켜 주세요.")  # 꺼져 있으면 모두 통과라서 점수가 좋아 보인다
    results: dict[str, list[str]] = {}
    for q in questions(chosen):
        body = TutorRequest(role="tutor", lesson_id=q["lesson_id"], input=q["input"], independent=False)
        wrong = await is_outside(body, local_ai.embed, local_ai.choose) == q["inside"]
        results.setdefault(q["kind"], []).append(q["input"] if wrong else "")
    for kind, wrong in results.items():
        print(f"{kind}: {wrong.count('')}/{len(wrong)}", [w for w in wrong if w] or "")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else None))
