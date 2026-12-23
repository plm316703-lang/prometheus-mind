// ============================================================
// 진짜 Python(Pyodide) 실행기의 본체 (결정 0020, AI 작성: Claude)
//
// 구조:
//   이 파일(우리 사이트)  ──postMessage──▶  격리된 방(sandbox iframe)  ──▶  Worker(Pyodide)
//                        ◀── 출력·오류 ───                                ◀──
//   - 방은 처음 실행(또는 preload) 때 한 번 만들고, 그 뒤로는 재사용한다 (Python을 켜는 데 몇 초 걸리므로)
//   - 시간 초과·멈춤이면 방을 통째로 버린다 → 다음 실행 때 새 방을 만든다 (끝나지 않는 Python을 확실히 끊는 방법)
//   - 준비 시간은 실행 제한 시간(2초)에 넣지 않는다. 제한 시간은 "학습자 코드가 도는 시간"만 잰다
//
// 테스트를 위해 "방을 만드는 방법"(SandboxFactory)을 밖에서 넣을 수 있게 했다.
// 앱은 iframe으로 만드는 기본 방법(createIframeSandbox)을 쓰고, 테스트는 가짜 방을 넣는다.
// ============================================================

import type { RunResult, RunnerStatus } from "../services/codeRunner";
import { loadPyodideFiles, type PyodideFiles } from "./assets";
import sandboxHtml from "./sandbox.html?raw";
import workerSource from "./python-worker.js?raw";
import inputShim from "./input_shim.py?raw";

export const MAX_TIMEOUT_MS = 2000;
export const MAX_OUTPUT = 10_000;
export const MAX_CODE_LENGTH = 20_000;
export const MAX_INPUTS = 100;          // 미리 정한 입력값 개수 상한
export const MAX_INPUT_LENGTH = 1_000;  // 입력값 하나의 글자 수 상한
const BOOT_TIMEOUT_MS = 60_000; // 느린 컴퓨터에서 Python을 켜는 데 걸릴 수 있는 최대 시간

// 방에서 오는 메시지 모양
type SandboxMessage =
  | { type: "sandbox-loaded" }
  | { type: "ready" }
  | { type: "failed"; message: string }
  | { type: "result"; id: number; result: Pick<RunResult, "stdout" | "stderr" | "error" | "truncated"> };

// 방 하나: 메시지 보내기, 메시지 받기, 부수기
export interface Sandbox {
  post(message: unknown): void;
  onMessage(listener: (message: SandboxMessage) => void): void;
  destroy(): void;
}
export type SandboxFactory = () => Sandbox;
export type FilesLoader = () => Promise<PyodideFiles>;

// 앱에서 쓰는 진짜 방: 화면에 보이지 않는 sandbox iframe
export function createIframeSandbox(): Sandbox {
  const iframe = document.createElement("iframe");
  iframe.setAttribute("sandbox", "allow-scripts"); // allow-same-origin을 주지 않는다 → 출처 null
  iframe.setAttribute("aria-hidden", "true");
  iframe.title = "Python 실행기";
  iframe.style.display = "none";
  iframe.srcdoc = sandboxHtml;
  let listener: ((message: SandboxMessage) => void) | null = null;
  const onWindowMessage = (event: MessageEvent) => {
    if (event.source !== iframe.contentWindow) return; // 우리가 만든 방에서 온 것만 받는다
    listener?.(event.data as SandboxMessage);
  };
  window.addEventListener("message", onWindowMessage);
  document.body.appendChild(iframe);
  return {
    // 방의 출처가 null이라 받는 쪽 주소를 지정할 수 없다 → "*". 대신 방에는 비밀을 보내지 않는다 (코드와 Pyodide 파일뿐)
    post: (message) => iframe.contentWindow?.postMessage(message, "*"),
    onMessage: (next) => { listener = next; },
    destroy: () => {
      window.removeEventListener("message", onWindowMessage);
      iframe.remove();
    },
  };
}

function clamp(value: number | undefined, maximum: number) {
  return value !== undefined && Number.isFinite(value) ? Math.max(0, Math.min(maximum, Math.floor(value))) : maximum;
}

const EMPTY: RunResult = { stdout: "", stderr: "", error: null, timedOut: false, truncated: false, stopped: false };

export function createPythonRunner(makeSandbox: SandboxFactory = createIframeSandbox, loadFiles: FilesLoader = loadPyodideFiles) {
  const listeners = new Set<(status: RunnerStatus) => void>();
  let status: RunnerStatus = "ready";
  let sandbox: Sandbox | null = null;
  let booting: Promise<Sandbox> | null = null;
  let current: { id: number; finish: (result: Partial<RunResult>) => void } | null = null;
  let nextId = 1;

  function publish(next: RunnerStatus) {
    status = next;
    for (const listener of listeners) listener(next);
  }

  // 방을 부수고 잊는다 (다음에 필요하면 새로 만든다)
  function discard() {
    sandbox?.destroy();
    sandbox = null;
    booting = null;
  }

  // 준비된 방을 돌려준다. 없으면 만들고 Python을 켠다
  function ready(): Promise<Sandbox> {
    if (sandbox && !booting) return Promise.resolve(sandbox);
    if (booting) return booting;
    const box = makeSandbox();
    sandbox = box;
    const attempt = new Promise<Sandbox>((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error("Python 실행기를 준비하는 데 너무 오래 걸립니다.")), BOOT_TIMEOUT_MS);
      box.onMessage((message) => {
        if (message.type === "sandbox-loaded") {
          loadFiles().then(
            (files) => box.post({ type: "boot", files, workerSource, inputShim }), // 방마다 복사본을 보낸다 (원본은 다음 방을 위해 남겨 둔다)
            (error) => { clearTimeout(timer); reject(error); },
          );
        } else if (message.type === "ready") {
          clearTimeout(timer);
          box.onMessage(onResult);
          resolve(box);
        } else if (message.type === "failed") {
          clearTimeout(timer);
          reject(new Error(message.message));
        }
      });
    });
    // 준비가 끝나면 "준비 중" 표시를 지운다. 그 사이 방을 버리고 새 방을 만들었다면(sandbox !== box) 새 방의 상태는 건드리지 않는다
    booting = attempt.then(
      (done) => { if (sandbox === box) booting = null; return done; },
      (error) => { if (sandbox === box) discard(); throw error; },
    );
    return booting;
  }

  function onResult(message: SandboxMessage) {
    if (message.type === "result" && current && message.id === current.id) current.finish(message.result);
  }

  function stop() {
    if (!current) return;
    discard(); // 돌고 있는 Python은 방째 버려야 확실히 멈춘다
    current.finish({ stopped: true });
  }

  // 배우기 단계에서 미리 불러 둔다 (실습 단계에 오면 바로 실행되게). 실패해도 조용히 넘어가고, 실행할 때 다시 시도한다
  function preload() {
    if (sandbox || booting) return;
    publish("loading");
    ready().then(() => { if (!current) publish("ready"); }, () => { if (!current) publish("ready"); });
  }

  function run(code: string, options: { timeoutMs?: number; maxOutput?: number; inputs?: string[] } = {}): Promise<RunResult> {
    stop();
    const timeout = clamp(options.timeoutMs, MAX_TIMEOUT_MS);
    const maxOutput = clamp(options.maxOutput, MAX_OUTPUT);
    const id = nextId++;
    return new Promise<RunResult>((resolve) => {
      let timer: ReturnType<typeof setTimeout> | undefined;
      const finish = (result: Partial<RunResult>) => {
        if (current?.id !== id) return;
        current = null;
        clearTimeout(timer);
        if (result.timedOut) discard();
        resolve({ ...EMPTY, ...result });
        publish(result.stopped || result.timedOut ? "stopped" : "ready");
      };
      current = { id, finish };
      if (code.length > MAX_CODE_LENGTH) return finish({ error: { type: "LimitError", message: "입력은 20,000자까지 가능합니다.", line: null } });
      if (!timeout) return finish({ timedOut: true });
      const inputs = options.inputs ?? [];
      if (inputs.length > MAX_INPUTS || inputs.some((v) => typeof v !== "string" || v.length > MAX_INPUT_LENGTH))
        return finish({ error: { type: "LimitError", message: `입력값은 ${MAX_INPUTS}개, 하나에 ${MAX_INPUT_LENGTH}자까지 가능합니다.`, line: null } });
      publish(sandbox && !booting ? "running" : "loading");
      ready().then(
        (box) => {
          if (current?.id !== id) return; // 준비하는 사이 멈춤을 눌렀다
          publish("running");
          timer = setTimeout(() => finish({ timedOut: true }), timeout); // 제한 시간은 지금부터 잰다
          box.post({ type: "run", id, code, maxOutput, inputs });
        },
        (error: Error) => finish({ error: { type: "RunnerError", message: error.message, line: null } }),
      );
    });
  }

  function onStatus(listener: (status: RunnerStatus) => void) {
    listeners.add(listener);
    listener(status);
    return () => { listeners.delete(listener); };
  }

  function reset() {
    stop();
    discard();
    publish("ready");
  }

  return { run, stop, onStatus, preload, reset };
}
