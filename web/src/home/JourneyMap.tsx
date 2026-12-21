// 홈의 "학습 여정" (Codex 통합 시안의 .journeymap 구조, AI 작성: Claude)
// - 왼쪽: 기록을 만든 날짜 순서대로 별을 왼쪽→오른쪽에 놓고 선으로 잇는다 (최근 MAX_STARS개)
// - 오른쪽: 고른 별(처음엔 가장 최근 기록)의 날짜·주제와, 그 기록에 남긴 질문 하나
// - 기록이 없으면 아무것도 지어내지 않고 안내만 보여 준다
import { useState } from "react";
import { Link } from "react-router";
import { dateOnly } from "../schedule";
import type { LearningRecord } from "../types";

const MAX_STARS = 6;
// 별의 높이(%): 시안처럼 오르내리는 선이 되도록 미리 정한 값을 차례로 쓴다 (매번 같은 모양)
const HEIGHTS = [56, 30, 62, 26, 48, 54];

// "2026-12-17T..." → "12.17"
export const shortDate = (iso: string) => dateOnly(iso).slice(5).replace("-", ".");

// 긴 주제는 별 아래에 다 쓰면 겹치므로 줄인다 (전체는 오른쪽 글과 title로 보인다)
const shorten = (text: string) => (text.length > 10 ? `${text.slice(0, 9)}…` : text);

export function JourneyMap({ records }: { records: LearningRecord[] }) {
  const stars = [...records]
    .filter((r) => r.topic.trim())
    .sort((a, b) => a.created_at.localeCompare(b.created_at))
    .slice(-MAX_STARS)
    .map((record, i, all) => ({
      record,
      // 별이 하나면 가운데, 여럿이면 12%~88%에 고르게
      x: all.length === 1 ? 50 : 12 + (76 * i) / (all.length - 1),
      y: HEIGHTS[i % HEIGHTS.length],
    }));
  const [chosen, choose] = useState(stars.length - 1); // 처음엔 가장 최근 기록

  if (stars.length === 0)
    return <p className="muted">기록을 저장하면 배운 주제가 여기 별자리처럼 이어집니다.</p>;

  const picked = stars[Math.min(chosen, stars.length - 1)].record;
  const question = (picked.open_questions ?? []).find((q) => q.trim());
  // 선: 앞쪽 흐린 꼬리 → 별들 → 뒤쪽 흐린 꼬리 (viewBox 0~100, 별 위치와 같은 좌표)
  const points = stars.map((s) => `${s.x} ${s.y}`).join(" L");
  return (
    <div className="pm-journey">
      <div className="pm-track" role="group" aria-label="학습 기록 별자리">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <path d={`M0 ${stars[0].y + 10} L${points} L100 ${stars[stars.length - 1].y - 22}`} />
          <path className="pm-lit" d={`M${points}`} />
        </svg>
        {stars.map(({ record, x, y }, i) => (
          <button
            key={record.id}
            type="button"
            data-testid="star"
            style={{ left: `${x}%`, top: `${y}%` }}
            aria-pressed={record === picked}
            aria-label={record.topic}
            title={record.topic}
            onClick={() => choose(i)}
            // 별 이름을 위·아래 번갈아 두어 이웃 별 이름과 겹치지 않게
            className={i % 2 ? "up" : undefined}
          >
            <i />
            <span>
              {shorten(record.topic)}
              <small>{shortDate(record.created_at)}</small>
            </span>
          </button>
        ))}
      </div>
      <div className="pm-thread" aria-live="polite">
        <small>
          {shortDate(picked.created_at)}　·　{picked.topic}
        </small>
        <h3>{question ?? `복습 ${picked.reviews.length}건을 했어요.`}</h3>
        {question ? (
          <Link to="/growth?tab=questions">남은 질문 열기　↗</Link>
        ) : (
          <Link to="/growth">기록 보기　↗</Link>
        )}
      </div>
    </div>
  );
}
