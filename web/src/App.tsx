// 화면 전환: 주소(라우터) 대신 "지금 어떤 화면인지"를 useState 하나로 기억한다 (화면이 3개뿐이라 충분하다)
//   home   : 오늘의 복습 → 기록 목록 → 첫 사례
//   study  : 새로 공부하기 (학습 순환 ①~⑤ → POST /api/records)
//   review : 복습하기 (⑥ → POST /api/records/{id}/reviews)
// 홈으로 돌아올 때마다 홈 컴포넌트가 새로 그려지면서 목록을 다시 불러온다 (방금 저장한 기록이 바로 보인다)
import { useState } from "react";
import { CaseView } from "./components/CaseView";
import { RecordList } from "./components/RecordList";
import { ReviewList } from "./components/ReviewList";
import { ReviewView } from "./components/ReviewView";
import { StudyView } from "./components/StudyView";
import type { LearningRecord } from "./types";

type View =
  | { name: "home"; saved?: LearningRecord } // saved: 방금 저장한 기록 (안내 문구와 "새 기록" 표시용)
  | { name: "study" }
  | { name: "review"; record: LearningRecord; day: number };

export function App() {
  const [view, setView] = useState<View>({ name: "home" });
  const goHome = () => setView({ name: "home" });

  return (
    <main>
      <header>
        <h1>PROMETHEUS</h1>
        <p className="muted">AI와 함께 풀었다면, AI 없이도 다시 풀 수 있을까?</p>
      </header>
      {view.name === "home" && (
        <>
          {view.saved && (
            <p className="done" role="status">
              기록을 저장했습니다: <strong>{view.saved.topic}</strong>. 1·3·7일 뒤 오늘의 복습에 나타납니다.
            </p>
          )}
          <ReviewList onStart={(record, day) => setView({ name: "review", record, day })} />
          <RecordList highlightId={view.saved?.id} />
          <CaseView onStudy={() => setView({ name: "study" })} />
        </>
      )}
      {view.name === "study" && (
        <StudyView onSaved={(record) => setView({ name: "home", saved: record })} onCancel={goHome} />
      )}
      {view.name === "review" && <ReviewView record={view.record} day={view.day} onHome={goHome} />}
    </main>
  );
}
