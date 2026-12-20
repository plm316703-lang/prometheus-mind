import type { RunResult } from "./runner";

type Value = string | bigint;
const reserved = new Set(
  "False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield print".split(" "),
);

// 입력을 직접 읽는다. 변수에는 문자열과 정수만 들어가며 외부 객체나 함수를 찾지 않는다.
export function interpret(code: string, maxOutput: number): RunResult {
  const result: RunResult = {
    stdout: "", stderr: "", error: null, timedOut: false, truncated: false, stopped: false,
  };
  const variables = new Map<string, Value>();
  let line = 0;
  let steps = 5000;
  let remaining = 200000;
  let source = "";
  let pos = 0;

  function fail(type: string, message: string): never {
    result.error = { type, message, line };
    throw result;
  }
  function syntax(): never {
    fail("SyntaxError", "변수 대입, 정수, 문자열, 덧셈, print만 사용할 수 있습니다.");
  }
  function skip() {
    while (source[pos] === " " || source[pos] === "\t") pos++;
  }
  function take(char: string) {
    skip();
    if (source[pos] !== char) return false;
    pos++;
    return true;
  }
  function name() {
    skip();
    const id = /^[a-zA-Z_]\w*/.exec(source.slice(pos))?.[0];
    if (!id) return syntax();
    pos += id.length;
    return id;
  }
  function atom(): Value {
    if (--steps < 0) fail("LimitError", "연산 횟수 제한을 넘었습니다.");
    skip();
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
      return syntax();
    }
    const digits = /^-?(?:0|[1-9][0-9]*)/.exec(source.slice(pos))?.[0];
    if (digits) {
      if (digits.length > 256) fail("LimitError", "정수가 너무 깁니다.");
      pos += digits.length;
      return BigInt(digits);
    }
    const id = name();
    if (reserved.has(id)) syntax();
    return variables.get(id) ?? fail("NameError", "정의되지 않은 변수입니다.");
  }
  function expression() {
    let value = atom();
    while (take("+")) {
      const right = atom();
      if (typeof value === "bigint" && typeof right === "bigint") value += right;
      else if (typeof value === "string" && typeof right === "string") {
        // 짧은 입력으로 문자열을 반복해서 두 배로 늘리는 경우도 합치기 전에 차단한다.
        remaining -= value.length + right.length;
        if (remaining < 0) fail("LimitError", "문자열 연산 제한을 넘었습니다.");
        value += right;
      } else fail("TypeError", "같은 종류의 값끼리만 더할 수 있습니다.");
    }
    return value;
  }

  try {
    for (source of code.replace(/\r\n?/g, "\n").split("\n")) {
      line++;
      pos = 0;
      skip();
      if (pos === source.length || source[pos] === "#") continue;
      if (pos) fail("IndentationError", "줄 앞의 공백을 지워 주세요.");
      const id = name();
      const output: string[] = [];
      if (id === "print") {
        if (!take("(")) syntax();
        if (!take(")")) {
          output.push(String(expression()));
          while (take(",")) output.push(" ", String(expression()));
          if (!take(")")) syntax();
        }
        output.push("\n");
      } else {
        if (reserved.has(id) || !take("=")) syntax();
        variables.set(id, expression());
      }
      skip();
      if (pos < source.length && source[pos] !== "#") syntax();
      for (const part of output) for (const char of part) {
        if (maxOutput-- <= 0) {
          result.truncated = true;
          return result;
        }
        result.stdout += char;
      }
    }
  } catch (error) {
    if (error !== result) throw error;
  }
  return result;
}

if (typeof window === "undefined" && typeof self !== "undefined") {
  self.onmessage = ({ data }) => self.postMessage(interpret(data.code, data.maxOutput));
  self.postMessage("ready");
}
