// 단원 화면 (/learn/:unitId)
// 큰 그림: 책처럼 가운데 읽기 단에 한 단계씩 보여 준다
//   ① 배우기 → ② 예측하기 → ③ 직접 작성·실행 → ④ 가르치기(AI 학생) → ⑤ 설명 수정 → ⑥ 독립 수행 → 마무리(저장)
// - 튜터 패널은 ①~⑤에서 열고 닫을 수 있다. ⑥ 독립 수행에서는 튜터·힌트를 모두 숨기고, 기다리던 요청도 끊는다
// - 학습 상태(코드·실패·설명·연 힌트·받은 답)는 이 컴포넌트가 모아 두었다가 마무리에서 한 번에 저장한다
import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router";
import { PYTHON_COURSE } from "../content/course";
import { Flame } from "../design/Flame";
import { useServices } from "../services";
import { DEFAULT_RUN_OPTIONS } from "../services/codeRunner";
import { isPythonError } from "../content/errors";
import type { CodeRunner, RunResult } from "../services/codeRunner";
import type { AttemptRequest, Lesson, TutorResponse } from "../types";
import { buildAttempt, failureSummary } from "./attempt";
import type { LessonProgress } from "./attempt";
import { SourceBadge } from "./Chat";
import { CodeWorkspace } from "./CodeWorkspace";
import { outputMatches } from "./compare";
import { ConceptMap, emptyDiagram } from "./Diagram";
import type { Diagram } from "../types";
import { InlineCode } from "./InlineCode";
import { StudentPanel } from "./StudentPanel";
import { TutorPanel } from "./TutorPanel";
import "./lesson.css";

export const STEPS = [
  { key: "learn", label: "배우기" },
  { key: "predict", label: "예측하기" },
  { key: "practice", label: "직접 작성·실행" },
  { key: "teach", label: "가르치기" },
  { key: "revise", label: "설명 수정" },
  { key: "independent", label: "독립 수행" },
] as const;
type StepKey = (typeof STEPS)[number]["key"] | "done";

type LoadState = { status: "loading" } | { status: "missing" } | { status: "error"; message: string } | { status: "ok"; lesson: Lesson };

export function LessonPage() {
  const { unitId = "" } = useParams();
  const { getLesson } = useServices();
  // 목차에서 열린 단원만 서버에 묻는다. 잠긴 단원·없는 단원은 요청하지 않고 안내만 한다
  const isOpen = PYTHON_COURSE.some((unit) => unit.lessonId === unitId);
  const [state, setState] = useState<LoadState>(isOpen ? { status: "loading" } : { status: "missing" });

  useEffect(() => {
    if (!isOpen) {
      setState({ status: "missing" });
      return;
    }
    let cancelled = false; // 응답 전에 다른 단원으로 옮기면 늦은 응답을 버린다
    setState({ status: "loading" });
    getLesson(unitId)
      .then((lesson) => !cancelled && setState({ status: "ok", lesson }))
      .catch((error: Error) => !cancelled && setState({ status: "error", message: error.message }));
    return () => {
      cancelled = true;
    };
  }, [unitId, isOpen, getLesson]);

  if (state.status === "loading") return <p className="muted">불러오는 중…</p>;
  if (state.status === "error")
    return (
      <p className="error" role="alert">
        {state.message}
      </p>
    );
  if (state.status === "missing") {
    return (
      <div className="reading">
        <h1 className="page-title">준비 중이거나 없는 단원입니다</h1>
        <Link to="/learn">과정 목록으로</Link>
      </div>
    );
  }
  return <Lesson key={state.lesson.id} lesson={state.lesson} />;
}

function Lesson({ lesson }: { lesson: Lesson }) {
  const { runner, tutor, findPassages, saveAttempt } = useServices();
  const [step, setStep] = useState<StepKey>("learn");
  const [graph, setGraph] = useState(emptyDiagram);
  const [studentReply, setStudentReply] = useState<TutorResponse>();
  const [tutorOpen, setTutorOpen] = useState(false);
  const [hintsShown, setHintsShown] = useState(0); // 지금까지 연 사전 작성 힌트 수
  const [lastError, setLastError] = useState<string>(); // 방금 실행에서 난 오류 (튜터에게 알려 준다. 기록에는 따로 남기지 않는다)
  const hintsShownRef = useRef(0); // 튜터 fallback이 연속으로 불릴 때도 정확히 다음 힌트를 주기 위해
  const [progress, setProgress] = useState<LessonProgress>({
    firstCode: null,
    code: lesson.starter_code,
    failures: [],
    output: "",
    explanationBefore: "",
    explanationAfter: "",
    helps: [],
    aiSources: [],
    independentCode: "",
    independentOutput: "",
    independentResult: "untried",
    openQuestions: "",
  });
  const update = (patch: Partial<LessonProgress>) => setProgress((p) => ({ ...p, ...patch }));
  // ① 배우기를 읽는 동안 Python을 미리 켜 둔다 → ② 예측하기·③ 실습에서 바로 실행된다 (결정 0020)
  useEffect(() => { runner?.preload?.(); }, [runner]);

  const independent = step === "independent";
  const stepIndex = STEPS.findIndex((s) => s.key === step);

  // 독립 수행에 들어가면 튜터를 닫는다 (패널이 사라지며 기다리던 요청도 끊긴다)
  useEffect(() => {
    if (independent) setTutorOpen(false);
  }, [independent]);

  // 다음 사전 작성 힌트를 열고 그 글을 돌려준다. 다 열었으면 안내 문장을 돌려준다
  const nextHint = useCallback(() => {
    const index = hintsShownRef.current;
    if (index >= lesson.hints.length) return "미리 써 둔 힌트를 모두 열었습니다. 힌트를 다시 읽고 한 줄씩 실행해 보세요.";
    hintsShownRef.current = index + 1;
    setHintsShown(index + 1);
    setProgress((p) => ({ ...p, helps: [...p.helps, `hint:${index + 1}`] }));
    return lesson.hints[index];
  }, [lesson.hints]);

  const addSource = useCallback((response: TutorResponse) => {
    setProgress((p) => ({ ...p, aiSources: [...p.aiSources, response] }));
  }, []);

  const go = (key: StepKey) => {
    setStep(key);
    window.scrollTo?.({ top: 0 });
  };

  return (
    <div className={`lesson ${tutorOpen ? "lesson--with-panel" : ""}`}>
      <div className="lesson__column">
        <nav className="lesson__crumbs" aria-label="위치">
          <Link to="/learn/python">Python 기초</Link> <span aria-hidden="true">/</span> {lesson.title}
        </nav>
        <ol className="stepper" aria-label="단계">
          {STEPS.map((s, i) => (
            <li key={s.key}>
              <button
                type="button"
                className={`stepper__item ${i < stepIndex || step === "done" ? "stepper__item--past" : ""}`}
                aria-current={s.key === step ? "step" : undefined}
                onClick={() => go(s.key)}
              >
                <span className="stepper__dot" aria-hidden="true">
                  {i + 1}
                </span>
                <span className="stepper__label">{s.label}</span>
              </button>
            </li>
          ))}
        </ol>

        {!independent && step !== "done" && (
          <div className="lesson__tools">
            <button type="button" className="ghost" onClick={() => setTutorOpen((open) => !open)} aria-expanded={tutorOpen}>
              {tutorOpen ? "튜터 닫기" : "튜터에게 묻기"}
            </button>
          </div>
        )}

        <article data-step={step} className="lesson__page" key={step}>
          {step === "learn" && <LearnStep lesson={lesson} />}
          {step === "predict" && <PredictStep lesson={lesson} runner={runner} />}
          {step === "practice" && (
            <>
              <StepTitle index={3} title="직접 작성·실행" />
              <div className="bench">
              <div><p>{lesson.task}</p>
              <ExpectedBlock text={lesson.expected_output} />
                <HintList hints={lesson.hints} shown={hintsShown} onOpen={nextHint} />
              </div>
              <CodeWorkspace
                runner={runner}
                code={progress.code}
                onCodeChange={(code) => update({ code })}
                initialCode={lesson.starter_code}
                expected={lesson.expected_output}
                editorLabel="연습 코드 편집기"
                inputs={lesson.inputs}
                onResult={(result, passed) => {
                  // 다시 실행해서 오류가 사라지면 지난 오류도 지운다
                  setLastError(result.error && isPythonError(result.error.type) ? failureSummary(result).slice(0, 1000) : undefined);
                  setProgress((p) => ({
                    ...p,
                    firstCode: p.firstCode ?? p.code, // 처음 실행한 코드 (실패해도 남긴다)
                    output: result.stdout,
                    failures: passed ? p.failures : [...p.failures, failureSummary(result)],
                  }));
                }}
              />
              </div>
            </>
          )}
          {step === "teach" && (
            <>
              <StepTitle index={4} title="가르치기" />
              <p>이번에는 내가 선생님입니다. AI 학생이 헷갈려 하는 점을 내 말로 설명해 주세요.</p>
              <div className="bench teach">
              <ConceptMap graph={graph} onChange={setGraph} />
              <StudentPanel
                graph={graph}
                client={tutor}
                lessonId={lesson.id}
                studentQuestion={lesson.student_question}
                onExplain={(text) => {
                  setStudentReply(undefined);
                  const picture = graph.nodes.length ? graph : undefined;
                  if (!progress.explanationBefore) update({ explanationBefore: text, diagramBefore: picture });
                  else update({ explanationAfter: text, diagramAfter: picture ?? (progress.diagramBefore ? graph : undefined) });
                }}
                onResponse={response => { setStudentReply(response); addSource(response); }}
              />
              </div>
            </>
          )}
          {step === "revise" && (
            <ReviseStep
              before={progress.explanationBefore}
              after={progress.explanationAfter}
              graph={graph}
              setGraph={setGraph}
              reply={studentReply}
              onSave={(explanationAfter) => update({
                explanationAfter, diagramAfter: graph.nodes.length || progress.diagramBefore ? graph : undefined,
              })}
              onGoTeach={() => go("teach")}
            />
          )}
          {step === "independent" && (
            <>
              <StepTitle index={6} title="독립 수행" />
              <div className="bench">
              <div><p className="independent-banner" role="note">
                튜터와 힌트를 숨겼습니다. 지금까지 배운 것만으로 혼자 풀어 보세요.
              </p>
              <p>{lesson.independent_task}</p>
              <ExpectedBlock text={lesson.independent_expected_output} /></div>
              <CodeWorkspace
                runner={runner}
                code={progress.independentCode}
                onCodeChange={(independentCode) => update({ independentCode })}
                initialCode=""
                expected={lesson.independent_expected_output}
                editorLabel="독립 수행 코드 편집기"
                inputs={lesson.inputs}
                onResult={(result, passed) =>
                  update({ independentOutput: result.stdout, independentResult: passed ? "pass" : "fail" })
                }
              />
              </div>
            </>
          )}
          {step === "done" && (
            <Summary
              lesson={lesson}
              progress={progress}
              onOpenQuestions={(openQuestions) => update({ openQuestions })}
              save={saveAttempt}
            />
          )}
        </article>

        {step !== "done" && (
          <div className="lesson__nav">
            <button type="button" onClick={() => go(STEPS[stepIndex - 1].key)} disabled={stepIndex === 0}>
              ← 이전
            </button>
            {stepIndex < STEPS.length - 1 ? (
              <button type="button" className="primary" onClick={() => go(STEPS[stepIndex + 1].key)}>
                다음: {STEPS[stepIndex + 1].label} →
              </button>
            ) : (
              <button type="button" className="primary" onClick={() => go("done")}>
                마치기
              </button>
            )}
          </div>
        )}
      </div>

      {tutorOpen && !independent && step !== "done" && (
        <TutorPanel client={tutor} findPassages={findPassages} lessonId={lesson.id} code={progress.code} error={lastError} nextHint={nextHint} onClose={() => setTutorOpen(false)} onResponse={addSource} />
      )}
    </div>
  );
}

// ---- 단계별 조각 ----------------------------------------------------------------

function StepTitle({ index, title }: { index: number; title: string }) {
  return (
    <header className="lesson__head">
      <p className="eyebrow">단계 {index}</p>
      <h1>{title}</h1>
    </header>
  );
}

function ExpectedBlock({ text }: { text: string }) {
  return (
    <div className="expected">
      <h4 className="output__title">기대 출력</h4>
      <pre>{text}</pre>
    </div>
  );
}

function LearnStep({ lesson }: { lesson: Lesson }) {
  return (
    <>
      <StepTitle index={1} title={lesson.title} />
      <p className="lesson__goal">
        <strong>목표</strong> {lesson.goal}
      </p>
      {lesson.explanation.split("\n\n").map((paragraph, i) => (
        <p key={i}>
          <InlineCode text={paragraph} />
        </p>
      ))}
      <h3>예시</h3>
      <pre className="code-sample">{lesson.example}</pre>
      <p className="muted">다음 단계에서 이 코드가 무엇을 출력할지 먼저 예측해 봅니다.</p>
      <LessonSources lesson={lesson} />
    </>
  );
}

// 바탕 자료 표시 (결정 0020 6항): 참고한 오픈소스의 이름·라이선스·저작권과 무엇을 참고했는지
// MIT 라이선스는 "저작권 표시를 함께 남길 것"을 조건으로 쓰게 해 준다 → 학습자가 보는 화면에도 남긴다
// 직접 쓴 단원(sources가 빈 목록)은 아무것도 그리지 않는다
function LessonSources({ lesson }: { lesson: Lesson }) {
  if (lesson.sources.length === 0) return null;
  return (
    <footer className="lesson__sources" aria-label="바탕 자료">
      <strong>바탕 자료</strong>
      <ul>
        {lesson.sources.map((source) => (
          <li key={source.url}>
            <a href={source.url} target="_blank" rel="noreferrer">
              {source.name}
            </a>{" "}
            <span>
              {source.license} · {source.copyright}
            </span>
            <small>{source.used_for}</small>
          </li>
        ))}
      </ul>
    </footer>
  );
}

// 예측하기: 예시 코드의 출력을 먼저 적고, 실행해서 맞춰 본다
function PredictStep({ lesson, runner }: { lesson: Lesson; runner: CodeRunner | null }) {
  const [prediction, setPrediction] = useState("");
  const [result, setResult] = useState<RunResult | null>(null);
  const [running, setRunning] = useState(false);

  async function check() {
    if (!runner) return;
    setRunning(true);
    const next = await runner.run(lesson.example, { ...DEFAULT_RUN_OPTIONS, inputs: lesson.inputs });
    setRunning(false);
    setResult(next);
  }

  const matched = result !== null && !result.error && outputMatches(result.stdout, prediction.replace(/\n$/, ""));
  return (
    <>
      <StepTitle index={2} title="예측하기" />
      <p>아래 코드를 실행하면 화면에 무엇이 나올까요? 실행하기 전에 줄마다 적어 보세요.</p>
      <pre className="code-sample">{lesson.example}</pre>
      <label className="field">
        <span>내 예측</span>
        <textarea value={prediction} onChange={(e) => setPrediction(e.target.value)} placeholder="한 줄에 출력 한 줄씩" />
      </label>
      <div className="actions">
        <button type="button" className="primary" onClick={check} disabled={!runner || running || !prediction.trim()}>
          실행해서 확인
        </button>
        {!runner && <span className="muted">실행기가 연결되지 않아 지금은 확인할 수 없습니다.</span>}
      </div>
      {result && (
        <div className="output" aria-live="polite">
          <div className="output__columns">
            <div>
              <h4 className="output__title">내 예측</h4>
              <pre>{prediction}</pre>
            </div>
            <div>
              <h4 className="output__title">실제 출력</h4>
              <pre>{result.error ? `${result.error.type}: ${result.error.message}` : result.stdout}</pre>
            </div>
          </div>
          {matched ? (
            <p className="output__pass" role="status">
              <Flame size={22} animate label="성공" /> 예측이 맞았어요!
            </p>
          ) : (
            <p>다른 줄이 있다면, 어느 줄에서 생각이 달랐는지 배우기 단계의 설명과 비교해 보세요.</p>
          )}
        </div>
      )}
    </>
  );
}

// 사전 작성 힌트: 한 번에 하나씩 연다. 연 힌트는 시도 기록(helps)에 남는다
function HintList({ hints, shown, onOpen }: { hints: string[]; shown: number; onOpen: () => void }) {
  return (
    <section className="hints" aria-labelledby="hints-title">
      <h3 id="hints-title">힌트</h3>
      {shown === 0 && <p className="muted">막히면 힌트를 하나씩 열어 보세요. 연 힌트는 기록에 남습니다.</p>}
      <ol className="hints__list">
        {hints.slice(0, shown).map((hint, i) => (
          <li key={i} className="hints__item">
            <SourceBadge source="prepared" />
            <p>{hint}</p>
          </li>
        ))}
      </ol>
      {shown < hints.length && (
        <button type="button" onClick={onOpen}>
          힌트 {shown + 1} 열기 ({shown}/{hints.length})
        </button>
      )}
    </section>
  );
}

// 설명 수정: 처음 설명을 보면서 고친 설명을 쓴다. 두 판을 모두 이 화면 상태에 남긴다
function ReviseStep({
  graph, setGraph, reply,
  before,
  after,
  onSave,
  onGoTeach,
}: {
  graph: Diagram;
  setGraph: (value: Diagram) => void;
  reply?: TutorResponse;
  before: string;
  after: string;
  onSave: (text: string) => void;
  onGoTeach: () => void;
}) {
  const [draft, setDraft] = useState(after || before);
  const [savedAt, setSavedAt] = useState(0); // 저장할 때마다 바뀌어 체크 표시 애니메이션을 다시 시작한다

  if (!before) {
    return (
      <>
        <StepTitle index={5} title="설명 수정" />
        <p>먼저 가르치기 단계에서 AI 학생에게 설명을 보내 주세요.</p>
        <button type="button" onClick={onGoTeach}>
          가르치기로 가기
        </button>
      </>
    );
  }
  return (
    <>
      <StepTitle index={5} title="설명 수정" />
      <p>AI 학생의 되물음을 떠올리며, 처음 설명에서 부족했던 곳을 고쳐 보세요.</p>
      {reply && <p><SourceBadge source={reply.source === "hint" ? "prepared" : "local-ai"} /> {reply.text}</p>}
      <div className="versions">
        <div className="versions__item">
          <h4 className="output__title">처음 설명</h4>
          <p data-testid="explanation-before">{before}</p>
        </div>
        {after && (
          <div className="versions__item versions__item--after">
            <h4 className="output__title">고친 설명</h4>
            <p data-testid="explanation-after">{after.split(/(\s+)/).map((word,i) =>
              word.trim() && !before.split(/\s+/).includes(word) ? <mark key={i}>{word}</mark> : word
            )}</p>
          </div>
        )}
      <label className="field">
        <span>고친 설명</span>
        <textarea value={draft} onChange={(e) => setDraft(e.target.value)} />
      </label>
      </div>
      <ConceptMap graph={graph} onChange={setGraph} />
      <div className="actions">
        <button
          type="button"
          className="primary"
          disabled={!draft.trim()}
          onClick={() => {
            onSave(draft.trim());
            setSavedAt(Date.now());
          }}
        >
          {graph.nodes.length ? "고친 그림과 설명 담기" : "고친 설명 담기"}
        </button>
        {savedAt > 0 && (
          <span key={savedAt} className="saved-check" role="status">
            ✓ 담았습니다
          </span>
        )}
      </div>
    </>
  );
}

// 마무리: 이번 시도를 요약하고 저장한다. 같은 본문으로 다시 저장하면 같은 id를 쓴다 (중복 저장 방지, 계약)
function Summary({
  lesson,
  progress,
  onOpenQuestions,
  save,
}: {
  lesson: Lesson;
  progress: LessonProgress;
  onOpenQuestions: (text: string) => void;
  save: ((body: AttemptRequest) => Promise<unknown>) | null;
}) {
  const [status, setStatus] = useState<{ kind: "idle" | "saving" | "saved" } | { kind: "error"; message: string }>({ kind: "idle" });
  const lastSent = useRef<{ id: string; json: string } | null>(null);

  async function submit() {
    if (!save) return;
    const json = JSON.stringify(buildAttempt("", lesson, progress)); // id를 뺀 본문으로 "같은 본문인가" 비교
    const id = lastSent.current?.json === json ? lastSent.current.id : crypto.randomUUID();
    lastSent.current = { id, json };
    setStatus({ kind: "saving" });
    try {
      await save(buildAttempt(id, lesson, progress));
      setStatus({ kind: "saved" });
    } catch (error) {
      setStatus({ kind: "error", message: (error as Error).message });
    }
  }

  const resultLabel: Record<LessonProgress["independentResult"], ReactNode> = {
    pass: "통과 — 도움 없이 해냈습니다",
    fail: "아직 — 다음에 다시 도전해 보세요",
    untried: "시도하지 않음",
  };
  return (
    <>
      <StepTitle index={7} title="마무리" />
      {progress.independentResult === "pass" && (
        <p className="output__pass">
          <Flame size={28} animate label="성공" /> AI 없이도 해냈습니다.
        </p>
      )}
      <dl className="summary">
        <dt>독립 수행</dt>
        <dd>{resultLabel[progress.independentResult]}</dd>
        <dt>연 힌트</dt>
        <dd>{progress.helps.length}개</dd>
        {/* 튜터 답과 AI 학생 질문을 함께 센다. 사전 작성으로 바뀐 것(hint)은 AI 답이 아니므로 뺀다 (0018 5항) */}
        <dt>받은 AI 답 (튜터·AI 학생)</dt>
        <dd>{progress.aiSources.filter((answer) => answer.source !== "hint").length}개</dd>
        {/* ③ 직접 작성 단계의 실행만 센다. 독립 수행은 위의 결과로 따로 남는다 (0018 6항) */}
        <dt>직접 작성에서 통과하지 못한 실행</dt>
        <dd>{progress.failures.length}번</dd>
      </dl>
      <label className="field">
        <span>아직 풀리지 않은 질문 (한 줄에 하나)</span>
        <textarea value={progress.openQuestions} onChange={(e) => onOpenQuestions(e.target.value)} />
      </label>
      <div className="actions">
        <button type="button" className="primary" onClick={submit} disabled={!save || status.kind === "saving"}>
          {status.kind === "saving" ? "저장 중…" : "이번 시도 저장"}
        </button>
        {!save && <span className="muted">시도 저장 기능이 아직 연결되지 않았습니다.</span>}
        {status.kind === "saved" && (
          <span className="saved-check" role="status">
            ✓ 저장했습니다 · <Link to="/growth">성장에서 다시 보기</Link>
          </span>
        )}
      </div>
      {status.kind === "error" && (
        <p className="error" role="alert">
          {status.message}
        </p>
      )}
    </>
  );
}
