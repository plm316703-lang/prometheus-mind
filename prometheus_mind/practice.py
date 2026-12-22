"""단원과 학습 시도. 기존 복습용 records.json은 건드리지 않는다."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AwareDatetime, BaseModel, ConfigDict, Field, PositiveInt, TypeAdapter,
    field_validator, model_validator,
)

from prometheus_mind.store import default_path

UNITS = Path(__file__).resolve().parents[1] / "content/python/units"
COURSE = Path(__file__).resolve().parents[1] / "content/python/course.json"  # 목차 (화면과 같은 파일, 0020)
Text = Annotated[str, Field(pattern=r"\S")]
LessonId = Annotated[str, Field(pattern=r"^[a-z0-9-]+$", max_length=64)]
_lock = Lock()


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


# 단원이 다루는 개념 (결정 0020, 문법 사다리 순서). 단원 순서 검사와 과정 목차에 쓴다
Concept = Literal[
    "print", "variables", "strings", "numbers", "conversion", "input",
    "booleans", "conditionals", "loops", "lists", "functions", "dicts",
]
# 가져와 고쳐 쓸 수 있는 라이선스만 (0020 6항: NC·ND 자료는 가져오지 않는다)
SourceLicense = Literal["MIT", "Apache-2.0", "CC-BY-4.0", "PSF-2.0"]


class LessonSource(Strict):
    """단원을 만들 때 바탕으로 삼은 자료 (0020 6항). 없으면 직접 쓴 단원이다."""
    name: Text                                       # 예: "futurecoder"
    url: Annotated[str, Field(pattern=r"^https://")]  # 원본 주소
    license: SourceLicense
    copyright: Text                                  # 예: "(c) 2020 Alex Hall"
    used_for: Text                                   # 무엇을 바탕으로 했는지 (예: "설명 순서, 흔한 실수 목록")


class Lesson(Strict):
    id: LessonId
    version: PositiveInt
    title: Text
    goal: Text
    explanation: Text
    example: Text
    task: Text
    starter_code: str
    expected_output: Text
    hints: list[Text] = Field(min_length=1)
    student_question: Text
    independent_task: Text
    independent_expected_output: Text
    concepts: list[Concept] = Field(min_length=1)  # 이 단원이 쓰는 개념 (0020)
    sources: list[LessonSource]                    # 바탕 자료. 빈 목록 = 직접 쓴 단원 (0020 6항)
    inputs: list[str] = Field(max_length=100)      # input()이 차례로 받을 값. 빈 목록 = 입력 없는 단원 (0020)


class UnknownLesson(Exception):
    """등록되지 않은 단원이다. 필수 파일 누락과 구분한다."""


# 목차에서 열린 단원(lessonId가 있는 것)의 id 목록
# 여기 없는 id는 404(없는 단원), 여기 있는데 파일이 없거나 깨졌으면 500(서버 쪽 문제)으로 구분한다
def registered_lessons() -> list[str]:
    course = json.loads(COURSE.read_text(encoding="utf-8"))
    return [unit["lessonId"] for unit in course if unit["lessonId"]]


def load_lesson(lesson_id: str) -> Lesson:
    if lesson_id not in registered_lessons():
        raise UnknownLesson
    # lesson_id는 등록 목록에 있는 값만 지나오므로 "../" 같은 경로 장난이 끼어들 수 없다
    lesson = Lesson.model_validate_json((UNITS / f"{lesson_id}.json").read_bytes())
    if lesson.id != lesson_id:
        raise ValueError
    return lesson


class DiagramNode(Strict):
    id: LessonId
    shape: Literal["rectangle", "circle"]
    label: Text = Field(max_length=24)
    x: int = Field(ge=0, le=480)
    y: int = Field(ge=0, le=320)
    size: int = Field(ge=64, le=120)


class Arrow(Strict):
    source: LessonId
    target: LessonId


class Diagram(Strict):
    nodes: list[DiagramNode] = Field(max_length=8)
    edges: list[Arrow] = Field(max_length=12)

    @model_validator(mode="after")
    def check_links(self) -> Self:
        ids = {node.id for node in self.nodes}
        pairs = {(edge.source, edge.target) for edge in self.edges}
        if len(ids) != len(self.nodes) or len(pairs) != len(self.edges):
            raise ValueError("중복된 도형 번호나 화살표가 있습니다.")
        if any(a == b or a not in ids or b not in ids for a, b in pairs):
            raise ValueError("서로 다른 두 도형을 연결하세요.")
        return self

    def links(self) -> list[tuple[str, str]]:
        labels = {node.id: node.label for node in self.nodes}
        return [(labels[e.source], labels[e.target]) for e in self.edges]


class TutorRequest(Strict):
    diagram: Diagram | None = None
    role: Literal["tutor", "student"]
    lesson_id: LessonId
    input: Text = Field(max_length=4000)
    code: str | None = Field(default=None, max_length=4000)  # 튜터가 볼 학습자의 지금 코드
    error: str | None = Field(default=None, max_length=1000)  # 방금 실행에서 난 오류 (화면이 만든 한 줄 요약)
    independent: bool


class TutorResponse(Strict):
    source: Literal["ollama", "lmstudio", "hint"]  # 로컬 AI 두 종류 또는 사전 작성
    text: Text
    model: Text | None

    @model_validator(mode="after")
    def check_source(self) -> Self:
        if (self.source == "hint") != (self.model is None):
            raise ValueError("출처와 모델이 맞지 않습니다.")
        return self


class AttemptRequest(Strict):
    diagram_before: Diagram | None = Field(default=None, exclude_if=lambda value: value is None)
    diagram_after: Diagram | None = Field(default=None, exclude_if=lambda value: value is None)
    id: str
    lesson_id: LessonId
    lesson_version: PositiveInt
    first_code: str | None = Field(default=None, exclude_if=lambda value: value is None)
    code: str
    failures: list[str]
    output: str
    explanation_before: str
    explanation_after: str
    helps: list[str]
    ai_sources: list[TutorResponse]
    independent_code: str
    independent_output: str
    independent_result: Literal["pass", "fail", "untried"]
    open_questions: list[str]

    @field_validator("first_code")
    @classmethod
    def check_first_code(cls, value: str | None) -> str:
        # 생략하면 기본값을 쓰지만 명시적인 null은 문자열 계약에 맞지 않는다.
        if value is None:
            raise ValueError("최초 실행 코드가 없으면 이 항목을 생략하세요.")
        return value

    @field_validator("id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return str(UUID(value))


class Attempt(AttemptRequest):
    schema_version: Literal[1]
    created_at: AwareDatetime


_attempts = TypeAdapter(list[Attempt])


class Conflict(Exception):
    """재시도 본문 또는 단원 버전이 달라졌다."""


def _read(path: Path) -> list[Attempt]:
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return []
    rows = _attempts.validate_json(raw)
    if len({row.id for row in rows}) != len(rows):
        raise ValueError
    return rows


def list_attempts() -> list[Attempt]:
    with _lock:
        return _read(default_path().with_name("attempts.json"))


def save_attempt(body: AttemptRequest) -> Attempt:
    path = default_path().with_name("attempts.json")
    with _lock:
        rows = _read(path)
        for row in rows:
            if row.id == body.id:
                if row.model_dump(exclude={"created_at", "schema_version"}) == body.model_dump():
                    return row
                raise Conflict("이미 다른 내용으로 저장한 시도입니다.")
        if load_lesson(body.lesson_id).version != body.lesson_version:
            raise Conflict("단원 버전이 달라졌습니다.")
        row = Attempt(**body.model_dump(), schema_version=1, created_at=datetime.now(timezone.utc))
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = NamedTemporaryFile(dir=path.parent, delete=False)
        try:
            with tmp:
                tmp.write(_attempts.dump_json([*rows, row], indent=2))
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        return row
