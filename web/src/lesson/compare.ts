// 실행 결과를 기대 출력과 비교하는 규칙 (한곳에서만 정한다)
// - print가 마지막에 붙이는 줄바꿈 "하나"만 떼고 비교한다. 앞 공백·사이 공백·빈 줄은 모두 그대로 비교한다
// - 오류·시간 초과·멈춤·출력 잘림이 있으면 출력이 같아 보여도 통과가 아니다
import type { RunResult } from "../services/codeRunner";

// 끝의 줄바꿈 하나만 뗀다 ("a\n\n" → "a\n": 빈 줄 하나는 남는다)
export function withoutFinalNewline(text: string): string {
  return text.endsWith("\n") ? text.slice(0, -1) : text;
}

export function outputMatches(stdout: string, expected: string): boolean {
  return withoutFinalNewline(stdout) === expected;
}

// 이 실행을 "통과"로 볼 수 있는가
export function isPass(result: RunResult, expected: string): boolean {
  if (result.error || result.timedOut || result.stopped || result.truncated) return false;
  return outputMatches(result.stdout, expected);
}
