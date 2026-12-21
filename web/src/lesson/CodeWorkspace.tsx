// 코드 작업대: 편집기 + 실행/멈춤/다시 실행 버튼 + 출력 칸
// 큰 흐름: 실행 → 실행기(runner.run)가 결과를 돌려줌 → 출력 칸에 표준 출력·오류·시간 초과·잘림을 보여 줌
//         → 기대 출력이 있으면 비교해서 통과면 작은 불꽃, 아니면 무엇이 다른지 보여 줌
// 실행기가 연결되지 않았으면(null) 버튼을 막고 이유를 보여 준다
import { useEffect, useRef, useState } from "react";
import { Flame } from "../design/Flame";
import { DEFAULT_RUN_OPTIONS, SUPPORTED_SYNTAX_NOTE } from "../services/codeRunner";
import type { CodeRunner, RunError, RunResult, RunnerStatus } from "../services/codeRunner";
import "./lesson.css";
import { CodeEditor } from "./CodeEditor";
import { isPass } from "./compare";

const STATUS_LABELS: Record<RunnerStatus, string> = {
  loading: "실행기 준비 중",
  ready: "준비됨",
  running: "실행 중",
  stopped: "멈춤",
};

// 실행기 상태를 구독해서 React 상태로 바꾼다
export function useRunnerStatus(runner: CodeRunner | null): RunnerStatus | null {
  const [status, setStatus] = useState<RunnerStatus | null>(null);
  useEffect(() => {
    if (!runner) return;
    return runner.onStatus(setStatus); // onStatus가 돌려준 구독 해제 함수를 정리 함수로 쓴다
  }, [runner]);
  return runner ? status : null;
}

// 오류 종류별로 학습자에게 건넬 한 줄 안내 (결정 0020: 진짜 Python의 오류 이름 기준)
// 오류 메시지 원문(영어)은 그대로 보여 주고, 초보자가 무엇을 확인하면 되는지를 한국어로 덧붙인다
function errorAdvice(error: RunError): string {
  switch (error.type) {
    case "SyntaxError":
      return "문법이 맞지 않아요. 괄호·따옴표가 짝이 맞는지, if·for 줄 끝에 콜론(:)이 있는지 확인해 보세요.";
    case "IndentationError":
      return "들여쓰기(줄 앞 빈칸)가 맞지 않아요. 같은 묶음의 줄은 빈칸 수를 똑같이 맞춰 보세요.";
    case "NameError":
      return "그 이름의 변수나 함수를 먼저 만들었는지, 철자(대소문자 포함)가 같은지 확인해 보세요.";
    case "TypeError":
      return "종류가 다른 값끼리 계산했어요. 예를 들어 글자(문자열)와 숫자는 바로 더할 수 없어요. str()이나 int()로 종류를 맞춰 보세요.";
    case "ValueError":
      return "값의 모양이 맞지 않아요. 예를 들어 int(\"abc\")처럼 숫자로 바꿀 수 없는 글자를 바꾸려 했는지 확인해 보세요.";
    case "ZeroDivisionError":
      return "0으로 나눌 수 없어요. 나누는 값이 0이 되는지 확인해 보세요.";
    case "IndexError":
      return "목록에 없는 자리 번호를 썼어요. 번호는 0부터 시작해요.";
    case "KeyError":
      return "딕셔너리에 없는 키를 찾았어요. 키의 철자를 확인해 보세요.";
    case "RunnerError":
      return "실행기를 준비하지 못했어요. 잠시 뒤 다시 실행해 보세요. 계속되면 새로 고침(F5)을 해 보세요.";
    default:
      return "";
  }
}

interface Props {
  runner: CodeRunner | null;
  code: string;
  onCodeChange: (code: string) => void;
  initialCode: string; // "처음 코드로"를 누르면 돌아갈 코드
  expected?: string; // 기대 출력. 있으면 실행 뒤 비교한다
  editorLabel: string;
  onResult?: (result: RunResult, passed: boolean) => void; // 실행이 끝날 때마다 부모에게 알린다 (실패 기록 등)
  inputs?: string[]; // 단원에서 미리 정한 input() 값. 있으면 실행기에 넘기고 화면에 보여 준다 (0020)
}

export function CodeWorkspace({ runner, code, onCodeChange, initialCode, expected, editorLabel, onResult, inputs = [] }: Props) {
  const status = useRunnerStatus(runner);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<RunResult | null>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  async function run() {
    if (!runner) return;
    setRunning(true);
    setResult(null);
    const next = await runner.run(code, { ...DEFAULT_RUN_OPTIONS, inputs });
    if (!mounted.current) return; // 실행 중에 다른 단계로 넘어갔으면 결과를 버린다
    setRunning(false);
    setResult(next);
    onResult?.(next, expected !== undefined && isPass(next, expected));
  }

  const busy = running || status === "running";
  const passed = result !== null && expected !== undefined && isPass(result, expected);
  const failedRun = result !== null && !passed && (result.error || result.timedOut || result.stopped || result.truncated);

  return (
    <div className="workspace">
      <p className="workspace__note" role="note">
        {SUPPORTED_SYNTAX_NOTE}
      </p>
      {inputs.length > 0 && (
        // 키보드 대신 들어갈 값을 미리 보여 준다 (코딩 시험의 "입력 예시"처럼)
        <p className="workspace__inputs">
          이번 실행의 입력값: {inputs.map((value, i) => <code key={i}>{value}</code>)}
        </p>
      )}
      <CodeEditor value={code} onChange={onCodeChange} label={editorLabel} />
      <div className="workspace__bar">
        <button type="button" className="primary" onClick={run} disabled={!runner || busy}>
          ▶ 실행
        </button>
        <button type="button" onClick={() => runner?.stop()} disabled={!runner || !busy}>
          ■ 멈춤
        </button>
        {failedRun && (
          <button type="button" onClick={run} disabled={!runner || busy}>
            ↻ 다시 실행
          </button>
        )}
        <button type="button" className="ghost" onClick={() => onCodeChange(initialCode)} disabled={busy}>
          처음 코드로
        </button>
        <span className="workspace__status" data-status={status ?? "none"}>
          {runner ? (status ? STATUS_LABELS[status] : "") : "실행기가 연결되지 않았습니다"}
        </span>
      </div>

      {/* 출력 칸: 결과가 바뀌면 화면 읽기 프로그램이 읽어 준다 */}
      <div className="output" aria-live="polite" aria-label="실행 결과">
        {busy && <p className="output__running">실행 중… 멈추려면 ■ 멈춤을 누르세요.</p>}
        {result && <ResultView result={result} expected={expected} passed={passed} />}
      </div>
    </div>
  );
}

function ResultView({ result, expected, passed }: { result: RunResult; expected?: string; passed: boolean }) {
  return (
    <>
      {result.stopped && <p className="output__flag">실행을 멈췄습니다.</p>}
      {result.timedOut && (
        <p className="output__flag">시간 제한({DEFAULT_RUN_OPTIONS.timeoutMs / 1000}초) 안에 끝나지 않아 멈췄습니다.</p>
      )}
      {result.truncated && <p className="output__flag">출력이 너무 길어 앞부분만 보여 줍니다.</p>}
      <h4 className="output__title">출력</h4>
      <pre className="output__stdout">{result.stdout === "" ? "(출력 없음)" : result.stdout}</pre>
      {result.error && (
        <div className="output__error" role="alert">
          <p>
            <strong>{result.error.type}</strong>
            {result.error.line !== null && <> · {result.error.line}번째 줄</>}: {result.error.message}
          </p>
          {errorAdvice(result.error) && <p className="output__advice">{errorAdvice(result.error)}</p>}
        </div>
      )}
      {expected !== undefined && passed && (
        <p className="output__pass" role="status">
          <Flame size={22} animate label="성공" /> 기대 출력과 같아요!
        </p>
      )}
      {/* 오류·멈춤 없이 끝났는데 출력만 다를 때: 나란히 비교 */}
      {expected !== undefined && !passed && !result.error && !result.stopped && !result.timedOut && (
        <div className="output__compare">
          <p>기대 출력과 다릅니다. 줄마다 빈칸과 글자를 비교해 보세요.</p>
          <div className="output__columns">
            <div>
              <h4 className="output__title">기대 출력</h4>
              <pre>{expected}</pre>
            </div>
            <div>
              <h4 className="output__title">내 출력</h4>
              <pre>{result.stdout}</pre>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
