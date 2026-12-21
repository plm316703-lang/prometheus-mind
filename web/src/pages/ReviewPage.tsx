// 복습 화면 (/review/:recordId/:day): 기존 ReviewView를 그대로 쓴다
// 홈에서 넘어오면 기록을 주소 상태(location.state)로 받아 바로 그리고,
// 주소를 직접 열었거나 새로 고친 경우에는 기록 목록(GET /api/records)에서 id로 찾는다
import { useLocation, useNavigate, useParams } from "react-router";
import { useApi } from "../api";
import { Loaded } from "../components/Loaded";
import { ReviewView } from "../components/ReviewView";
import type { LearningRecord } from "../types";

import { ReviewDesk } from "./ReviewDesk";

// 복습 홈 (/review): Codex 통합 시안의 "오늘의 복습" 구조 (ReviewDesk.tsx)
export function ReviewHome() {
  return <ReviewDesk />;
}

const REVIEW_DAYS = [1, 3, 7]; // MVP 2장 복습 차수

export function ReviewPage() {
  const { recordId = "", day: dayText = "" } = useParams();
  const location = useLocation();
  const passed = (location.state as { record?: LearningRecord } | null)?.record;
  const day = Number(dayText);

  if (!REVIEW_DAYS.includes(day)) {
    return (
      <p className="error" role="alert">
        복습 차수는 1·3·7 중 하나여야 합니다: {dayText}
      </p>
    );
  }
  if (passed && passed.id === recordId)
    return <ReviewFor record={passed} day={day} />;
  return <ReviewById recordId={recordId} day={day} />;
}

function ReviewById({ recordId, day }: { recordId: string; day: number }) {
  const state = useApi<LearningRecord[]>("/api/records");
  return (
    <Loaded state={state}>
      {(records) => {
        const record = records.find((item) => item.id === recordId);
        return record ? (
          <ReviewFor record={record} day={day} />
        ) : (
          <p className="error" role="alert">
            기록을 찾을 수 없습니다: {recordId}
          </p>
        );
      }}
    </Loaded>
  );
}

function ReviewFor({ record, day }: { record: LearningRecord; day: number }) {
  const navigate = useNavigate();
  return (
    <div className="review-detail">
      <ReviewView
        key={record.id + "/" + day}
        record={record}
        day={day}
        onHome={() => navigate("/")}
      />
    </div>
  );
}
