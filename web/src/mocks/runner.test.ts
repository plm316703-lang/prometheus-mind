// 모의 실행기가 실제 실행기 계약(run·stop·onStatus, 결과 칸)과 같은 모양으로 움직이는지 확인한다
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMockRunner, interpret } from "./runner";

afterEach(() => vi.useRealTimers());

describe("모의 실행기", () => {
  it("대입·덧셈·print를 실행하고, 오류는 종류와 줄 번호를 알려 준다", () => {
    expect(interpret('a = 1 + 2\nb = "x" + \'y\'\nprint(b, a)', 100).stdout).toBe("xy 3\n");
    expect(interpret("print(1)\nprint(missing)", 100).error).toMatchObject({ type: "NameError", line: 2 });
    expect(interpret('print("1" + 2)', 100).error?.type).toBe("TypeError");
    expect(interpret("  print(1)", 100).error?.type).toBe("IndentationError");
  });

  it("출력이 maxOutput을 넘으면 자르고 truncated를 표시한다", () => {
    expect(interpret('print("abcdef")', 3)).toMatchObject({ stdout: "abc", truncated: true });
  });

  it("상태는 loading → ready → running → ready 순서로 알린다", async () => {
    vi.useFakeTimers();
    const runner = createMockRunner({ loadDelayMs: 10, runDelayMs: 5 });
    const seen: string[] = [];
    runner.onStatus((s) => seen.push(s));
    vi.advanceTimersByTime(10);
    const pending = runner.run("print(1)", { timeoutMs: 2000, maxOutput: 100 });
    vi.advanceTimersByTime(5);
    expect(await pending).toMatchObject({ stdout: "1\n", error: null, stopped: false, timedOut: false });
    expect(seen).toEqual(["loading", "ready", "running", "ready"]);
  });

  it("멈춤을 누르면 stopped, 시간이 지나면 timedOut으로 끝난다", async () => {
    vi.useFakeTimers();
    const runner = createMockRunner({ loadDelayMs: 0, runDelayMs: 0 });
    const seen: string[] = [];
    runner.onStatus((s) => seen.push(s));
    const stopped = runner.run("# mock:timeout", { timeoutMs: 2000, maxOutput: 100 });
    runner.stop();
    expect(await stopped).toMatchObject({ stopped: true, timedOut: false });
    const timed = runner.run("# mock:timeout", { timeoutMs: 2000, maxOutput: 100 });
    vi.advanceTimersByTime(2000);
    expect(await timed).toMatchObject({ timedOut: true, stopped: false });
    expect(seen).toEqual(["ready", "running", "stopped", "running", "stopped"]);
  });
});
