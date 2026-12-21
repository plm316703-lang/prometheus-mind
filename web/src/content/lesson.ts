// 단원(lesson) 내용 검사와, 번들에 넣은 단원 불러오기
// 단원 모양(Lesson)은 types.ts(계약, Codex 담당)에 있다. 앱은 서버(getLesson, GET /api/lessons/{id})에서 받는다.
// 이 파일은 (1) 받은 내용이 계약 모양인지 검사하는 함수와 (2) 테스트·개발용 모의 모드에서 쓰는 번들 단원을 둔다.
import type { Lesson } from "../types";

// 칸 이름과 그 칸에 와야 할 종류. 검사 함수가 이 표를 따라 확인한다 (계약: 모든 칸 필수, 모르는 칸 금지)
const FIELDS: Record<keyof Lesson, "string" | "version" | "string[]" | "sources"> = {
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
  concepts: "string[]",
  sources: "sources",
  inputs: "string[]",
};

// 바탕 자료 한 줄에 꼭 있어야 하는 칸 (결정 0020 6항)
const SOURCE_FIELDS = ["name", "url", "license", "copyright", "used_for"];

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
    else if (kind === "sources" && !(Array.isArray(field) && field.every(isSource)))
      problems.push(`${key}는 출처 목록이어야 합니다 (${SOURCE_FIELDS.join(", ")}).`);
  }
  return problems;
}

// 출처 한 줄: 정해 둔 칸이 모두 글자이고, 그 밖의 칸은 없다
function isSource(item: unknown): boolean {
  if (typeof item !== "object" || item === null || Array.isArray(item)) return false;
  const keys = Object.keys(item);
  return keys.length === SOURCE_FIELDS.length && SOURCE_FIELDS.every((k) => typeof (item as Record<string, unknown>)[k] === "string");
}

// 번들에 넣은 단원들 (id → 내용). 테스트와 개발용 모의 모드에서만 쓴다
// 단원 폴더의 JSON을 모두 자동으로 넣는다 (새 단원 파일을 만들면 여기를 고치지 않아도 된다)
const files = import.meta.glob("../../../content/python/units/*.json", { eager: true, import: "default" });
const BUNDLED: Record<string, unknown> = Object.fromEntries(
  Object.entries(files).map(([path, data]) => [path.split("/").pop()!.replace(/\.json$/, ""), data]),
);

// getLesson과 같은 모양: 없는 id나 모양이 틀린 내용이면 오류를 던진다
export async function loadBundledLesson(id: string): Promise<Lesson> {
  const raw = BUNDLED[id];
  if (raw === undefined) throw new Error(`없는 단원입니다: ${id} (HTTP 404)`);
  const problems = lessonProblems(raw);
  if (problems.length > 0) throw new Error(`단원 내용 모양이 맞지 않습니다 — ${problems.join(" / ")}`);
  return raw as Lesson;
}
