// 출력 비교 규칙 테스트: 마지막 줄바꿈 하나만 무시하고, 오류·시간 초과·멈춤·잘림은 통과가 아니다
import { describe, expect, it } from "vitest";
import { isPass, outputMatches } from "./compare";
import type { RunResult } from "../services/codeRunner";

const ok = (stdout: string): RunResult => ({
  stdout, stderr: "", error: null, timedOut: false, truncated: false, stopped: false,
});

describe("출력 비교", () => {
  it("print가 붙인 마지막 줄바꿈 하나만 무시한다", () => {
    expect(outputMatches("a\nb\n", "a\nb")).toBe(true);
    expect(outputMatches("a\nb", "a\nb")).toBe(true);
    expect(outputMatches("a\nb\n\n", "a\nb")).toBe(false); // 빈 줄은 의미가 있다
    expect(outputMatches("a\n\nb\n", "a\nb")).toBe(false);
  });

  it("앞 공백과 사이 공백을 그대로 비교한다", () => {
    expect(outputMatches(" a\n", "a")).toBe(false);
    expect(outputMatches("a  b\n", "a b")).toBe(false);
    expect(outputMatches("a \n", "a")).toBe(false); // 줄 끝 공백도 다르다
  });

  it("오류·시간 초과·멈춤·잘림이 있으면 출력이 같아도 통과가 아니다", () => {
    expect(isPass(ok("x\n"), "x")).toBe(true);
    expect(isPass({ ...ok("x\n"), error: { type: "NameError", message: "m", line: 2 } }, "x")).toBe(false);
    expect(isPass({ ...ok("x\n"), timedOut: true }, "x")).toBe(false);
    expect(isPass({ ...ok("x\n"), stopped: true }, "x")).toBe(false);
    expect(isPass({ ...ok("x"), truncated: true }, "x")).toBe(false);
  });
});
