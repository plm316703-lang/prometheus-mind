// 성장 (/growth): 단원 시도(GET /api/attempts)와 학습 기록(기존 RecordList), 코드 변화, 개념 지도
import { Insights, tabs } from "./Insights";
import { Link, useSearchParams } from "react-router";
import { ConceptMap } from "../lesson/Diagram";
import { useApi } from "../api";
import { Loaded } from "../components/Loaded";
import { RecordList } from "../components/RecordList";
import type { Attempt, LearningRecord } from "../types";
import { AttemptList, CodeChange, lessonTitle, newestFirst } from "./AttemptViews";
import "./pages.css";

export function GrowthPage() {
  const [params] = useSearchParams();
  const current = params.get("tab") ?? "";
  const tab = Object.hasOwn(tabs,current) ? current : "overview";
  const records = useApi<LearningRecord[]>("/api/records");
  const attempts = useApi<Attempt[]>("/api/attempts");
  const maps = attempts.status === "ok" ? newestFirst(attempts.data).filter(a => a.diagram_before || a.diagram_after) : [];
  return (
    <div>
      <h1 className="page-title">성장</h1>
      <p className="muted">이 서버의 모든 학습 기록을 기준으로 합니다.</p>
      <nav className="filters" aria-label="성장 보기">
        {Object.entries(tabs).map(([id,label]) => <Link key={id} to={"?tab="+id} aria-current={tab === id ? "page" : undefined}>{label}</Link>)}
      </nav>
      <Loaded state={records}>{items => <Loaded state={attempts}>{data =>
        <Insights tab={tab} attempts={data} records={items} />
      }</Loaded>}</Loaded>
      {tab === "overview" && <>
      <section aria-labelledby="attempts-title">
        <h2 id="attempts-title">단원 시도</h2>
        <Loaded state={attempts}>{(items) => <AttemptList attempts={items} />}</Loaded>
      </section>
      <RecordList state={records} />
      <div className="placeholder-grid">
        <section aria-labelledby="diff-title" className={attempts.status === "ok" && attempts.data.length ? "" : "placeholder"}>
          <h2 id="diff-title">코드 변화</h2>
          {attempts.status === "ok" && attempts.data.length > 0 ? (
            <CodeChange attempt={newestFirst(attempts.data)[0]} />
          ) : (
            <p className="muted">단원 시도를 저장하면 처음 실행한 코드와 마지막 코드를 나란히 보여 줍니다.</p>
          )}
        </section>
        <section aria-labelledby="diagram-title">
          <h2 id="diagram-title">개념 지도</h2>
          <Link to="/learn/variables">변수와 출력 → 가르치기 단계에서 그려 보기</Link>
          {maps.map((a,i) => (
            <details key={a.id} open={i === 0}>
              <summary>{new Date(a.created_at).toLocaleString("ko-KR")} · {lessonTitle(a.lesson_id)}</summary>
              <h3>처음 그림과 설명</h3>
              {a.diagram_before && <ConceptMap graph={a.diagram_before} />}
              <p>{a.explanation_before}</p>
              {a.explanation_after && <>
                <h3>고친 그림과 설명</h3>
                {a.diagram_after && <ConceptMap graph={a.diagram_after} />}
                <p>{a.explanation_after}</p>
              </>}
            </details>
          ))}
        </section>
      </div>
      </>}
    </div>
  );
}
