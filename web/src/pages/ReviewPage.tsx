// 브라우저 방문 기록에 학습 내용을 남기지 않고 현재 계정의 목록에서 다시 찾는다.
import { useNavigate, useParams } from "react-router";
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
  const day = Number(dayText);

  if (!REVIEW_DAYS.includes(day)) {
    return (
      <p className="error" role="alert">
        복습 차수는 1·3·7 중 하나여야 합니다: {dayText}
      </p>
    );
  }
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
