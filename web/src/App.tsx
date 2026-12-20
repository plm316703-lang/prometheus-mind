// 홈 화면 (M5의 첫 화면): 오늘의 복습 → 기록 목록 → 첫 사례
// 다음 화면(새로 공부하기, 복습하기)은 아직 없다. 생기면 여기서 어떤 화면을 보여 줄지 고른다
import { CaseView } from "./components/CaseView";
import { RecordList } from "./components/RecordList";
import { ReviewList } from "./components/ReviewList";

export function App() {
  return (
    <main>
      <header>
        <h1>PROMETHEUS</h1>
        <p className="muted">AI와 함께 풀었다면, AI 없이도 다시 풀 수 있을까?</p>
      </header>
      <ReviewList />
      <RecordList />
      <CaseView />
    </main>
  );
}
