// 저장된 단원 시도(GET /api/attempts)를 보여 주는 조각들
// - AttemptList: 시도 목록 (최근 것부터). 독립 수행 결과·연 힌트 수·받은 AI 답 수
// - CodeChange: 가장 최근 시도의 "처음 실행한 코드(first_code) → 마지막 코드", "처음 설명 → 고친 설명"
// - lessonTitle / attemptOpenQuestions: 시도 기록을 화면 글로 바꾸는 작은 도우미
import { PYTHON_COURSE } from "../content/course";
import { dateOnly } from "../schedule";
import type { Attempt } from "../types";

export const RESULT_LABELS: Record<Attempt["independent_result"], string> = {
  pass: "독립 수행 통과",
  fail: "독립 수행 아직",
  untried: "독립 수행 안 함",
};

// 단원 id(예: "variables")를 목차의 단원 이름(예: "변수와 출력")으로 바꾼다. 목차에 없으면 id를 그대로 보여 준다
export function lessonTitle(lessonId: string): string {
  return PYTHON_COURSE.find((unit) => unit.lessonId === lessonId)?.title ?? lessonId;
}

// 시도마다 남긴 "아직 풀리지 않은 질문"을 단원 이름과 함께 모은다 (빈 줄은 건너뛴다)
export function attemptOpenQuestions(attempts: Attempt[]): { question: string; topic: string }[] {
  return newestFirst(attempts).flatMap((attempt) =>
    (attempt.open_questions ?? [])
      .filter((q) => q.trim() !== "")
      .map((question) => ({ question, topic: lessonTitle(attempt.lesson_id) })),
  );
}

// 최근 것부터 (저장 순서의 반대)
export function newestFirst(attempts: Attempt[]): Attempt[] {
  return [...attempts].sort((a, b) => b.created_at.localeCompare(a.created_at));
}

export function AttemptList({ attempts }: { attempts: Attempt[] }) {
  if (attempts.length === 0) return <p className="muted">아직 저장한 단원 시도가 없습니다.</p>;
  return (
    <ul className="list" aria-label="단원 시도 목록">
      {newestFirst(attempts).map((attempt) => (
        <li key={attempt.id}>
          <strong>{lessonTitle(attempt.lesson_id)}</strong>
          <span className={`tag ${attempt.independent_result === "pass" ? "new" : ""}`}>
            {RESULT_LABELS[attempt.independent_result]}
          </span>
          <span className="muted">
            {/* AI 답 = 튜터 답 + AI 학생 질문. 실습 실패 = ③ 직접 작성 단계에서 기대 출력과 달랐던 실행 (독립 수행은 결과로 따로 남는다) */}
            {dateOnly(attempt.created_at)} · 힌트 {attempt.helps.length}개 · AI 답 {attempt.ai_sources.filter((answer) => answer.source !== "hint").length}개 · 실습 실패 {attempt.failures.length}번
          </span>
          {(attempt.open_questions ?? []).some((q) => q.trim() !== "") && (
            <ul className="muted" aria-label="남긴 질문">
              {attempt.open_questions
                .filter((q) => q.trim() !== "")
                .map((question, i) => (
                  <li key={i}>질문: {question}</li>
                ))}
            </ul>
          )}
        </li>
      ))}
    </ul>
  );
}

export function CodeChange({ attempt }: { attempt: Attempt }) {
  return (
    <div className="change">
      <div className="change__pair">
        <div>
          <h4 className="output__title">처음 실행한 코드</h4>
          <pre>{attempt.first_code ?? "(실행 기록 없음)"}</pre>
        </div>
        <div>
          <h4 className="output__title">마지막 코드</h4>
          <pre>{attempt.code || "(비어 있음)"}</pre>
        </div>
      </div>
      {(attempt.explanation_before || attempt.explanation_after) && (
        <div className="change__pair">
          <div>
            <h4 className="output__title">처음 설명</h4>
            <p>{attempt.explanation_before || "(비어 있음)"}</p>
          </div>
          <div>
            <h4 className="output__title">고친 설명</h4>
            <p>{attempt.explanation_after || "(비어 있음)"}</p>
          </div>
        </div>
      )}
    </div>
  );
}
