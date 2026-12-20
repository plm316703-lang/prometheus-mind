import { describe, expect, it, vi, afterEach } from "vitest";
import { onStatus, run, stop } from "./runner";
import { interpret } from "./runner.worker";

describe("제한된 Python 문법", () => {
  it("문자열과 정수 덧셈, 주석, 줄바꿈을 처리한다", () => {
    const code = `a = -2 + 9007199254740995 # 정수
b = "안녕" + '하세요'
print(b, a)
print()
print("#\\n")`;
    expect(interpret(code, 100).stdout).toBe("안녕하세요 9007199254740993\n\n#\n\n");
    expect(interpret("print(a)", 100).error?.type).toBe("NameError");
  });
  it.each([
    ["print(missing)", "NameError"],
    ['print("1" + 2)', "TypeError"],
    ["import js", "SyntaxError"],
    ["while True:", "SyntaxError"],
    ['fetch("/api")', "SyntaxError"],
    ['open("data")', "SyntaxError"],
    ['print("".constructor)', "SyntaxError"],
    ["print(1); print(2)", "SyntaxError"],
    ["print(1", "SyntaxError"],
    ['a = "a"\n' + "a = a + a\n".repeat(30), "LimitError"],
    ["x = " + "1+".repeat(5000) + "1", "LimitError"],
  ])("허용 범위 밖의 입력을 거부한다 (%#)", (source, type) => {
    const result = interpret("print(1)\r\n\n" + source, 100);
    expect(result.stdout).toBe("1\n");
    expect(result.error?.type).toBe(type);
    if (!source.includes("\n")) expect(result.error?.line).toBe(3);
  });
  it("출력 제한에서 유니코드 문자를 자르지 않는다", () => {
    expect(interpret('print("😀")', 2).truncated).toBe(false);
    expect(interpret('print("😀")', 1)).toMatchObject({ stdout: "😀", truncated: true });
  });
});

describe("Worker 수명", () => {
  afterEach(() => {
    stop();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });
  it("입력 제한은 Worker 생성 전에 적용한다", async () => {
    expect((await run(" ".repeat(20001))).error?.type).toBe("LimitError");
  });
  it("시간 초과와 중단 뒤 재실행하고 늦은 응답은 무시한다", async () => {
    vi.useFakeTimers();
    const terminate = vi.fn();
    const postMessage = vi.fn();
    class FakeWorker {
      terminate = terminate;
      postMessage = postMessage;
      onmessage!: (event: { data: unknown }) => void;
      constructor() { workers.push(this); }
    }
    const workers: FakeWorker[] = [];
    vi.stubGlobal("Worker", FakeWorker);
    const listener = vi.fn();
    const unsubscribe = onStatus(listener);
    const first = run("", { timeoutMs: 5000 });
    vi.advanceTimersByTime(2000);
    expect((await first).timedOut).toBe(true);
    const second = run("");
    stop();
    expect((await second).stopped).toBe(true);
    const third = run("print(1)", { maxOutput: 50000 });
    workers[1].onmessage({ data: "ready" });
    workers[2].onmessage({ data: "ready" });
    expect(postMessage).toHaveBeenCalledExactlyOnceWith({ code: "print(1)", maxOutput: 10000 });
    workers[2].onmessage({ data: interpret("print(1)", 10000) });
    expect((await third).stdout).toBe("1\n");
    expect(terminate).toHaveBeenCalledTimes(3);
    expect(listener.mock.calls.flat()).toEqual([
      "ready", "loading", "stopped", "loading", "stopped", "loading", "running", "ready",
    ]);
    unsubscribe();
    await run("", { timeoutMs: 0 });
    expect(listener).toHaveBeenCalledTimes(8);
  });
});
