// "기록 목록": 저장된 학습 기록 전체 (GET /api/records)
// 목록에는 주제·날짜·사례·복습 횟수만 보여 준다. 설명·피드백은 그리지 않는다
import { useApi } from "../api";
import type { LearningRecord } from "../types";
import { dateOnly } from "../schedule";
import { Loaded } from "./Loaded";

interface Props {
  highlightId?: string; // 방금 저장한 기록의 id. 그 줄에 "새 기록" 표시를 붙인다
}

export function RecordList({ highlightId }: Props) {
  const state = useApi<LearningRecord[]>("/api/records");
  return (
    <section>
      <h2>기록 목록</h2>
      <Loaded
        state={state}
        isEmpty={(records) => records.length === 0}
        empty="아직 저장한 기록이 없습니다. 아래 사례로 첫 학습을 시작할 수 있습니다."
      >
        {(records) => (
          <ul className="list">
            {records.map((record) => (
              <li key={record.id}>
                <strong>{record.topic}</strong>
                {record.id === highlightId && <span className="tag new">새 기록</span>}
                <span className="muted">
                  {dateOnly(record.created_at)}
                  {record.case ? ` · 사례 ${record.case.id} v${record.case.version}` : ""}
                  {` · 복습 ${record.reviews.length}건`}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Loaded>
    </section>
  );
}
