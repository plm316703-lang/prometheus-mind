// 단원 내용 검사: 계약 모양(모든 칸 필수, 모르는 칸 금지)과 과정 목차를 확인한다
// "단원 코드가 실제로 돌고 기대 출력을 내는가"는 진짜 Python으로 검사한다: tests/test_lesson_content.py (결정 0020)
//   (실행기가 브라우저 안의 진짜 Python이 되었으므로, 같은 Python인 CPython으로 확인하는 것이 가장 정확하다)
import { describe, expect, it } from "vitest";
import { lessonProblems, loadBundledLesson } from "./lesson";
import type { Lesson } from "../types";
import { PYTHON_COURSE } from "./course";

describe("variables 단원 내용", async () => {
  const lesson: Lesson = await loadBundledLesson("variables");

  it("계약 모양(모든 칸 필수, 모르는 칸 금지)에 맞는다", () => {
    expect(lessonProblems(lesson)).toEqual([]);
    expect(lesson.id).toBe("variables");
  });
  it("모르는 칸이나 빠진 칸이 있으면 검사가 잡아낸다", () => {
    const { hints: _dropped, ...withoutHints } = lesson;
    expect(lessonProblems(withoutHints)).toContain("필수 칸이 없습니다: hints");
    expect(lessonProblems({ ...lesson, extra: 1 })).toContain("모르는 칸이 있습니다: extra");
    expect(lessonProblems({ ...lesson, version: 0 })).toContain("version는 1 이상 정수여야 합니다.");
    expect(lessonProblems({ ...lesson, sources: [{ name: "x" }] })[0]).toContain("sources는 출처 목록");
  });
});

describe("과정 목차", () => {
  it("01~11을 모두 담고, 열린 단원은 variables 하나뿐이다", () => {
    const numbers = PYTHON_COURSE.flatMap((unit) => unit.numbers.split("–"));
    expect(numbers).toEqual(["01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11"]);
    expect(PYTHON_COURSE.filter((unit) => unit.lessonId).map((unit) => unit.lessonId)).toEqual(["variables"]);
  });

  it("목차에서 연 단원은 모두 번들 단원으로 불러올 수 있다", async () => {
    for (const unit of PYTHON_COURSE.filter((u) => u.lessonId)) {
      expect((await loadBundledLesson(unit.lessonId!)).id).toBe(unit.lessonId);
    }
  });
});
