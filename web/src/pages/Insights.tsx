// 성장 화면의 위쪽 그림과 탭 내용 — Codex 통합 시안(prometheus-six.html)의 "나의 성장" 구조 (AI 작성: Claude)
//   Atlas: 지식 별자리(왼쪽) + 고른 주제의 숫자(오른쪽). 처음엔 "전체 주제"
//   Plots: 학습 활동(최근 12주 칸 달력) + 독립 수행 추이(최근 4주 막대)
//   Failures / Questions: 아래 탭 "실패 기록" · "남은 질문"의 내용
// 주제 = 단원 시도의 단원 이름 + 학습 기록의 주제. 지어낸 값 없이 내 기록으로만 그린다
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { addDays, dateOnly, localToday } from "../schedule";
import type { Attempt, LearningRecord } from "../types";
import { attemptOpenQuestions, lessonTitle, newestFirst } from "./AttemptViews";

// 아래 탭 (주소 ?tab=): 시안의 네 탭
export const tabs = { overview: "최근 기록", code: "코드 변화", failures: "실패 기록", questions: "남은 질문" };

type Props = { attempts: Attempt[]; records: LearningRecord[] };

// 별 위치(%): 시안의 여섯 자리를 먼저 쓰고, 더 많으면 황금각 나선으로 이어서 놓는다
const SPOTS = [[14, 53], [35, 28], [53, 50], [79, 29], [87, 64], [32, 72]];
function spot(i: number) {
  if (i < SPOTS.length) return SPOTS[i];
  const a = i * 2.39996;
  const r = 0.3 + 0.12 * Math.sqrt(i);
  return [50 + Math.cos(a) * r * 42, 50 + Math.sin(a) * r * 38];
}

type Topic = { name: string; attempts: Attempt[]; records: LearningRecord[] };

// 단원 시도와 학습 기록을 주제별로 묶는다 (처음 나온 순서)
function topicsOf(attempts: Attempt[], records: LearningRecord[]): Topic[] {
  const map = new Map<string, Topic>();
  const get = (name: string) => map.get(name) ?? map.set(name, { name, attempts: [], records: [] }).get(name)!;
  for (const a of [...attempts].sort((x, y) => x.created_at.localeCompare(y.created_at))) get(lessonTitle(a.lesson_id)).attempts.push(a);
  for (const r of [...records].sort((x, y) => x.created_at.localeCompare(y.created_at))) if (r.topic.trim()) get(r.topic.trim()).records.push(r);
  return [...map.values()];
}

// 숫자 두 개: 독립 수행 통과 / 시도, 복습 통과 / 시도(건너뜀 제외)
function measures(attempts: Attempt[], records: LearningRecord[]) {
  const tried = attempts.filter((a) => a.independent_result !== "untried");
  const reviews = records.flatMap((r) => r.reviews).filter((r) => r.result !== "skip");
  return {
    independent: `${tried.filter((a) => a.independent_result === "pass").length} / ${tried.length}`,
    review: `${reviews.filter((r) => r.result === "pass").length} / ${reviews.length}`,
  };
}

const shorten = (text: string) => (text.length > 9 ? `${text.slice(0, 8)}…` : text);

export function Atlas({ attempts, records }: Props) {
  const topics = topicsOf(attempts, records);
  const [chosen, choose] = useState<string | null>(null); // null = 전체 주제
  const picked = topics.find((t) => t.name === chosen);
  const m = picked ? measures(picked.attempts, picked.records) : measures(attempts, records);
  const points = topics.map((_, i) => spot(i));

  let desc = "별을 선택하면 주제별 기록이 열려요.";
  if (picked) {
    const last = [...picked.attempts, ...picked.records].map((x) => x.created_at).sort().at(-1);
    desc = [
      picked.attempts.length && `단원 시도 ${picked.attempts.length}번`,
      picked.records.length && `학습 기록 ${picked.records.length}건 · 복습 ${picked.records.flatMap((r) => r.reviews).length}건`,
      last && `마지막 ${dateOnly(last).slice(5).replace("-", ".")}`,
    ]
      .filter(Boolean)
      .join("　·　");
  }

  return (
    <div className="pm-atlas">
      <div className="pm-sky">
        <Starfield />
        <Twinkles />
        <h3>지식 별자리</h3>
        {topics.length > 1 && (
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            <path d={"M" + points.map(([x, y]) => `${x} ${y}`).join(" L")} />
          </svg>
        )}
        {topics.length === 0 && <p className="pm-sky__empty">기록을 저장하면 배운 주제가 여기 별자리처럼 이어집니다.</p>}
        {topics.map((t, i) => (
          <button
            key={t.name}
            type="button"
            style={{ left: `${points[i][0]}%`, top: `${points[i][1]}%` }}
            aria-pressed={t.name === chosen}
            aria-label={t.name}
            title={t.name}
            onClick={() => choose(t.name === chosen ? null : t.name)}
          >
            <i />
            <span>{shorten(t.name)}</span>
          </button>
        ))}
        <small className="pm-sky__hint">별을 선택하면 주제별 기록이 열려요.</small>
      </div>
      <div className="pm-readout" aria-live="polite">
        <div className="pm-kicker">{picked ? "주제별 기록" : `기록한 주제 ${topics.length}개`}</div>
        <h2>{picked ? picked.name : "전체 주제"}</h2>
        <p className="pm-desc">{desc}</p>
        <div className="pm-measures">
          <section>독립 수행 통과<strong>{m.independent}</strong></section>
          <section>복습 통과<strong>{m.review}</strong></section>
        </div>
        <div className="pm-readout__actions">
          <Link className="pm-pill" to="?tab=code">
            코드 변화 보기　↘
          </Link>
          {picked && (
            <button type="button" className="pm-link" onClick={() => choose(null)}>
              전체 보기
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

// 배경 별빛: 매번 같은 자리에 그리도록 씨앗(seed)을 고정한 난수로 한 번만 그린다
function Starfield() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const g = ref.current?.getContext("2d");
    if (!g) return; // 테스트 환경(jsdom)에는 canvas가 없다
    let seed = 38;
    const random = () => ((seed = (Math.imul(1664525, seed) + 1013904223) >>> 0) / 4294967296);
    for (let i = 0; i < 2300; i++) {
      const x = random() * 1024, y = random() * 630, r = random() ** 6 * 1.85 + 0.25;
      g.fillStyle = `rgba(203,228,255,${0.12 + random() * 0.68})`;
      g.beginPath();
      g.arc(x, y, r, 0, Math.PI * 2);
      g.fill();
    }
  }, []);
  return <canvas ref={ref} width="1024" height="630" aria-hidden="true" />;
}

// 반짝이는 별 30개: 배경 별빛 위에 겹쳐 놓고, 저마다 다른 때에 빛나게 한다 (움직임은 CSS의 pm-twinkle)
// 장식이라 내 기록의 별(버튼)보다 작고 흐리게 둔다. 자리는 고르게 흩어지는 수열이라 열 때마다 같다
const TWINKLES = Array.from({ length: 30 }, (_, i) => ({
  left: `${((i + 1) * 75.488) % 100}%`,
  top: `${((i + 1) * 56.984) % 100}%`,
  scale: 0.6 + (i % 4) * 0.25, // 크기 네 가지
  animationDuration: `${3 + (i % 5) * 0.9}s`, // 3~6.6초
  animationDelay: `${-((i * 1.7) % 7)}s`, // 음수 = 이미 진행 중인 것처럼 시작해서 처음부터 제각각이다
}));
function Twinkles() {
  return (
    <div className="pm-twinkles" aria-hidden="true">
      {TWINKLES.map((style, i) => (
        <i key={i} style={style} />
      ))}
    </div>
  );
}

export function Plots({ attempts, records }: Props) {
  const today = localToday();
  // 날짜별 활동 수: 기록 저장 + 단원 시도 + 복습(건너뜀 제외)
  const activity = new Map<string, number>();
  const stamps = [
    ...records.map((r) => r.created_at),
    ...attempts.map((a) => a.created_at),
    ...records.flatMap((r) => r.reviews).filter((r) => r.result !== "skip").map((r) => r.done_at),
  ];
  for (const t of stamps) activity.set(dateOnly(t), (activity.get(dateOnly(t)) ?? 0) + 1);
  const days = Array.from({ length: 84 }, (_, i) => addDays(today, i - 83));
  const active = days.filter((d) => activity.has(d)).length;

  // 최근 4주 독립 수행: 주마다 통과 / 시도
  const tried = attempts.filter((a) => a.independent_result !== "untried");
  const weeks = [0, 1, 2, 3].map((i) => {
    const start = addDays(today, 7 * i - 27);
    const end = addDays(start, 6);
    const week = tried.filter((a) => dateOnly(a.created_at) >= start && dateOnly(a.created_at) <= end);
    return { start, total: week.length, pass: week.filter((a) => a.independent_result === "pass").length };
  });
  const peak = Math.max(1, ...weeks.map((w) => w.total));

  return (
    <div className="pm-plots">
      <div className="pm-plot">
        <div className="pm-pair">
          <h3>학습 활동</h3>
          <span className="pm-meta">{active}일 학습</span>
        </div>
        <div className="pm-days">
          {days.map((d) => {
            const n = activity.get(d) ?? 0;
            const label = `${+d.slice(5, 7)}월 ${+d.slice(8)}일 · ${n}건`;
            return <i key={d} data-n={Math.min(n, 3)} role="img" aria-label={label} title={label} />;
          })}
        </div>
        <div className="pm-pair pm-meta">
          <span>최근 12주</span>
          <span>진할수록 기록이 많아요</span>
        </div>
      </div>
      <div className="pm-plot">
        <div className="pm-pair">
          <h3>독립 수행 추이</h3>
          <span className="pm-meta">통과 / 시도</span>
        </div>
        <div className="pm-bars">
          {weeks.map((w) => (
            <div key={w.start}>
              <span>
                {w.pass} / {w.total}
              </span>
              {/* 막대 높이 = 그 주 통과 수 (가장 많이 시도한 주를 꽉 찬 높이로) */}
              <i style={{ height: `${Math.max(4, (w.pass / peak) * 100)}px` }} data-empty={w.pass === 0 || undefined} />
              <small>{w.start.slice(5).replace("-", ".")}</small>
            </div>
          ))}
        </div>
        <div className="pm-meta">전체 주제 · 최근 4주</div>
      </div>
    </div>
  );
}

export function Failures({ attempts }: { attempts: Attempt[] }) {
  const failures = newestFirst(attempts).flatMap((a) =>
    a.failures.map((reason) => ({ topic: lessonTitle(a.lesson_id), date: dateOnly(a.created_at), reason })),
  );
  return (
    <section>
      <h2 className="pm-sr">직접 작성에서 통과하지 못한 실행 · {failures.length}</h2>
      {!failures.length && <p className="pm-meta">저장된 실패 기록이 없습니다.</p>}
      {failures.map(({ topic, date, reason }, i) => (
        <div className="pm-logrow" key={i}>
          <b>{topic}</b>
          <small>{date}</small>
          <pre>{reason}</pre>
        </div>
      ))}
    </section>
  );
}

export function Questions({ attempts, records }: Props) {
  const questions = [
    ...attemptOpenQuestions(attempts),
    ...records.flatMap((r) => (r.open_questions ?? []).filter((q) => q.trim()).map((question) => ({ question, topic: r.topic }))),
  ];
  return (
    <section>
      <h2 className="pm-sr">남은 질문 · {questions.length}</h2>
      {!questions.length && <p className="pm-meta">남겨 둔 질문이 없습니다.</p>}
      {questions.map(({ topic, question }, i) => (
        <div className="pm-logrow" key={i}>
          <b>{topic}</b>
          <small>남은 질문</small>
          <span>{question}</span>
        </div>
      ))}
    </section>
  );
}
