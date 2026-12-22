"""튜터의 첫 질문이 물어본 내용과 맞는지 시험한다 (AI 작성: Claude).

쓰는 법: LM Studio와 모델 두 개를 켠 뒤  uv run python -m evals.tutor [연습|확인]
- 「연습」 질문은 튜터를 고치면서 보고, 「확인」 질문은 다 고친 뒤에만 본다.
  고칠 때 본 질문으로만 재면 그 질문에만 잘 맞춘 것인지 알 수 없기 때문이다.
- 맞음: 답에 그 질문과 관련 있는 낱말(about)이 하나라도 있다.
  낱말만 보는 거친 기준이라 답도 직접 읽어 봐야 한다.
- 진짜 모델에 묻기 때문에 pytest에는 넣지 않는다.
"""

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from prometheus_mind import lmstudio, practice
from prometheus_mind.api import app


def main(chosen: str | None) -> None:
    questions = json.loads((Path(__file__).parent / "tutor_questions.json").read_text(encoding="utf-8"))
    raw: list[str] = []  # 걸러지기 전의 답. 버려진 답도 보려고 엿본다
    real = lmstudio.suitable

    def spy(text, *args):
        raw.append(text)
        return real(text, *args)

    lmstudio.suitable = spy
    client, total, passed, matched = TestClient(app), 0, 0, 0
    for q in questions:
        if chosen and q["set"] != chosen:
            continue
        raw.clear()
        # 화면처럼, 아직 고치지 않았으면 시작 코드를 보낸다
        code = q.get("code", practice.load_lesson(q["lesson_id"]).starter_code)
        body = dict(role="tutor", lesson_id=q["lesson_id"], input=q["input"], code=code, independent=False)
        answer = client.post("/api/tutor", json=body).json()
        shown = answer["source"] != "hint"
        about = shown and any(word in answer["text"] for word in q["about"])
        total, passed, matched = total + 1, passed + shown, matched + about
        mark = "맞음 " if about else "벗어남" if shown else "버려짐"
        print(f"{mark} [{q['set']}·{q['lesson_id']}] {q['input']}\n        → {raw[-1] if raw else '(답 없음)'}")
    print(f"\n보여 준 답 {passed}/{total}, 물어본 내용과 맞음 {matched}/{total}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
