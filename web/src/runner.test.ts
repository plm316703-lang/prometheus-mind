// 실행기(runner/pythonRunner.ts) 테스트 — 진짜 브라우저·Pyodide 없이 "가짜 방"을 넣어 흐름만 확인한다 (결정 0020)
// 격리(방 밖으로 요청이 나가지 않는가)는 진짜 브라우저 테스트에서 따로 증명한다 (2단계)
import { afterEach, describe, expect, it, vi } from "vitest";
import { createPythonRunner, type Sandbox } from "./runner/pythonRunner";
import type { PyodideFiles } from "./runner/assets";

type Sent = { type: string; id?: number; code?: string; maxOutput?: number; inputs?: string[]; inputShim?: string };

// 가짜 방: 보낸 메시지를 모아 두고, 테스트가 원하는 때에 방의 대답을 흉내 낸다
function fakeSandboxes() {
  const boxes: Array<Sandbox & { sent: Sent[]; reply: (m: unknown) => void; destroyed: boolean }> = [];
  const make = () => {
    let listener: (m: never) => void = () => {};
    const box = {
      sent: [] as Sent[],
      destroyed: false,
      post: (m: unknown) => box.sent.push(m as Sent),
      onMessage: (l: (m: never) => void) => { listener = l; },
      destroy: () => { box.destroyed = true; },
      reply: (m: unknown) => listener(m as never),
    };
    boxes.push(box);
    return box;
  };
  return { boxes, make };
}
const files = async () => ({}) as PyodideFiles;
const flush = () => new Promise((r) => setTimeout(r, 0)); // 대기 중인 Promise들이 끝나게 한 박자 쉰다

// 방을 켜서 "준비됨"까지 진행시킨다
async function boot(box: { reply: (m: unknown) => void }) {
  box.reply({ type: "sandbox-loaded" });
  await flush();
  box.reply({ type: "ready" });
  await flush();
}

afterEach(() => { vi.useRealTimers(); });

describe("Python 실행기 흐름", () => {
  it("처음 실행하면 방을 만들고 Python을 켠 뒤 코드를 보낸다", async () => {
    const { boxes, make } = fakeSandboxes();
    const runner = createPythonRunner(make, files);
    const seen: string[] = [];
    runner.onStatus((s) => seen.push(s));
    const result = runner.run('print("안녕")');
    await boot(boxes[0]);
    const sent = boxes[0].sent.find((m) => m.type === "run")!;
    expect(sent).toMatchObject({ code: 'print("안녕")', maxOutput: 10000 });
    boxes[0].reply({ type: "result", id: sent.id, result: { stdout: "안녕\n", stderr: "", error: null, truncated: false } });
    expect(await result).toMatchObject({ stdout: "안녕\n", error: null, timedOut: false, stopped: false });
    expect(seen).toEqual(["ready", "loading", "running", "ready"]);
  });

  it("두 번째 실행부터는 같은 방을 다시 쓴다 (Python을 다시 켜지 않는다)", async () => {
    const { boxes, make } = fakeSandboxes();
    const runner = createPythonRunner(make, files);
    const first = runner.run("1");
    await boot(boxes[0]);
    const a = boxes[0].sent.filter((m) => m.type === "run")[0];
    boxes[0].reply({ type: "result", id: a.id, result: { stdout: "", stderr: "", error: null, truncated: false } });
    await first;
    const second = runner.run("2");
    await flush();
    const b = boxes[0].sent.filter((m) => m.type === "run")[1];
    boxes[0].reply({ type: "result", id: b.id, result: { stdout: "2\n", stderr: "", error: null, truncated: false } });
    expect((await second).stdout).toBe("2\n");
    expect(boxes).toHaveLength(1);
  });

  it("시간 초과면 방을 버리고, 다음 실행은 새 방에서 한다 (준비 시간은 제한 시간에 넣지 않는다)", async () => {
    const { boxes, make } = fakeSandboxes();
    const runner = createPythonRunner(make, files);
    const looping = runner.run("while True: pass");
    await boot(boxes[0]); // 준비하는 동안에는 시계가 돌지 않는다
    vi.useFakeTimers();
    vi.advanceTimersByTime(2000);
    expect(await looping).toMatchObject({ timedOut: true });
    expect(boxes[0].destroyed).toBe(true);
    vi.useRealTimers();
    runner.run("print(1)");
    expect(boxes).toHaveLength(2);
  });

  it("멈춤을 누르면 방을 버리고 stopped로 끝난다. 늦게 온 결과는 무시한다", async () => {
    const { boxes, make } = fakeSandboxes();
    const runner = createPythonRunner(make, files);
    const running = runner.run("x");
    await boot(boxes[0]);
    const sent = boxes[0].sent.find((m) => m.type === "run")!;
    runner.stop();
    boxes[0].reply({ type: "result", id: sent.id, result: { stdout: "늦음", stderr: "", error: null, truncated: false } });
    expect(await running).toMatchObject({ stopped: true, stdout: "" });
    expect(boxes[0].destroyed).toBe(true);
  });

  it("제한값은 2초·10,000자를 넘지 못한다", async () => {
    const { boxes, make } = fakeSandboxes();
    const runner = createPythonRunner(make, files);
    runner.run("x", { timeoutMs: 99999, maxOutput: 99999 });
    await boot(boxes[0]);
    expect(boxes[0].sent.find((m) => m.type === "run")).toMatchObject({ maxOutput: 10000 });
  });

  it("미리 정한 입력값을 방에 함께 보내고, 부팅 때 input() 바꿔치기 파일도 넘긴다 (0020)", async () => {
    const { boxes, make } = fakeSandboxes();
    const runner = createPythonRunner(make, files);
    runner.run("input()", { inputs: ["민혁", "20"] });
    await boot(boxes[0]);
    expect(boxes[0].sent.find((m) => m.type === "boot")).toMatchObject({ inputShim: expect.stringContaining("_prometheus_set_inputs") });
    expect(boxes[0].sent.find((m) => m.type === "run")).toMatchObject({ inputs: ["민혁", "20"] });
  });

  it("입력값이 너무 많거나 길면 방을 만들기 전에 거절한다", async () => {
    const { boxes, make } = fakeSandboxes();
    const runner = createPythonRunner(make, files);
    expect((await runner.run("x", { inputs: Array(101).fill("a") })).error?.type).toBe("LimitError");
    expect((await runner.run("x", { inputs: ["a".repeat(1001)] })).error?.type).toBe("LimitError");
    expect(boxes).toHaveLength(0);
  });

  it("너무 긴 코드는 방을 만들기 전에 거절한다", async () => {
    const { boxes, make } = fakeSandboxes();
    const runner = createPythonRunner(make, files);
    expect((await runner.run(" ".repeat(20001))).error?.type).toBe("LimitError");
    expect(boxes).toHaveLength(0);
  });

  it("Python을 켜지 못하면 RunnerError로 알리고, 다음 실행 때 다시 시도한다", async () => {
    const { boxes, make } = fakeSandboxes();
    const runner = createPythonRunner(make, files);
    const failed = runner.run("x");
    boxes[0].reply({ type: "failed", message: "wasm 오류" });
    expect((await failed).error).toMatchObject({ type: "RunnerError", message: "wasm 오류" });
    expect(boxes[0].destroyed).toBe(true);
    runner.run("x");
    expect(boxes).toHaveLength(2);
  });

  it("preload는 실행 없이 미리 방을 만들어 Python을 켠다", async () => {
    const { boxes, make } = fakeSandboxes();
    const runner = createPythonRunner(make, files);
    const seen: string[] = [];
    runner.onStatus((s) => seen.push(s));
    runner.preload();
    await boot(boxes[0]);
    expect(seen).toEqual(["ready", "loading", "ready"]);
    runner.run("1");
    await flush();
    expect(boxes).toHaveLength(1);
    expect(boxes[0].sent.some((m) => m.type === "run")).toBe(true);
  });
});
