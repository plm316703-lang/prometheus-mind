// 성장 (/growth) — Codex 통합 시안(prometheus-six.html)의 "나의 성장" 구조 (AI 작성: Claude)
//   위: 지식 별자리 + 주제별 숫자(Atlas), 학습 활동·독립 수행 추이(Plots)
//   아래 탭(?tab=): 최근 기록(단원 시도·기록 목록) · 코드 변화(코드·개념 지도) · 실패 기록 · 남은 질문
// 데이터: 단원 시도(GET /api/attempts), 학습 기록(GET /api/records). 두 목록을 모두 확인한 뒤 통계를 그린다
import { Atlas, Failures, Plots, Questions, tabs } from "./Insights";
import { Link, useSearchParams } from "react-router";
import { ConceptMap } from "../lesson/Diagram";
import { useApi } from "../api";
import { Loaded } from "../components/Loaded";
import { RecordList } from "../components/RecordList";
import { localToday } from "../schedule";
import type { Attempt, LearningRecord } from "../types";
import { AttemptList, CodeChange, lessonTitle, newestFirst } from "./AttemptViews";
import "./pages.css";

export function GrowthPage() {
  const [params] = useSearchParams();
  const current = params.get("tab") ?? "";
  const tab = Object.hasOwn(tabs, current) ? current : "overview"; // 옛 주소(?tab=stars 등)는 첫 탭으로
  const records = useApi<LearningRecord[]>("/api/records");
  const attempts = useApi<Attempt[]>("/api/attempts");
  const attemptList = attempts.status === "ok" ? attempts.data : [];
  const recordList = records.status === "ok" ? records.data : [];
  const maps = newestFirst(attemptList).filter((a) => a.diagram_before || a.diagram_after);
  const today = localToday();
  return (
    <div className="pm-growth">
      {records.status === "ok" && attempts.status === "ok" && !recordList.length && !attemptList.length &&
        <p>첫 학습을 마치면 성장 기록이 나타납니다. <Link to="/learn/python">첫 단원 선택하기</Link></p>}
      <div className="pm-pair">
        <h1>나의 성장</h1>
        <span className="pm-meta">
          {+today.slice(5, 7)}월 {+today.slice(8)}일
        </span>
      </div>
      <p className="pm-lead">어떤 개념을 혼자서도 풀 수 있게 됐는지 확인해 보세요.</p>

      {records.status === "ok" && attempts.status === "ok" && (
        <>
          <Atlas attempts={attemptList} records={recordList} />
          <Plots attempts={attemptList} records={recordList} />
        </>
      )}

      <nav className="pm-lognav" aria-label="성장 보기">
        {Object.entries(tabs).map(([id, label]) => (
          <Link key={id} to={"?tab=" + id} aria-current={tab === id ? "page" : undefined}>
            {label}
          </Link>
        ))}
      </nav>

      <div className="pm-journal">
        {tab === "overview" && (
          <>
            <section aria-labelledby="attempts-title">
              <h2 id="attempts-title">단원 시도</h2>
              <Loaded state={attempts}>{(items) => <AttemptList attempts={items} />}</Loaded>
            </section>
            <RecordList state={records} />
          </>
        )}
        {tab === "code" && (
          <div className="placeholder-grid">
            <section aria-labelledby="diff-title">
              <h2 id="diff-title">처음 코드와 고친 코드</h2>
              {attemptList.length > 0 ? (
                <CodeChange attempt={newestFirst(attemptList)[0]} />
              ) : (
                <p className="muted">단원 시도를 저장하면 처음 실행한 코드와 마지막 코드를 나란히 보여 줍니다.</p>
              )}
            </section>
            <section aria-labelledby="diagram-title">
              <h2 id="diagram-title">개념 지도</h2>
              <Link to="/learn/variables">변수와 출력 → 가르치기 단계에서 그려 보기</Link>
              {maps.map((a, i) => (
                <details key={a.id} open={i === 0}>
                  <summary>{new Date(a.created_at).toLocaleString("ko-KR")} · {lessonTitle(a.lesson_id)}</summary>
                  <h3>처음 그림과 설명</h3>
                  {a.diagram_before && <ConceptMap graph={a.diagram_before} />}
                  <p>{a.explanation_before}</p>
                  {a.explanation_after && (
                    <>
                      <h3>고친 그림과 설명</h3>
                      {a.diagram_after && <ConceptMap graph={a.diagram_after} />}
                      <p>{a.explanation_after}</p>
                    </>
                  )}
                </details>
              ))}
            </section>
          </div>
        )}
        {tab === "failures" && <Loaded state={attempts}>{(items) => <Failures attempts={items} />}</Loaded>}
        {tab === "questions" && <Questions attempts={attemptList} records={recordList} />}
      </div>
    </div>
  );
}
