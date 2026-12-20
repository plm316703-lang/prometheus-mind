// 한 번의 단원 시도를 저장 요청 본문(POST /api/attempts)으로 만드는 함수
// 모양은 계약(docs/p0-api.md의 AttemptRequest + 선택 칸 first_code)을 옮겨 적었다.
// api.ts·types.ts에 생기면(PR #64) 아래 타입은 지우고 그쪽을 import한다.
import type { TutorResponse } from "../services/tutorClient";

export interface AttemptRequestBody {
  id: string; // 저장 직전 crypto.randomUUID(). 같은 본문으로 다시 보낼 때는 같은 id를 쓴다
  lesson_id: string;
  lesson_version: number;
  first_code?: string; // 연습 단계에서 "처음 실행한" 코드 (실패한 실행 포함). 한 번도 실행하지 않았으면 칸을 뺀다
  code: string; // 연습 단계의 마지막 코드
  failures: string[]; // 연습 단계에서 통과하지 못한 실행 요약 (순서대로)
  output: string; // 연습 단계 마지막 실행의 출력
  explanation_before: string; // 가르치기 단계의 처음 설명
  explanation_after: string; // 설명 수정 단계의 고친 설명
  helps: string[]; // 연 사전 작성 힌트 (연 순서, "hint:1"처럼 1부터 센 번호)
  ai_sources: TutorResponse[]; // 받은 튜터·AI 학생 답 (사전 작성으로 바뀐 것은 source "hint")
  independent_code: string;
  independent_output: string;
  independent_result: "pass" | "fail" | "untried";
  open_questions: string[];
}

// 화면이 모아 둔 학습 상태 (LessonPage의 상태 중 저장할 것만)
export interface LessonProgress {
  firstCode: string | null;
  code: string;
  failures: string[];
  output: string;
  explanationBefore: string;
  explanationAfter: string;
  helps: string[];
  aiSources: TutorResponse[];
  independentCode: string;
  independentOutput: string;
  independentResult: "pass" | "fail" | "untried";
  openQuestions: string; // 한 줄에 하나
}

export function buildAttempt(
  id: string,
  lesson: { id: string; version: number },
  progress: LessonProgress,
): AttemptRequestBody {
  const body: AttemptRequestBody = {
    id,
    lesson_id: lesson.id,
    lesson_version: lesson.version,
    code: progress.code,
    failures: progress.failures,
    output: progress.output,
    explanation_before: progress.explanationBefore,
    explanation_after: progress.explanationAfter,
    helps: progress.helps,
    ai_sources: progress.aiSources,
    independent_code: progress.independentCode,
    independent_output: progress.independentOutput,
    independent_result: progress.independentResult,
    open_questions: progress.openQuestions
      .split("\n")
      .map((line) => line.trim())
      .filter((line) => line !== ""),
  };
  if (progress.firstCode !== null) body.first_code = progress.firstCode; // 실행한 적이 없으면 칸 자체를 뺀다
  return body;
}

// 통과하지 못한 실행 하나를 한 줄 요약으로
export function failureSummary(result: {
  error: { type: string; line: number | null; message: string } | null;
  timedOut: boolean;
  stopped: boolean;
  truncated: boolean;
}): string {
  if (result.error) {
    const where = result.error.line !== null ? ` (${result.error.line}번째 줄)` : "";
    return `${result.error.type}${where}: ${result.error.message}`;
  }
  if (result.timedOut) return "시간 초과";
  if (result.stopped) return "직접 멈춤";
  if (result.truncated) return "출력 잘림";
  return "출력이 기대와 다름";
}
