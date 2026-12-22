"""자주 나는 Python 오류의 설명을 찾는다 (AI 작성: Claude).

자료는 content/python/errors.json 한 곳에 있다. 실행 결과 아래의 한 줄 안내(화면)도 같은 파일을 읽는다.
어떤 오류인지는 이름으로 정확히 찾는다. AI가 필요 없고, 뜻으로 찾을 때처럼 비슷한 다른 오류와 헷갈리지 않는다.
"""

import re
from pathlib import Path
from typing import Annotated

from pydantic import Field, TypeAdapter

from prometheus_mind.practice import Strict, Text

ERRORS = Path(__file__).resolve().parents[1] / "content/python/errors.json"
# 오류가 났다고 말하는 표현. 이런 말이 있을 때만 방금 실행의 오류를 질문과 이어서 본다.
# "append가 뭐예요?"처럼 오류와 상관없는 질문에 지난 오류 설명이 끼어드는 것을 막는다
TROUBLE = re.compile(r"오류|에러|error|빨간|빨갛|안\s?(돼|되|됩|나와|나옵)|왜\s?이래|이상해|틀렸|모르겠", re.IGNORECASE)


class ErrorCase(Strict):
    code: Text     # 이 오류를 내는 짧은 코드 (테스트가 진짜 Python으로 확인한다)
    message: Text  # 화면에 나오는 영어 문장의 일부
    ko: Text       # 그 뜻


class ErrorGuide(Strict):
    id: Annotated[str, Field(pattern=r"^[A-Z][A-Za-z]*Error$")]
    advice: Text   # 실행 결과 아래에 바로 보이는 한 줄 안내
    meaning: Text  # 무슨 뜻인지
    check: Text    # 무엇부터 확인할지 (고친 코드는 쓰지 않는다)
    cases: list[ErrorCase] = Field(min_length=1)


def load_guides() -> list[ErrorGuide]:
    return TypeAdapter(list[ErrorGuide]).validate_json(ERRORS.read_bytes())


def related_error(question: str, error: str | None) -> str | None:
    """방금 실행의 오류가 이 질문과 이어지는지 본다. 이어지지 않으면 None."""
    if not error:
        return None
    name = error.split(" ", 1)[0].rstrip(":")  # "TypeError (2번째 줄): …" → "TypeError"
    return error if TROUBLE.search(question) or name.lower() in question.lower() else None


def find_guide(question: str, error: str | None) -> tuple[ErrorGuide, ErrorCase | None] | None:
    """질문에 적힌 오류를 먼저 보고, 없으면 방금 실행에서 난 오류를 본다.

    error: 화면이 보낸 마지막 실행의 오류. 예: "TypeError (2번째 줄): can only concatenate str …"
    """
    error = related_error(question, error)
    texts = [question] + ([error] if error else [])
    guides = load_guides()
    for text in texts:
        for guide in guides:
            # 영어 문장만 붙여 넣은 질문도 알아본다. "'라떼'"처럼 짧은 것은 우연히 겹칠 수 있어 뺀다
            case = next((c for c in guide.cases if len(c.message) >= 10 and c.message in text), None)
            if case or re.search(rf"(?<![A-Za-z]){guide.id}(?![A-Za-z])", text, re.IGNORECASE):
                if case is None and error and guide.id in error:  # 이름만 물었어도 방금 난 오류와 같으면 그 뜻까지
                    case = next((c for c in guide.cases if c.message in error), None)
                return guide, case
    return None


def guide_text(guide: ErrorGuide, case: ErrorCase | None) -> str:
    seen = f"\n\n`{case.message}` → {case.ko}" if case else ""
    return f"{guide.meaning}{seen}\n\n먼저 확인할 것: {guide.check}"
