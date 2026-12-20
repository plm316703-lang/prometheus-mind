// 첫 방문 화면(기록이 하나도 없을 때): 큰 PROMETHEUS 글자, 떠오르는 불씨, 한 줄 철학, "학습 시작하기"
// 불씨 애니메이션은 움직임 줄이기가 켜져 있으면 아예 그리지 않는다
import type { ReactNode } from "react";
import { Link } from "react-router";
import { FIRST_OPEN_UNIT } from "../content/course";
import { Flame } from "../design/Flame";
import { useReducedMotion } from "../design/theme";

// 불씨 하나하나의 가로 위치·크기·출발 시각 (무작위 대신 고정값: 화면이 매번 같게 보이고 테스트도 안정적이다)
const EMBERS = [
  { left: 18, size: 5, delay: 0 },
  { left: 32, size: 3, delay: 1.4 },
  { left: 47, size: 6, delay: 0.6 },
  { left: 58, size: 4, delay: 2.1 },
  { left: 71, size: 3, delay: 0.9 },
  { left: 83, size: 5, delay: 1.8 },
];

export function Hero({ notice }: { notice?: ReactNode }) {
  const reduced = useReducedMotion();
  return (
    <section className="hero" aria-labelledby="hero-title">
      {!reduced && (
        <div className="hero__embers" data-testid="embers" aria-hidden="true">
          {EMBERS.map((ember, i) => (
            <span
              key={i}
              style={{ left: `${ember.left}%`, width: ember.size, height: ember.size, animationDelay: `${ember.delay}s` }}
            />
          ))}
        </div>
      )}
      <div className="hero__mark">
        <Flame size={56} />
      </div>
      <h1 id="hero-title" className="hero__title">
        PROMETHEUS
      </h1>
      <p className="hero__line">AI와 함께 배우고, AI 없이도 해낼 수 있게.</p>
      <Link to={`/learn/${FIRST_OPEN_UNIT.lessonId}`} className="button primary large">
        학습 시작하기
      </Link>
      <p className="hero__sub">
        첫 단원: {FIRST_OPEN_UNIT.numbers} {FIRST_OPEN_UNIT.title} · 기록은 내 컴퓨터에만 저장됩니다
      </p>
      {notice}
    </section>
  );
}
