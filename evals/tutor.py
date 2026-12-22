"""튜터의 첫 질문이 물어본 내용과 맞는지 시험한다 (AI 작성: Claude).

쓰는 법: LM Studio와 모델 두 개를 켠 뒤  uv run python -m evals.tutor [연습|확인|오류-연습|오류-확인]
- 「연습」(오류-연습) 질문은 튜터를 고치면서 보고, 「확인」(오류-확인) 질문은 다 고친 뒤에만 본다.
  고칠 때 본 질문으로만 재면 그 질문에만 잘 맞춘 것인지 알 수 없기 때문이다.
- 맞음: 답에 그 질문과 관련 있는 낱말(about)이 하나라도 있다.
- 미리말함: 고치는 방법이나 원인을 뜻하는 낱말(avoid)이 답에 있다. 스스로 찾을 기회를 빼앗은 답이다.
  둘 다 낱말만 보는 거친 기준이라 답도 직접 읽어 봐야 한다.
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
    client, total, passed, matched, told = TestClient(app), 0, 0, 0, 0
    for q in questions:
        if chosen and q["set"] != chosen:
            continue
        raw.clear()
        # 화면처럼, 아직 고치지 않았으면 시작 코드를 보낸다
        code = q.get("code", practice.load_lesson(q["lesson_id"]).starter_code)
        body = dict(role="tutor", lesson_id=q["lesson_id"], input=q["input"], code=code, independent=False)
        if "error" in q and "error" in practice.TutorRequest.model_fields:
            body["error"] = q["error"]  # 화면처럼, 방금 실행에서 난 오류도 함께 보낸다
        answer = client.post("/api/tutor", json=body).json()
        shown = answer["source"] not in ("hint", "outside")  # 준비된 힌트와 「단원에 없음」 안내는 튜터의 답이 아니다
        about = shown and any(word in answer["text"] for word in q["about"])
        early = shown and any(word in answer["text"] for word in q.get("avoid", []))
        total, passed, matched, told = total + 1, passed + shown, matched + about, told + early
        mark = "맞음 " if about else "벗어남" if shown else "버려짐"
        mark += " 미리말함" if early else ""
        print(f"{mark} [{q['set']}·{q['lesson_id']}] {q['input']}\n        → {raw[-1] if raw else '(답 없음)'}")
    print(f"\n보여 준 답 {passed}/{total}, 물어본 내용과 맞음 {matched}/{total}, 답을 미리 말함 {told}/{total}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
