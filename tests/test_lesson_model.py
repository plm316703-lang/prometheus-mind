# 단원 모양 검사: concepts·sources 칸 (결정 0020, AI 작성: Claude)
import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from prometheus_mind.practice import Lesson

UNIT = json.loads((Path(__file__).parent.parent / "content/python/units/variables.json").read_text(encoding="utf-8"))
SOURCE = {"name": "futurecoder", "url": "https://github.com/alexmojaki/futurecoder", "license": "MIT",
          "copyright": "(c) 2020 Alex Hall", "used_for": "설명 순서"}


def test_repository_unit_is_valid():
    assert Lesson.model_validate(UNIT).sources == []  # variables는 직접 쓴 단원


def test_source_with_allowed_license_is_accepted():
    assert Lesson.model_validate(UNIT | {"sources": [SOURCE]}).sources[0].license == "MIT"


@pytest.mark.parametrize("change", [
    {"license": "CC-BY-NC-4.0"},        # 비영리 조건 → 가져오지 않는다 (0020 6항)
    {"license": "CC-BY-NC-ND-4.0"},     # 변경 금지
    {"url": "http://example.com"},      # https만
    {"used_for": "  "},                 # 무엇을 썼는지 빈칸 금지
    {"extra": "x"},                     # 정해 두지 않은 칸
])
def test_bad_source_is_rejected(change):
    with pytest.raises(ValidationError):
        Lesson.model_validate(UNIT | {"sources": [SOURCE | change]})


@pytest.mark.parametrize("concepts", [[], ["loops", "magic"]])
def test_concepts_must_be_known_and_not_empty(concepts):
    with pytest.raises(ValidationError):
        Lesson.model_validate(UNIT | {"concepts": concepts})


def test_sources_field_is_required():
    without = {k: v for k, v in UNIT.items() if k != "sources"}
    with pytest.raises(ValidationError):
        Lesson.model_validate(without)


# ---- inputs: input()이 받을 미리 정한 값 (0020) ----
def test_inputs_field_is_required_and_accepts_values():
    assert Lesson.model_validate(UNIT | {"inputs": ["민혁", "20"]}).inputs == ["민혁", "20"]
    with pytest.raises(ValidationError):
        Lesson.model_validate({k: v for k, v in UNIT.items() if k != "inputs"})


@pytest.mark.parametrize("inputs", [["x"] * 101, [20], "민혁"])  # 너무 많음 · 숫자 · 목록 아님
def test_bad_inputs_are_rejected(inputs):
    with pytest.raises(ValidationError):
        Lesson.model_validate(UNIT | {"inputs": inputs})
