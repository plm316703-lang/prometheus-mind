// 개발·테스트용 모의(mock) 코드 실행기. 실제 실행기(web/src/runner.ts)와 같은 모양(CodeRunner)이다.
//
// 결정 0020 이후 실제 실행기는 진짜 Python(Pyodide)이라 훨씬 많은 문법을 안다.
// 이 모의 실행기는 화면 테스트를 빠르고 예측 가능하게 하려는 "작은 가짜"로만 남긴다 (실제 실행기와 같은 범위가 아님).
// 지원 문법: 변수 대입, 정수, 문자열, 덧셈(+), print() (주석 # 허용)
//   - 그 밖의 문법은 SyntaxError, 없는 변수는 NameError, 정수+문자열은 TypeError, 줄 앞 공백은 IndentationError
// 모의 전용 기능 (실제 실행기에는 없다)
//   - "# mock:timeout" 줄이 있으면 끝나지 않는 코드처럼 timeoutMs까지 기다렸다가 timedOut을 돌려준다 (멈춤 시험용)
// 앱에서는 VITE_PROMETHEUS_MOCKS=1 일 때만 쓰인다 (services/index.tsx)
import type { CodeRunner, RunError, RunOptions, RunResult, RunnerStatus } from "../services/codeRunner";

type Value = string | bigint; // 정수는 아주 큰 수도 정확히 다루도록 BigInt로 둔다

const RESERVED = new Set(
  "False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield print".split(
    " ",
  ),
);

export const UNSUPPORTED_MESSAGE = "변수 대입, 정수, 문자열, 덧셈, print만 사용할 수 있습니다.";

// 오류를 던질 때 쓰는 표시용 값 (진짜 JS 오류와 구분하기 위해 따로 만든다)
class Stop {
  constructor(readonly error: RunError) {}
}

// 코드를 한 줄씩 읽어 실행한 결과를 돌려준다 (동기 함수: 테스트에서 바로 부를 수 있다)
export function interpret(code: string, maxOutput: number): RunResult {
  const result: RunResult = { stdout: "", stderr: "", error: null, timedOut: false, truncated: false, stopped: false };
  const variables = new Map<string, Value>();
  let lineNo = 0;
  let source = "";
  let pos = 0;
  let budget = maxOutput;

  const fail = (type: string, message: string): never => {
    throw new Stop({ type, message, line: lineNo });
  };
  const syntax = (): never => fail("SyntaxError", UNSUPPORTED_MESSAGE);
  const skipSpaces = () => {
    while (source[pos] === " " || source[pos] === "\t") pos++;
  };
  const take = (char: string) => {
    skipSpaces();
    if (source[pos] !== char) return false;
    pos++;
    return true;
  };
  const readName = () => {
    skipSpaces();
    const id = /^[a-zA-Z_]\w*/.exec(source.slice(pos))?.[0];
    if (!id) return syntax();
    pos += id.length;
    return id;
  };

  // 값 하나: 문자열 / 정수 / 변수 이름
  const atom = (): Value => {
    skipSpaces();
    const quote = source[pos];
    if (quote === '"' || quote === "'") {
      pos++;
      let text = "";
      while (pos < source.length) {
        let char = source[pos++];
        if (char === quote) return text;
        if (char === "\\") {
          char = source[pos++];
          if (char === "n") char = "\n";
          else if (char === "t") char = "\t";
          else if (char !== '"' && char !== "'" && char !== "\\") syntax();
        }
        text += char;
      }
      return syntax(); // 닫는 따옴표가 없다
    }
    const digits = /^-?(?:0|[1-9][0-9]*)/.exec(source.slice(pos))?.[0];
    if (digits) {
      pos += digits.length;
      return BigInt(digits);
    }
    const id = readName();
    if (RESERVED.has(id)) syntax();
    const value = variables.get(id);
    return value === undefined ? fail("NameError", `정의되지 않은 변수입니다: ${id}`) : value;
  };

  // 식: 값 + 값 + ... (같은 종류끼리만 더한다)
  const expression = (): Value => {
    let value = atom();
    while (take("+")) {
      const right = atom();
      if (typeof value === "bigint" && typeof right === "bigint") value += right;
      else if (typeof value === "string" && typeof right === "string") value += right;
      else fail("TypeError", "같은 종류의 값끼리만 더할 수 있습니다.");
    }
    return value;
  };

  try {
    for (source of code.replace(/\r\n?/g, "\n").split("\n")) {
      lineNo++;
      pos = 0;
      skipSpaces();
      if (pos === source.length || source[pos] === "#") continue; // 빈 줄, 주석 줄
      if (pos > 0) fail("IndentationError", "줄 앞의 공백을 지워 주세요.");
      const id = readName();
      let printed: string | null = null;
      if (id === "print") {
        if (!take("(")) syntax();
        const parts: string[] = [];
        if (!take(")")) {
          parts.push(String(expression()));
          while (take(",")) parts.push(String(expression()));
          if (!take(")")) syntax();
        }
        printed = parts.join(" ") + "\n"; // 쉼표로 넘긴 값 사이에는 빈칸 하나
      } else {
        if (RESERVED.has(id) || !take("=")) syntax();
        variables.set(id, expression());
      }
      skipSpaces();
      if (pos < source.length && source[pos] !== "#") syntax(); // 줄 끝에 남은 글자가 있다
      if (printed !== null) {
        for (const char of printed) {
          if (budget-- <= 0) {
            result.truncated = true;
            return result;
          }
          result.stdout += char;
        }
      }
    }
  } catch (thrown) {
    if (!(thrown instanceof Stop)) throw thrown;
    result.error = thrown.error;
    result.stderr = `${thrown.error.type}: ${thrown.error.message} (${thrown.error.line}번째 줄)`;
  }
  return result;
}

export interface MockRunnerOptions {
  loadDelayMs?: number; // 처음 "loading" → "ready"까지 걸리는 시간 (실제 실행기 준비를 흉내)
  runDelayMs?: number; // 한 번 실행에 걸리는 시간
}

// 모의 실행기 하나를 만든다. 테스트는 지연을 0으로 주어 바로 끝나게 한다
export function createMockRunner({ loadDelayMs = 300, runDelayMs = 250 }: MockRunnerOptions = {}): CodeRunner {
  const listeners = new Set<(status: RunnerStatus) => void>();
  let status: RunnerStatus = loadDelayMs > 0 ? "loading" : "ready";
  let finishCurrent: ((result: Partial<RunResult>) => void) | null = null; // 실행 중인 run을 끝내는 함수

  const publish = (next: RunnerStatus) => {
    status = next;
    listeners.forEach((listener) => listener(next));
  };
  if (status === "loading") setTimeout(() => publish("ready"), loadDelayMs);

  return {
    onStatus(listener) {
      listeners.add(listener);
      listener(status); // 구독하자마자 지금 상태를 한 번 알려 준다
      return () => listeners.delete(listener);
    },

    stop() {
      finishCurrent?.({ stopped: true });
    },

    run(code: string, { timeoutMs, maxOutput }: RunOptions): Promise<RunResult> {
      finishCurrent?.({ stopped: true }); // 이전 실행이 남아 있으면 먼저 멈춘다
      return new Promise((resolve) => {
        const empty: RunResult = { stdout: "", stderr: "", error: null, timedOut: false, truncated: false, stopped: false };
        let timer: ReturnType<typeof setTimeout>;
        const finish = (result: Partial<RunResult>) => {
          if (finishCurrent !== finish) return; // 이미 끝난 실행
          finishCurrent = null;
          clearTimeout(timer);
          resolve({ ...empty, ...result });
          publish(result.stopped || result.timedOut ? "stopped" : "ready");
        };
        finishCurrent = finish;
        publish("running");
        if (/^#\s*mock:timeout\s*$/m.test(code)) {
          timer = setTimeout(() => finish({ timedOut: true }), timeoutMs); // 끝나지 않는 코드 흉내
        } else {
          timer = setTimeout(() => finish(interpret(code, maxOutput)), runDelayMs);
        }
      });
    },
  };
}
