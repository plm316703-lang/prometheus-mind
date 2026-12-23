// 화면이 쓰는 코드 실행기 (계약: docs/p0-api.md — run·stop·onStatus를 이름으로 내보낸다)
// 결정 0020: 손으로 짠 제한 해석기를 지우고, 격리된 방(sandbox iframe) 안의 진짜 Python(Pyodide)으로 바꿨다.
// 본체는 runner/pythonRunner.ts. 이 파일은 앱 전체가 함께 쓰는 실행기 하나를 만들어 이름으로 내보내기만 한다.
import { createPythonRunner } from "./runner/pythonRunner";

export type { RunResult, RunnerStatus } from "./services/codeRunner";

const runner = createPythonRunner();

export const run = runner.run;
export const stop = runner.stop;
export const resetRunner = runner.reset;
export const onStatus = runner.onStatus;
export const preload = runner.preload; // 배우기 단계에서 미리 Python을 켜 둔다
