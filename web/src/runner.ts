export type RunnerStatus = "loading" | "ready" | "running" | "stopped";
export type RunResult = {
  stdout: string;
  stderr: string;
  error: { type: string; message: string; line: number | null } | null;
  timedOut: boolean;
  truncated: boolean;
  stopped: boolean;
};

type Options = { timeoutMs?: number; maxOutput?: number };
type Listener = (status: RunnerStatus) => void;
const listeners = new Set<Listener>();
let status: RunnerStatus = "ready";
let cancel: (() => void) | undefined;

function publish(next: RunnerStatus) {
  status = next;
  for (const listener of listeners) {
    if (status !== next) break;
    listener(next);
  }
}

export function onStatus(listener: Listener) {
  listeners.add(listener);
  listener(status);
  return () => { listeners.delete(listener); };
}

export function stop() {
  cancel?.();
}

function limit(value: number | undefined, maximum: number) {
  return value !== undefined && Number.isFinite(value)
    ? Math.max(0, Math.min(maximum, Math.floor(value)))
    : maximum;
}

// 실행마다 Worker를 교체해 변수와 늦게 도착한 응답을 다음 실행과 분리한다.
export function run(code: string, options: Options = {}): Promise<RunResult> {
  stop();
  const timeout = limit(options.timeoutMs, 2000);
  const maxOutput = limit(options.maxOutput, 10000);
  return new Promise((resolve) => {
    let worker: Worker | undefined;
    const deadline = performance.now() + timeout;
    const timer = setTimeout(expire, timeout);

    function finish(result: Partial<RunResult>) {
      if (cancel !== abort) return;
      cancel = undefined;
      clearTimeout(timer);
      worker?.terminate();
      resolve({
        stdout: "", stderr: "", error: null, timedOut: false,
        truncated: false, stopped: false, ...result,
      });
      publish(result.stopped || result.timedOut ? "stopped" : "ready");
    }
    function abort() { finish({ stopped: true }); }
    function expire() { finish({ timedOut: true }); }
    function fail(type: string, message: string) {
      finish({ error: { type, message, line: null } });
    }
    cancel = abort;
    if (code.length > 20000) return fail("LimitError", "입력은 20,000자까지 가능합니다.");
    if (!timeout) return expire();
    publish("loading");
    if (cancel !== abort) return;
    try {
      worker = new Worker(new URL("./runner.worker.ts", import.meta.url), { type: "module" });
      worker.onerror = worker.onmessageerror = () => fail("RuntimeError", "실행기를 시작할 수 없습니다.");
      worker.onmessage = ({ data }) => {
        if (cancel !== abort) return;
        if (performance.now() >= deadline) return expire();
        if (data === "ready") {
          publish("running");
          if (cancel === abort) worker?.postMessage({ code, maxOutput });
        } else {
          finish(data);
        }
      };
    } catch {
      fail("RuntimeError", "브라우저에서 Worker를 시작할 수 없습니다.");
    }
  });
}
