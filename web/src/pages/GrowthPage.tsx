// 성장 (/growth): 기록 전체 목록(기존 RecordList)과, 앞으로 붙일 "코드 변화"·"개념 지도" 자리
// 자리 표시는 아직 기능이 없다는 것을 분명히 적는다 (지어낸 그림을 보여 주지 않는다)
import { RecordList } from "../components/RecordList";
import "./pages.css";

export function GrowthPage() {
  return (
    <div>
      <h1 className="page-title">성장</h1>
      <p className="page-lead">내가 남긴 기록과, 시간이 지나며 달라진 점을 모아 봅니다.</p>
      <RecordList />
      <div className="placeholder-grid">
        <section className="placeholder" aria-labelledby="diff-title">
          <h2 id="diff-title">코드 변화</h2>
          <p className="muted">처음 쓴 코드와 다시 쓴 코드를 나란히 비교합니다. 준비 중입니다.</p>
        </section>
        <section className="placeholder" aria-labelledby="diagram-title">
          <h2 id="diagram-title">개념 지도</h2>
          <p className="muted">배운 개념 사이의 관계를 그림으로 보여 줍니다. 준비 중입니다.</p>
        </section>
      </div>
    </div>
  );
}
