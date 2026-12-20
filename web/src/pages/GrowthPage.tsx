// 성장 (/growth): 단원 시도(GET /api/attempts)와 학습 기록(기존 RecordList), 코드 변화, 준비 중인 개념 지도
// 아직 기능이 없는 자리는 "준비 중"이라고 분명히 적는다 (지어낸 그림을 보여 주지 않는다)
import { useApi } from "../api";
import { Loaded } from "../components/Loaded";
import { RecordList } from "../components/RecordList";
import type { Attempt } from "../types";
import { AttemptList, CodeChange, newestFirst } from "./AttemptViews";
import "./pages.css";

export function GrowthPage() {
  const attempts = useApi<Attempt[]>("/api/attempts");
  return (
    <div>
      <h1 className="page-title">성장</h1>
      <p className="page-lead">내가 남긴 기록과, 시간이 지나며 달라진 점을 모아 봅니다.</p>
      <section aria-labelledby="attempts-title">
        <h2 id="attempts-title">단원 시도</h2>
        <Loaded state={attempts}>{(items) => <AttemptList attempts={items} />}</Loaded>
      </section>
      <RecordList />
      <div className="placeholder-grid">
        <section aria-labelledby="diff-title" className={attempts.status === "ok" && attempts.data.length ? "" : "placeholder"}>
          <h2 id="diff-title">코드 변화</h2>
          {attempts.status === "ok" && attempts.data.length > 0 ? (
            <CodeChange attempt={newestFirst(attempts.data)[0]} />
          ) : (
            <p className="muted">단원 시도를 저장하면 처음 실행한 코드와 마지막 코드를 나란히 보여 줍니다.</p>
          )}
        </section>
        <section className="placeholder" aria-labelledby="diagram-title">
          <h2 id="diagram-title">개념 지도</h2>
          <p className="muted">배운 개념 사이의 관계를 그림으로 보여 줍니다. 준비 중입니다.</p>
        </section>
      </div>
    </div>
  );
}
