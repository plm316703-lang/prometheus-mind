// 오류 종류별로 학습자에게 건넬 한 줄 안내 (결정 0020: 진짜 Python의 오류 이름 기준)
// 내용은 content/python/errors.json 한 곳에 있다. 서버의 「더 도움받기」도 같은 파일을 읽어서 설명이 서로 달라지지 않는다
import errors from "../../../content/python/errors.json";

const ADVICE = new Map(errors.map((error) => [error.id, error.advice]));
// Python 오류가 아니라 실행기 자체의 문제라서 따로 둔다
ADVICE.set("RunnerError", "실행기를 준비하지 못했어요. 잠시 뒤 다시 실행해 보세요. 계속되면 새로 고침(F5)을 해 보세요.");

export function errorAdvice(type: string): string {
  return ADVICE.get(type) ?? "";
}

// 튜터에게 알려 줄 오류인가. 실행기 문제(RunnerError·LimitError)는 학습자의 코드와 상관없으므로 뺀다
export function isPythonError(type: string): boolean {
  return type !== "RunnerError" && type !== "LimitError";
}
