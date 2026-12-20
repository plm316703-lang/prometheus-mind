// "새로 공부하기" 화면: 학습 순환 ①~⑤를 한 화면에서 하고, 마치면 POST /api/records로 기록을 저장한다
// 큰 흐름: ① 사례 보기 → ②③ 질문마다 내 설명 쓰기 → ④ 막히면 도움을 골라 열기(연 순서 기록)
//         → ⑤ 조건 하나를 코드로 옮겨 직접 실행하고 pass/fail 입력 → 저장
// 정답(answer)은 이 화면에서도 그리지 않는다. 도움 본문은 학습자가 연 것만 보여 준다
import { useState } from "react";
import type { FormEvent } from "react";
import { postJson, useApi } from "../api";
import type { Case, LearningRecord, NewRecordRequest } from "../types";
import { CaseProblem } from "./CaseProblem";
import { Loaded } from "./Loaded";

const CASE_ID = "review-today"; // v0.1의 사례는 하나다

interface Props {
  onSaved: (record: LearningRecord) => void; // 저장에 성공하면 서버가 돌려준 기록을 넘긴다 (홈으로 돌아가기)
  onCancel: () => void; // 저장하지 않고 홈으로
}

export function StudyView({ onSaved, onCancel }: Props) {
  const state = useApi<Case>(`/api/cases/${CASE_ID}`);
  return (
    <section>
      <h2>새로 공부하기</h2>
      <Loaded state={state}>{(item) => <StudyForm item={item} onSaved={onSaved} onCancel={onCancel} />}</Loaded>
    </section>
  );
}

// 사례를 받은 뒤의 입력 양식. 입력값은 모두 이 컴포넌트의 useState에 담아 두었다가 저장할 때 한 번에 보낸다
function StudyForm({ item, onSaved, onCancel }: { item: Case } & Props) {
  const [topic, setTopic] = useState(item.title); // 주제: 사례 제목으로 미리 채운다 (고쳐도 된다)
  const [sourceNote, setSourceNote] = useState(`cases/${item.id}.json`);
  const [answers, setAnswers] = useState<string[]>(item.problem.questions.map(() => "")); // 질문마다 내 설명
  const [feedbacks, setFeedbacks] = useState<string[]>(item.problem.questions.map(() => "")); // 질문마다 받은 피드백
  const [openedHelps, setOpenedHelps] = useState<string[]>([]); // 연 도움 id를 연 순서대로 (0007 1항)
  const [task, setTask] = useState("");
  const [expected, setExpected] = useState("");
  const [result, setResult] = useState<"pass" | "fail" | "">(""); // 아직 고르지 않음 = ""
  const [note, setNote] = useState("");
  const [openQuestions, setOpenQuestions] = useState(""); // 한 줄에 하나
  const [error, setError] = useState(""); // 저장 실패 문구 (서버 detail 그대로)
  const [saving, setSaving] = useState(false); // 저장 중에는 버튼을 막아 두 번 저장되지 않게 한다

  // 목록의 index번째 값만 바꾼 새 목록을 만든다 (React state는 직접 고치지 않고 새 값으로 바꾼다)
  const replaceAt = (list: string[], index: number, value: string) => list.map((old, i) => (i === index ? value : old));

  async function handleSubmit(event: FormEvent) {
    event.preventDefault(); // 브라우저가 페이지를 새로 고치는 기본 동작을 막는다
    if (result === "") {
      setError("⑤ 직접 실행한 결과(pass 또는 fail)를 골라 주세요.");
      return;
    }
    const body: NewRecordRequest = {
      topic,
      source_note: sourceNote,
      case: { id: item.id, version: item.version },
      questions: item.problem.questions.map((q, i) => ({
        question: q.question,
        answer: answers[i],
        feedback: feedbacks[i],
        written_by: q.written_by.length ? q.written_by : null, // 사례에 적힌 질문 작성자를 그대로 옮긴다 (빈 목록은 서버가 거부)
      })),
      opened_helps: openedHelps,
      exercise: { task, expected, result, note },
      open_questions: openQuestions
        .split("\n")
        .map((line) => line.trim())
        .filter((line) => line !== ""), // 빈 줄은 버린다
    };
    setSaving(true);
    setError("");
    try {
      const saved = await postJson<LearningRecord>("/api/records", body);
      onSaved(saved);
    } catch (e) {
      setError((e as Error).message); // 400·404·422·500 모두 서버 문구를 그대로 보여 준다
      setSaving(false);
    }
  }

  return (
    <form className="study" onSubmit={handleSubmit}>
      <h3 className="step">① 사례 보기</h3>
      <article className="case">
        <CaseProblem item={item} />
      </article>
      <label>
        주제
        <input value={topic} onChange={(e) => setTopic(e.target.value)} required />
      </label>
      <label>
        참고 자료 메모
        <input value={sourceNote} onChange={(e) => setSourceNote(e.target.value)} />
      </label>

      <h3 className="step">②③ 질문에 내 말로 답하기</h3>
      {item.problem.questions.map((q, i) => (
        <fieldset key={q.question}>
          <legend>
            질문 {i + 1}. {q.question}
          </legend>
          <label>
            내 설명 (AI 없이 내 말로)
            <textarea value={answers[i]} onChange={(e) => setAnswers(replaceAt(answers, i, e.target.value))} rows={3} />
          </label>
          <label>
            받은 피드백 (도움을 보고 고친 점 등, 비워도 됨)
            <textarea
              value={feedbacks[i]}
              onChange={(e) => setFeedbacks(replaceAt(feedbacks, i, e.target.value))}
              rows={2}
            />
          </label>
        </fieldset>
      ))}

      <h3 className="step">④ 막힌 곳에 맞는 도움 (골라서 열기)</h3>
      <p className="muted">연 도움은 연 순서대로 기록에 남습니다. 열지 않으면 비어 있습니다.</p>
      <ul className="helps">
        {item.helps.map((help) => {
          const isOpen = openedHelps.includes(help.id);
          return (
            <li key={help.id}>
              <button
                type="button"
                className="small"
                disabled={isOpen} // 한 번 연 도움은 열린 채로 둔다 (연 기록은 지울 수 없다)
                onClick={() => setOpenedHelps([...openedHelps, help.id])}
              >
                {help.kind === "criterion" ? "기준" : "문법"} 도움 열기: {help.id}
              </button>
              {isOpen && (
                <div className="help" data-testid={`help-${help.id}`}>
                  <p>{help.text}</p>
                  {help.example && <pre>{help.example}</pre>}
                  <p className="muted">→ {help.back_to_case}</p>
                  <p className="muted">
                    출처:{" "}
                    {help.source.url.startsWith("http") ? (
                      <a href={help.source.url} target="_blank" rel="noreferrer">
                        {help.source.title}
                      </a>
                    ) : (
                      help.source.title
                    )}
                  </p>
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {openedHelps.length > 0 && <p className="muted">연 순서: {openedHelps.join(" → ")}</p>}

      <h3 className="step">⑤ 조건 하나를 코드로 옮기고 직접 실행하기</h3>
      <label>
        과제
        <input value={task} onChange={(e) => setTask(e.target.value)} />
      </label>
      <label>
        통과 기준 (expected)
        <input value={expected} onChange={(e) => setExpected(e.target.value)} />
      </label>
      <fieldset className="choices">
        <legend>직접 실행한 결과 (expected와 같으면 pass)</legend>
        {(["pass", "fail"] as const).map((value) => (
          <label key={value}>
            <input type="radio" name="result" checked={result === value} onChange={() => setResult(value)} />
            {value}
          </label>
        ))}
      </fieldset>
      <label>
        풀이 메모
        <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} />
      </label>
      <label>
        아직 모르는 것 (한 줄에 하나, 비워도 됨)
        <textarea value={openQuestions} onChange={(e) => setOpenQuestions(e.target.value)} rows={2} />
      </label>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="primary" disabled={saving}>
          {saving ? "저장하는 중…" : "기록 저장하기"}
        </button>
        <button type="button" onClick={onCancel}>
          취소하고 홈으로
        </button>
      </div>
    </form>
  );
}
