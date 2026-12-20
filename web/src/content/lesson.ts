// 단원(lesson) 내용의 모양과 불러오기
// 모양은 Codex와 맞춘 계약(docs/p0-api.md의 Lesson)과 똑같다: 모든 칸이 필수이고, 모르는 칸이 있으면 거부한다.
//
// 지금은 저장소의 content/python/units/*.json을 화면 번들에 함께 넣어 읽는다.
// 나중에 api.ts에 getLesson(GET /api/lessons/{id})이 생기면 loadLesson 안쪽만 그 함수로 바꾸면 된다.
// (types.ts의 Lesson이 생기면 아래 LessonContent도 그 타입으로 바꾼다)
import variables from "../../../content/python/units/variables.json";

export interface LessonContent {
  id: string;
  version: number; // 1 이상 정수. 내용이 바뀌면 올린다 (저장된 시도가 어느 판을 풀었는지 알기 위해)
  title: string;
  goal: string; // 이 단원을 마치면 할 수 있게 되는 것 한 문장
  explanation: string; // 배우기 본문. 빈 줄(\n\n)로 문단을 나눈다. `코드`는 고정폭 글자로 보여 준다
  example: string; // 배우기·예측하기에 쓰는 예시 코드
  task: string; // 직접 작성·실행 과제
  starter_code: string; // 편집기에 처음 넣어 두는 코드
  expected_output: string; // 과제의 기대 출력 (줄바꿈 포함 그대로 비교)
  hints: string[]; // 미리 써 둔 단계별 힌트 (화면에는 "사전 작성"으로 표시)
  student_question: string; // 가르치기 단계에서 AI 학생이 처음 묻는 질문 (미리 써 둔 것)
  independent_task: string; // 독립 수행: 힌트·튜터 없이 푸는 비슷한 새 문제
  independent_expected_output: string;
}

// 칸 이름과 그 칸에 와야 할 종류. 검사 함수가 이 표를 따라 확인한다
const FIELDS: Record<keyof LessonContent, "string" | "version" | "string[]"> = {
  id: "string",
  version: "version",
  title: "string",
  goal: "string",
  explanation: "string",
  example: "string",
  task: "string",
  starter_code: "string",
  expected_output: "string",
  hints: "string[]",
  student_question: "string",
  independent_task: "string",
  independent_expected_output: "string",
};

// 값이 계약 모양과 같은지 검사한다. 다르면 무엇이 틀렸는지 한국어 문장 목록을 돌려준다 (빈 목록 = 통과)
export function lessonProblems(value: unknown): string[] {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return ["단원은 객체여야 합니다."];
  const data = value as Record<string, unknown>;
  const problems: string[] = [];
  for (const key of Object.keys(data)) {
    if (!(key in FIELDS)) problems.push(`모르는 칸이 있습니다: ${key}`);
  }
  for (const [key, kind] of Object.entries(FIELDS)) {
    const field = data[key];
    if (field === undefined) problems.push(`필수 칸이 없습니다: ${key}`);
    else if (kind === "string" && typeof field !== "string") problems.push(`${key}는 글자여야 합니다.`);
    else if (kind === "version" && !(Number.isInteger(field) && (field as number) >= 1))
      problems.push(`${key}는 1 이상 정수여야 합니다.`);
    else if (kind === "string[]" && !(Array.isArray(field) && field.every((item) => typeof item === "string")))
      problems.push(`${key}는 글자 목록이어야 합니다.`);
  }
  return problems;
}

// 번들에 넣은 단원들 (id → 내용). 단원을 추가하면 여기에 한 줄 더한다
const BUNDLED: Record<string, unknown> = { variables };

// 단원 하나를 불러온다. 없는 id면 null, 모양이 틀리면 오류를 던진다 (화면이 깨진 내용을 그리지 않게)
export async function loadLesson(id: string): Promise<LessonContent | null> {
  const raw = BUNDLED[id];
  if (raw === undefined) return null;
  const problems = lessonProblems(raw);
  if (problems.length > 0) throw new Error(`단원 내용 모양이 맞지 않습니다 — ${problems.join(" / ")}`);
  return raw as LessonContent;
}
