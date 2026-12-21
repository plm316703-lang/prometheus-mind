// 작은 2D 별자리 (정지된 SVG): 실제 기록에 있는 주제만 별로 그린다
// - 별 하나 = 기록의 주제(topic) 하나. 같은 주제로 여러 번 공부했으면 별이 조금 커진다
// - 선 = 같은 공개 사례(case.id)에서 나온 주제끼리 잇는다. 사례가 없는 기록은 선 없이 별만 둔다
// - 기록이 없으면 아무것도 지어내지 않고 빈 상태 안내만 보여 준다
import type { LearningRecord } from "../types";

interface Star {
  topic: string;
  count: number; // 이 주제로 저장한 기록 수
  caseIds: Set<string>;
  x: number;
  y: number;
}

const WIDTH = 320;
const HEIGHT = 200;

// 기록 → 별 목록 (처음 등장한 순서대로). 위치는 황금각 나선으로 정해서 겹치지 않고 매번 같게 그린다
export function buildStars(records: LearningRecord[]): Star[] {
  const byTopic = new Map<string, Star>();
  const sorted = [...records].sort((a, b) =>
    a.created_at.localeCompare(b.created_at),
  );
  for (const record of sorted) {
    const topic = record.topic.trim();
    if (!topic) continue; // 주제가 빈 기록은 별로 만들지 않는다
    const star = byTopic.get(topic) ?? {
      topic,
      count: 0,
      caseIds: new Set<string>(),
      x: 0,
      y: 0,
    };
    star.count += 1;
    if (record.case?.id) star.caseIds.add(record.case.id);
    byTopic.set(topic, star);
  }
  const stars = [...byTopic.values()];
  const golden = Math.PI * (3 - Math.sqrt(5)); // 약 137.5도
  stars.forEach((star, i) => {
    const radius =
      stars.length === 1 ? 0 : 0.25 + 0.7 * Math.sqrt((i + 0.5) / stars.length);
    star.x = WIDTH / 2 + Math.cos(i * golden) * radius * (WIDTH / 2 - 40);
    star.y = HEIGHT / 2 + Math.sin(i * golden) * radius * (HEIGHT / 2 - 28);
  });
  return stars;
}

// 같은 사례를 공유하는 별 쌍 = 선
function buildLinks(stars: Star[]): [Star, Star][] {
  const links: [Star, Star][] = [];
  for (let i = 0; i < stars.length; i++)
    for (let j = i + 1; j < stars.length; j++)
      if ([...stars[i].caseIds].some((id) => stars[j].caseIds.has(id)))
        links.push([stars[i], stars[j]]);
  return links;
}

// 긴 주제는 별 옆에 다 쓰면 겹치므로 줄여서 보여 준다 (전체는 마우스를 올리면 title로 보인다)
const shorten = (text: string) =>
  text.length > 12 ? `${text.slice(0, 11)}…` : text;

export function Constellation({
  records,
  selected,
  onSelect,
}: {
  records: LearningRecord[];
  selected?: string;
  onSelect?: (topic: string) => void;
}) {
  const stars = buildStars(records);
  if (stars.length === 0) {
    return (
      <p className="muted">
        기록을 저장하면 배운 주제가 여기 별자리처럼 이어집니다.
      </p>
    );
  }
  const links = buildLinks(stars);
  return (
    <figure className="constellation">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role={onSelect ? "group" : "img"}
        aria-label={`배운 주제 ${stars.length}개의 별자리`}
      >
        {links.map(([a, b]) => (
          <line
            key={`${a.topic}|${b.topic}`}
            x1={a.x}
            y1={a.y}
            x2={b.x}
            y2={b.y}
            className="constellation__link"
          />
        ))}
        {stars.map((star) => (
          <g
            key={star.topic}
            data-testid="star"
            className={selected === star.topic ? "chosen" : undefined}
            {...(onSelect
              ? {
                  role: "button",
                  tabIndex: 0,
                  "aria-label": star.topic,
                  "aria-pressed": star.topic === selected,
                  onClick: () => onSelect(star.topic),
                  onKeyDown: (e: React.KeyboardEvent) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelect(star.topic);
                    }
                  },
                }
              : {})}
          >
            <circle cx={star.x} cy={star.y} r="14" fill="transparent" />
            <title>{`${star.topic} · 기록 ${star.count}건`}</title>
            <circle
              cx={star.x}
              cy={star.y}
              r={2 + Math.min(star.count, 4) * 0.6}
              className="constellation__star"
            />
            <text
              x={star.x}
              y={star.y + 16}
              textAnchor="middle"
              className="constellation__label"
            >
              {shorten(star.topic)}
            </text>
          </g>
        ))}
      </svg>
      <figcaption className="muted">
        내 기록의 주제로만 그렸습니다. 같은 사례에서 나온 주제는 선으로
        잇습니다.
      </figcaption>
    </figure>
  );
}
