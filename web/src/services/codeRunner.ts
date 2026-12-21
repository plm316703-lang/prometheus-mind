// 코드 실행기(runner)의 모양. 화면은 이 모양만 알고, 실제 실행기가 무엇인지는 모른다.
// 계약(docs/p0-api.md): web/src/runner.ts가 run·stop·onStatus를 이름으로 내보낸다 (결정 0020: 격리된 Pyodide).
// 그 모듈 전체(import * as runner from "../runner")가 아래 CodeRunner 모양과 그대로 맞는다.
// 지금 화면 쪽에서는 이 파일의 타입만 쓰고, 실제 실행기 연결은 services/index.ts 한곳에서 한다.

export type RunnerStatus = "loading" | "ready" | "running" | "stopped";

export interface RunError {
  type: string; // 파이썬 오류 이름 (예: NameError, SyntaxError)
  message: string;
  line: number | null; // 학습자 코드의 몇 번째 줄인지. 알 수 없으면 null
}

export interface RunResult {
  stdout: string;
  stderr: string;
  error: RunError | null; // 오류 없이 끝났으면 null
  timedOut: boolean; // timeoutMs 안에 끝나지 않아 멈췄다
  truncated: boolean; // 출력이 maxOutput 글자를 넘어 뒷부분을 잘랐다
  stopped: boolean; // 학습자가 "멈춤"을 눌러 멈췄다
}

export interface RunOptions {
  timeoutMs: number;
  maxOutput: number; // 글자 수
  inputs?: string[]; // (선택) input()이 차례로 받을 미리 정한 값. 없거나 비면 input()은 안내 오류
}

export interface CodeRunner {
  run(code: string, options: RunOptions): Promise<RunResult>;
  stop(): void;
  onStatus(listener: (status: RunnerStatus) => void): () => void; // 돌려받은 함수를 부르면 구독을 끊는다
  preload?(): void; // (선택) 실행 전에 미리 준비해 둔다. 없는 실행기도 있다 (모의 실행기 등)
}

// 화면이 쓰는 기본 제한값. 실제 실행기는 2초·10,000자보다 큰 값을 그 상한으로 줄인다
export const DEFAULT_RUN_OPTIONS: RunOptions = { timeoutMs: 2000, maxOutput: 10_000 };

// 실행기 안내 (결정 0020). 편집기 옆에 늘 보여 준다
export const SUPPORTED_SYNTAX_NOTE = "브라우저 안의 진짜 Python으로 실행해요. input()은 단원에서 미리 정한 값을 받고, 인터넷 연결은 쓸 수 없어요.";
