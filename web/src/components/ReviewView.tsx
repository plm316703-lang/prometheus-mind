// "복습하기" 화면: 학습 순환 ⑥ 복습 (AI 없이 다시 풀기)
// 복습 화면 규칙(MVP 2장):
//   - 시작할 때는 질문(questions[].question)과 과제(exercise.task, exercise.expected)만 보여 준다
//   - 지난 설명(answer)·피드백(feedback)·풀이 메모(exercise.note)는 결과(pass/fail/skip)를 제출한 "뒤에" 보여 준다
// 제출: POST /api/records/{id}/reviews  본문 {day, result} → 201이면 바뀐 기록 전체가 돌아온다
// 옛 기록 대비: questions가 없거나 질문 글이 모두 비어 있으면 "질문 없음", exercise가 null이거나
//   task가 비어 있으면 "과제 없음"으로 본다 (expected만 있으면 무엇을 풀지 모르므로 과제로 치지 않는다).
//   둘 다 없으면 다시 풀 내용이 없으므로 결과 버튼을 막는다
//   400 규칙 위반(이미 완료한 차수 등) · 404 기록 없음 · 409 충돌 · 500 파일 손상 → 서버 문구를 그대로 보여 준다
import { lazy, Suspense, useState } from "react";
import { ApiError, postJson } from "../api";
import type { LearningRecord, NewReviewRequest, Review } from "../types";

import { useServices } from "../services";
import { dateOnly } from "../schedule";

const Workspace = lazy(() => import("../lesson/CodeWorkspace").then(m => ({ default: m.CodeWorkspace })));

interface Props {
  record: LearningRecord; // 오늘의 복습 목록에서 고른 기록
  day: number; // 복습 차수 (1·3·7)
  onHome: () => void;
}

const RESULT_LABELS: Record<Review["result"], string> = {
  pass: "pass (expected와 같았다)",
  fail: "fail (다르거나 못 풀었다)",
  skip: "skip (오늘은 건너뜀)",
};

// 비어 있거나 없는 글자 칸을 안전하게 다듬는다 (옛 기록에는 칸이 없거나 null일 수 있다)
function text(value: string | null | undefined): string {
  return (value ?? "").trim();
}

export function ReviewView({ record, day, onHome }: Props) {
  // 제출에 성공하면 서버가 돌려준 기록을 담는다. null이면 아직 제출 전 → 지난 설명을 숨긴다
  const [submitted, setSubmitted] = useState<{ record: LearningRecord; result: Review["result"] } | null>(null);
  const { runner } = useServices();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false); // 보내는 중에는 버튼을 막아 같은 결과가 두 번 가지 않게 한다

  async function submit(result: Review["result"]) {
    setSending(true);
    setError("");
    try {
      const body: NewReviewRequest = { day, result };
      const updated = await postJson<LearningRecord>(`/api/records/${record.id}/reviews`, body, record.revision ?? 0);
      setSubmitted({ record: updated, result });
    } catch (e) {
      setError(e instanceof ApiError && e.status === 409
        ? "다른 탭에서 기록이 바뀌었습니다. 작성한 코드를 복사한 뒤 복습 목록에서 최신 기록을 확인해 주세요."
        : (e as Error).message);
    } finally {
      setSending(false);
    }
  }

  // 제출 뒤에는 서버가 돌려준 최신 기록을, 제출 전에는 목록에서 받은 기록을 쓴다
  const shown = submitted?.record ?? record;

  // 다시 풀 수 있는 내용만 센다: 질문 글이 있는 질문, task가 있는 과제
  const allQuestions = (shown.questions ?? []).filter((q) => q != null);
  const hasRealQuestion = allQuestions.some((q) => text(q.question) !== "");
  const ex = shown.exercise ?? null;
  const task = text(ex?.task);
  const expected = text(ex?.expected);
  const note = text(ex?.note);
  // 질문도 과제(task)도 없으면 무엇을 풀었는지 판단할 수 없으므로 결과를 남기지 못하게 한다
  const hasContent = hasRealQuestion || task !== "";
  // 과제 칸: 제출 전에는 task가 있을 때만 보여 준다(풀 내용).
  //   제출 뒤에는 task·expected·note 중 하나라도 남아 있으면 보여 주어, 지난 풀이 메모가 빠지지 않게 한다
  const showExercise = ex !== null && (submitted ? task !== "" || expected !== "" || note !== "" : task !== "");
  // 질문 칸: 진짜 질문이 하나라도 있으면 예전처럼 모든 질문을 보여 준다(질문 글이 빈 것도 포함).
  //   진짜 질문이 없으면 제출 전에는 숨기고, 제출 뒤에는 빈 질문에 남은 지난 설명·피드백을 보여 준다
  const questions = hasRealQuestion || submitted ? allQuestions : [];

  return (
    <section>
      <h2>
        복습하기: {record.topic} · {day}일 차
      </h2>
      <p className="muted">AI와 지난 설명 없이 다시 풀어 보세요. 결과를 고르면 지난 설명과 피드백이 열립니다.</p>

      <div className={task ? "bench" : ""}>
      <div>
      {/* 질문이 있을 때만 질문 칸을 보여 준다. 없으면 아래 과제만으로 복습한다 */}
      {questions.length > 0 && (
        <>
          <h3 className="step">질문</h3>
          <ol>
            {questions.map((q, i) => (
              <li key={i}>
                <p>{text(q.question) || "(질문 글 없음)"}</p>
                {submitted && (
                  <div className="reveal">
                    <p>
                      <strong>지난 설명:</strong> {text(q.answer) || "(비어 있음)"}
                    </p>
                    <p>
                      <strong>받은 피드백:</strong> {text(q.feedback) || "(비어 있음)"}
                    </p>
                  </div>
                )}
              </li>
            ))}
          </ol>
        </>
      )}

      {showExercise && (
        <>
          <h3 className="step">과제</h3>
          {task && <p>{task}</p>}
          {/* 통과 기준이 비어 있는 옛 기록은 줄을 아예 빼고, 비교 기준 없이 스스로 판단한다 */}
          {expected && (
            <p>
              <strong>통과 기준:</strong> {expected}
            </p>
          )}
          {/* 안내 문구: 통과 기준이 있을 때만 "기준과 비교"를 말한다. 없으면 과제의 요구대로 되는지 확인하게 한다 */}
          {task &&
            (expected ? (
              <p className="muted">
                코드를 직접 실행해서 결과가 통과 기준과 같은지 비교하세요. "오류 없이 끝났다"만으로는 통과가 아닙니다.
              </p>
            ) : (
              <p className="muted">
                코드를 직접 실행해서 과제가 요구한 대로 동작하는지 확인하세요. "오류 없이 끝났다"만으로는 통과가 아닙니다.
              </p>
            ))}
          {submitted && (
            <div className="reveal">
              <p>
                <strong>지난 풀이 메모:</strong> {note || "(비어 있음)"}
              </p>
            </div>
          )}
        </>
      )}

      </div>
      {task && (submitted ? <div><h3>이번 풀이</h3><pre>{code || "작성한 코드가 없습니다."}</pre></div> :
        <div><h3>직접 풀어 보기</h3>
          <Suspense fallback="편집기 준비 중…">
            <Workspace runner={runner} initialCode="" code={code} onCodeChange={setCode} editorLabel="복습 코드 편집기" />
          </Suspense>
          <small>복습 코드는 이 화면을 떠나면 사라집니다.</small>
        </div>)}
      </div>
      {submitted && <div className="cosmos history">
        <h3>복습 타임라인</h3>
        {shown.reviews.map((review,i) => <span key={i}>{dateOnly(review.done_at)} · {review.day}일 차 · {{pass:"통과", fail:"재도전", skip:"건너뜀"}[review.result]}</span>)}
      </div>}
      {!hasContent && (
        <p className="muted" role="note">
          이 기록에는 다시 풀 내용(질문이나 과제)이 없어서 결과를 남길 수 없습니다.
        </p>
      )}

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {submitted ? (
        <p className="done" role="status">
          {day}일 차 복습 결과를 기록했습니다: <strong>{submitted.result}</strong>.
          {submitted.result === "skip" && " skip은 완료로 치지 않아 오늘의 복습에 계속 보입니다."}
        </p>
      ) : (
        <div className="actions">
          {(Object.keys(RESULT_LABELS) as Review["result"][]).map((result) => (
            <button key={result} type="button" disabled={sending || !hasContent} onClick={() => submit(result)}>
              {RESULT_LABELS[result]}
            </button>
          ))}
        </div>
      )}
      <div className="actions">
        <button type="button" onClick={onHome}>
          홈으로
        </button>
      </div>
    </section>
  );
}
