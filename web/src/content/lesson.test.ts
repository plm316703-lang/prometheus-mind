// 단원 내용 검사: 계약 모양과, "모든 코드가 실행기가 지원하는 문법만 쓰는가"를 확인한다
// 실행기는 변수 대입·정수·문자열·덧셈·print만 지원한다. 내용에 그 밖의 문법이 섞이면 시연에서 SyntaxError가 난다
import { describe, expect, it } from "vitest";
import { interpret } from "../mocks/runner";
import { interpret as realInterpret } from "../runner.worker"; // 실제 실행기의 해석기 (워커 없이 바로 부른다)
import { lessonProblems, loadLesson } from "./lesson";
import type { LessonContent } from "./lesson";
import { PYTHON_COURSE } from "./course";
import { outputMatches } from "../lesson/compare";

const MAX = 10_000;

// 오류 없이 끝나야 하는 코드를 실행하고 출력을 돌려준다
// 모의 실행기와 실제 실행기 둘 다로 돌려서 결과가 같은지도 확인한다
function runClean(code: string): string {
  const mock = interpret(code, MAX);
  expect(mock.error, `지원하지 않는 문법이나 오류: ${JSON.stringify(mock.error)}\n---\n${code}`).toBeNull();
  const real = realInterpret(code, MAX);
  expect(real.error, `실제 실행기 오류: ${JSON.stringify(real.error)}\n---\n${code}`).toBeNull();
  expect(real.stdout).toBe(mock.stdout);
  return mock.stdout;
}

// 기대 출력과 실제 출력 비교: 화면과 같은 규칙(lesson/compare.ts)을 쓴다
const same = (actual: string, expected: string) => expect(outputMatches(actual, expected), actual).toBe(true);

// 과제가 실제로 풀리는지 확인하려고 테스트에만 두는 모범 답안 (화면에는 나오지 않는다)
const TASK_SOLUTION = `fruit = "사과"
count = 3
print("과일:", fruit)
print("개수:", count)
print("두 개를 더 사면:", count + 2)`;

const INDEPENDENT_SOLUTION = `city = "서울"
temp = 2
print("도시:", city)
print("아침 기온:", temp)
temp = temp + 5
print("오후 기온:", temp)`;

describe("variables 단원 내용", async () => {
  const lesson = (await loadLesson("variables")) as LessonContent;

  it("계약 모양(모든 칸 필수, 모르는 칸 금지)에 맞는다", () => {
    expect(lessonProblems(lesson)).toEqual([]);
    expect(lesson.id).toBe("variables");
  });

  it("모르는 칸이나 빠진 칸이 있으면 검사가 잡아낸다", () => {
    const { hints: _dropped, ...withoutHints } = lesson;
    expect(lessonProblems(withoutHints)).toContain("필수 칸이 없습니다: hints");
    expect(lessonProblems({ ...lesson, extra: 1 })).toContain("모르는 칸이 있습니다: extra");
    expect(lessonProblems({ ...lesson, version: 0 })).toContain("version는 1 이상 정수여야 합니다.");
  });

  it("예시·시작 코드는 지원 문법만 쓴다", () => {
    expect(runClean(lesson.example)).toBe("하늘\n나이: 20\n내년 나이: 21\n");
    runClean(lesson.starter_code);
  });

  it("과제와 독립 수행은 지원 문법만으로 기대 출력을 낼 수 있다", () => {
    same(runClean(TASK_SOLUTION), lesson.expected_output);
    same(runClean(INDEPENDENT_SOLUTION), lesson.independent_expected_output);
  });

  it("힌트 속 코드 예시(예: ...)도 지원 문법만 쓴다", () => {
    const setup = 'fruit = "사과"\ncount = 3\n';
    const snippets = lesson.hints.map((hint) => /예: (.+)$/.exec(hint)?.[1]).filter((s): s is string => !!s);
    expect(snippets.length).toBeGreaterThan(0);
    for (const snippet of snippets) runClean(setup + snippet);
  });

  it("설명 속 `코드` 조각 중 문장처럼 쓰인 코드도 지원 문법이다", () => {
    runClean("age = 20\nage = age + 1");
  });

  it("지원하지 않는 문법은 모의 실행기도 거부한다 (실제 실행기와 같은 범위)", () => {
    for (const code of ["x = 3 * 2", "x = 1\nif x:", "import os", "print(1); print(2)"]) {
      expect(interpret(code, MAX).error?.type).toBe("SyntaxError");
    }
    // 함수 호출(print 제외)은 이름을 변수로 찾다가 NameError가 난다 (실제 실행기와 같다)
    for (const code of ['name = input("이름")', 'print(len("a"))', 'print(f"{x}")']) {
      expect(interpret(code, MAX).error?.type).toBe("NameError");
    }
  });
});

describe("과정 목차", () => {
  it("01~11을 모두 담고, 열린 단원은 variables 하나뿐이다", () => {
    const numbers = PYTHON_COURSE.flatMap((unit) => unit.numbers.split("–"));
    expect(numbers).toEqual(["01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11"]);
    expect(PYTHON_COURSE.filter((unit) => unit.lessonId).map((unit) => unit.lessonId)).toEqual(["variables"]);
  });
});
