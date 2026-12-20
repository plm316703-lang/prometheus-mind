// "오늘의 복습": 예정일이 오늘이거나 지났는데 아직 하지 않은 복습 (GET /api/reviews/today)
// 복습 화면 규칙(MVP 2장): 여기서는 주제와 차수만 보여 준다. 지난 설명·피드백·풀이 메모는 그리지 않는다
import { useApi } from "../api";
import type { DueReview } from "../types";
import { Loaded } from "./Loaded";

export function ReviewList() {
  const state = useApi<DueReview[]>("/api/reviews/today");
  return (
    <section>
      <h2>오늘의 복습</h2>
      <Loaded state={state} isEmpty={(items) => items.length === 0} empty="오늘 할 복습이 없습니다.">
        {(items) => (
          <ul className="list">
            {items.map(({ record, days }) => (
              <li key={record.id}>
                <strong>{record.topic}</strong>
                <span className="tags">
                  {days.map((day) => (
                    <span key={day} className="tag">
                      {day}일 차
                    </span>
                  ))}
                </span>
                {/* 다음 화면 자리: 여기에 "복습하기" 버튼이 들어간다 */}
              </li>
            ))}
          </ul>
        )}
      </Loaded>
    </section>
  );
}
