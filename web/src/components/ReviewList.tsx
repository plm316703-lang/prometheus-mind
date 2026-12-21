// "오늘의 복습": 예정일이 오늘이거나 지났는데 아직 하지 않은 복습 (GET /api/reviews/today)
// 복습 화면 규칙(MVP 2장): 여기서는 주제와 차수만 보여 준다. 지난 설명·피드백·풀이 메모는 그리지 않는다
// 예정일이 이미 지난 차수에는 "밀림"을 붙인다 (MVP 2장 "복습 일정"의 예)
import { useApi } from "../api";
import { addDays, dueDate, isOverdue, localToday } from "../schedule";
import type { DueReview, LearningRecord } from "../types";
import { Loaded } from "./Loaded";

interface Props {
  calendar?: boolean;
  onStart: (record: LearningRecord, day: number) => void; // "복습하기"를 누르면 그 기록과 차수로 복습 화면을 연다
}

export function ReviewList({ onStart, calendar }: Props) {
  const state = useApi<DueReview[]>("/api/reviews/today");
  const today = localToday();
  return (
    <section className="due-panel">
      <h2>오늘의 복습</h2>
      {calendar && state.status === "ok" && (
        <div
          className="due-week"
          aria-label="최근 7일 중 아직 남은 복습의 예정일"
        >
          {Array.from({ length: 7 }, (_, i) => {
            const date = addDays(today, i - 6);
            const due = state.data.some(({ record, days }) =>
              days.some((day) => dueDate(record.created_at, day) === date),
            );
            return (
              <div key={date} aria-current={i === 6 ? "date" : undefined}>
                <small>{i === 6 ? "오늘" : date.slice(5, 7) + "월"}</small>
                {date.slice(8)}
                {due && <i aria-label="남은 복습 있음" role="img" />}
              </div>
            );
          })}
        </div>
      )}
      <Loaded
        state={state}
        isEmpty={(items) => items.length === 0}
        empty="오늘 할 복습이 없습니다."
      >
        {(items) => (
          <ul className="list">
            {items.map(({ record, days }) => (
              <li key={record.id}>
                <strong>{record.topic}</strong>
                <span className="tags">
                  {days.map((day) => (
                    <button
                      key={day}
                      type="button"
                      className="small"
                      title={`예정일 ${dueDate(record.created_at, day)}`}
                      onClick={() => onStart(record, day)}
                    >
                      {day}일 차 복습하기
                      {isOverdue(record.created_at, day, today) && (
                        <span className="tag late">밀림</span>
                      )}
                    </button>
                  ))}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Loaded>
    </section>
  );
}
