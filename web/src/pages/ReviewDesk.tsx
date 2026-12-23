// 복습 홈 (/review) — Codex 통합 시안(prometheus-six.html)의 "오늘의 복습" 구조 (AI 작성: Claude)
//
// 큰 그림
//   ① 오늘 할 복습 카드: 가장 먼저 할 복습(밀린 것부터) + 1·3·7일 차 궤도 그림
//   ② 이번 주 복습 일정: 오늘 앞뒤 3일. 날짜를 누르면 그날 한 일·할 일을 한 줄로
//   ③ 최근 복습 기록: 마친 복습 3개
//
// 데이터
//   - 오늘 할 복습: GET /api/reviews/today (서버가 고른 목록, 밀린 것 포함)
//   - 일정·지난 기록: GET /api/records (못 불러와도 ①은 그린다)
// 복습 화면 규칙(MVP 2장): 여기서는 주제·차수·결과만 보여 준다. 지난 설명·피드백은 결과를 남긴 뒤 복습 화면에서 열린다
import { useState } from "react";
import type { CSSProperties } from "react";
import { useNavigate } from "react-router";
import { useApi } from "../api";
import { shortDate } from "../home/JourneyMap";
import { addDays, dateOnly, dueDate, localToday } from "../schedule";
import type { DueReview, LearningRecord } from "../types";

const REVIEW_DAYS = [1, 3, 7] as const;
const RESULT_WORDS = { pass: "통과", fail: "재도전", skip: "건너뜀" } as const;
const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

// "YYYY-MM-DD" 두 날짜 사이의 일수 (b - a)
function daysBetween(a: string, b: string) {
  const ms = (ymd: string) => Date.UTC(+ymd.slice(0, 4), +ymd.slice(5, 7) - 1, +ymd.slice(8, 10));
  return Math.round((ms(b) - ms(a)) / 86_400_000);
}
// "2026-12-21" → "12.21"
const dot = (ymd: string) => ymd.slice(5).replace("-", ".");

type Item = { record: LearningRecord; day: number };

export function ReviewDesk() {
  const dueState = useApi<DueReview[]>("/api/reviews/today");
  const recordsState = useApi<LearningRecord[]>("/api/records");
  const navigate = useNavigate();
  const today = localToday();
  const start = ({ record, day }: Item) => navigate(`/review/${record.id}/${day}`);

  const due: Item[] = dueState.status === "ok" ? dueState.data.flatMap(({ record, days }) => days.map((day) => ({ record, day }))) : [];
  const records = recordsState.status === "ok" ? recordsState.data : [];
  const focus = due[0];

  return (
    <div className="pm-review">
      <div className="pm-pair">
        <h1>오늘의 복습</h1>
        <span className="pm-meta">
          {+today.slice(5, 7)}월 {+today.slice(8)}일
        </span>
      </div>
      <p className="pm-lead">
        {focus ? "지난 설명을 열기 전에, 기억나는 것부터 꺼내 보세요." : "오늘 할 복습은 모두 끝났어요. 다음 일정을 확인해 보세요."}
      </p>

      <div className="pm-reviewbox">
        {/* ① 오늘 할 복습 */}
        <div className="pm-task">
          <div>
            {dueState.status === "loading" && <p className="pm-meta">불러오는 중…</p>}
            {dueState.status === "error" && <p className="error" role="alert">{dueState.message}</p>}
            {dueState.status === "ok" && !focus && (
              <>
                <span className="pm-late">쉬어 가는 날</span>
                <h2>{recordsState.status === "ok" && !records.length ? "아직 복습할 기록이 없습니다." : "오늘 할 복습이 없습니다."}</h2>
                <p className="pm-desc">기록을 저장하면 1·3·7일 뒤에 복습이 잡혀요.</p>
              </>
            )}
            {focus && (
              <>
                <span className="pm-late">
                  {focus.day}일 차　·　{lateText(dueDate(focus.record.created_at, focus.day), today)}
                </span>
                <h2>{focus.record.topic}</h2>
                <p className="pm-desc">
                  질문 {focus.record.questions.length}개{focus.record.exercise ? "와 코드 과제 1개" : ""}
                </p>
                <button type="button" className="pm-pill" onClick={() => start(focus)}>
                  혼자 다시 풀기　→
                </button>
                {due.length > 1 && (
                  <div className="pm-others">
                    <small>이어서 할 복습</small>
                    {due.slice(1).map((item) => (
                      <button key={item.record.id + item.day} type="button" className="pm-chip" onClick={() => start(item)}>
                        {item.record.topic} · {item.day}일 차 복습하기
                      </button>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>
          <OrbitStage record={focus?.record} day={focus?.day} />
        </div>

        {/* ② 이번 주 복습 일정 */}
        {recordsState.status === "error" && <p className="error" role="alert">{recordsState.message}</p>}
        {recordsState.status === "ok" && dueState.status === "ok" &&
          <Week records={records} due={due} today={today} onStart={start} />}
      </div>

      {/* ③ 최근 복습 기록 */}
      {recordsState.status === "ok" && <History records={records} />}
    </div>
  );
}

// 예정일과 오늘을 비교한 말: "오늘 예정" / "하루 지남" / "3일 지남"
function lateText(due: string, today: string) {
  const late = daysBetween(due, today);
  if (late <= 0) return "오늘 예정";
  return late === 1 ? "하루 지남" : `${late}일 지남`;
}

// 1·3·7일 차 궤도: 리본(타원 30개) 위에 세 정거장, 지금 할 차수에 해(주황 원)와 그 둘레를 도는 작은 점
const STATION_X = { 1: 64, 3: 220, 7: 376 } as const;
// 리본을 이루는 i번째 타원 (0 = 바깥, 29 = 안쪽). 선과 흐르는 빛이 같은 길을 쓰도록 한곳에서 정한다
const ribbon = (i: number) => ({ cx: 220, cy: 106, rx: 194 - i * 0.8, ry: 28 + i * 1.45, transform: `rotate(${-18 + i * 0.72} 220 106)` });
const FLOWS = [2, 8, 14, 20, 26]; // 빛이 흐르는 타원 번호. 30개 모두 흐르면 어지러워서 다섯 개만
const TAILS = [26, 17, 9, 3]; // 빛 하나 = 길이가 다른 선 네 개를 머리에 맞춰 겹친 것 → 꼬리로 갈수록 옅어진다
function OrbitStage({ record, day }: { record?: LearningRecord; day?: number }) {
  const sunX = STATION_X[(day ?? 3) as 1 | 3 | 7] ?? 220;
  const label = (d: number) => {
    if (!record) return "";
    const done = record.reviews.find((r) => r.day === d);
    return done ? `${shortDate(done.done_at)} 완료` : `${dot(dueDate(record.created_at, d))} 예정`;
  };
  return (
    <div className="pm-orbit">
      <svg viewBox="0 0 440 250" preserveAspectRatio="none" role="img" aria-label="1일 차, 3일 차, 7일 차 복습 궤도">
        <defs>
          <linearGradient id="pm-ribbon">
            <stop stopColor="#859bc0" stopOpacity=".1" />
            <stop offset=".32" stopColor="#94a7cb" />
            <stop offset=".55" stopColor="#f4ac70" />
            <stop offset=".76" stopColor="#8695b7" />
            <stop offset="1" stopColor="#899ac0" stopOpacity=".1" />
          </linearGradient>
          <radialGradient id="pm-sun">
            <stop stopColor="#ffb869" stopOpacity=".58" />
            <stop offset="1" stopColor="#f9b677" stopOpacity="0" />
          </radialGradient>
        </defs>
        <g fill="none" stroke="url(#pm-ribbon)">
          {Array.from({ length: 30 }, (_, i) => (
            <ellipse
              key={i}
              {...ribbon(i)}
              strokeWidth=".62"
              opacity=".52"
            />
          ))}
          <path d="M64 106H376" strokeWidth="1.4" />
        </g>
        {/* 흐르는 빛: pathLength=100으로 둘레를 맞추고, 짧은 선을 그려 그 위치를 CSS(pm-flow)가 옮긴다.
            장식이라 움직임 줄이기를 켠 사람에게는 그리지 않는다 */}
        <g className="pm-flow" fill="none">
          {FLOWS.flatMap((i, order) =>
            TAILS.map((tail) => (
              <ellipse
                key={`${i}-${tail}`}
                {...ribbon(i)}
                className={order % 2 ? "is-warm" : undefined}
                pathLength={100}
                style={{ "--tail": `${tail}px`, animationDelay: `${order * -2.4}s` } as CSSProperties}
              />
            )),
          )}
          <ellipse className="pm-flow__dot" {...ribbon(14)} pathLength={100} />
        </g>
        <g fill="currentColor">
          <circle cx="64" cy="106" r="4" />
          <circle cx="376" cy="106" r="4" opacity=".5" />
        </g>
        <g className="pm-sun" transform={`translate(${sunX} 106)`}>
          <circle r="66" fill="url(#pm-sun)" />
          <circle r="22" fill="none" stroke="#e6ac77" />
          <circle r="13" fill="#ffb76d" />
          <circle r="9" fill="#fff6db" />
          <circle className="pm-satellite" cx="30" cy="-14" r="4" fill="#ffbd75" />
        </g>
      </svg>
      {REVIEW_DAYS.map((d) => (
        <div key={d} className={`pm-station pm-station--${d}${d === day ? " is-now" : ""}`}>
          {d}일 차<small>{label(d)}</small>
        </div>
      ))}
    </div>
  );
}

// 이번 주 복습 일정: 오늘 앞뒤 3일. 점 색 = 완료(파랑) · 할 일(주황) · 앞으로(빈 원)
function Week({ records, due, today, onStart }: { records: LearningRecord[]; due: Item[]; today: string; onStart: (item: Item) => void }) {
  const [picked, pick] = useState(today);
  const dates = Array.from({ length: 7 }, (_, i) => addDays(today, i - 3));

  // 날짜 하나에 대해: 그날 마친 복습, 그날이 예정일인데 아직 안 한 복습
  const doneOn = (date: string) =>
    records.flatMap((record) => record.reviews.filter((r) => dateOnly(r.done_at) === date).map((r) => ({ record, day: r.day })));
  const scheduledOn = (date: string) =>
    records.flatMap((record) =>
      REVIEW_DAYS.filter((day) => dueDate(record.created_at, day) === date && !record.reviews.some((r) => r.day === day)).map((day) => ({ record, day })),
    );
  const kindOf = (date: string) => {
    if (date === today) return due.length ? "due" : doneOn(date).length ? "done" : "none";
    if (date > today) return scheduledOn(date).length ? "next" : "none";
    return scheduledOn(date).length ? "due" : doneOn(date).length ? "done" : "none";
  };

  // 고른 날의 한 줄
  const todo = picked === today ? due : picked < today ? scheduledOn(picked) : [];
  const items = todo.length ? todo : picked > today ? scheduledOn(picked) : doneOn(picked);
  const word = todo.length
    ? picked === today ? `남은 복습 ${todo.length}개` : "밀림"
    : items.length ? (picked > today ? "예정" : "완료") : "일정 없음";
  const [year, month] = [today.slice(0, 4), +today.slice(5, 7)];

  return (
    <div className="pm-week">
      <div className="pm-pair">
        <h3>{month}월 복습 일정</h3>
        <button type="button" className="pm-link" onClick={() => pick(today)}>
          오늘로
        </button>
      </div>
      <div className="pm-dates">
        {dates.map((date) => {
          const kind = kindOf(date);
          const weekday = WEEKDAYS[new Date(Date.UTC(+year, +date.slice(5, 7) - 1, +date.slice(8))).getUTCDay()];
          return (
            <button
              key={date}
              type="button"
              data-kind={kind}
              aria-pressed={picked === date}
              aria-label={`${+date.slice(5, 7)}월 ${+date.slice(8)}일`}
              onClick={() => pick(date)}
            >
              <span>{date === today ? "오늘" : weekday}</span>
              <b>{+date.slice(8)}</b>
              <i />
            </button>
          );
        })}
      </div>
      <div className="pm-event" aria-live="polite">
        <b>{word}</b>
        <span>
          {items.length
            ? `${items[0].record.topic} · ${items[0].day}일 차${items.length > 1 ? ` 외 ${items.length - 1}건` : ""}`
            : "이날은 복습할 기록이 없어요."}
        </span>
        {todo.length > 0 && (
          <button type="button" className="pm-link" onClick={() => onStart(todo[0])}>
            다시 풀기 →
          </button>
        )}
      </div>
    </div>
  );
}

// 최근 복습 기록: 마친 복습을 최근 것부터 3개 (결과만, 지난 설명은 열지 않는다)
function History({ records }: { records: LearningRecord[] }) {
  const done = records
    .flatMap((record) => record.reviews.map((review) => ({ record, review })))
    .sort((a, b) => b.review.done_at.localeCompare(a.review.done_at))
    .slice(0, 3);
  return (
    <section className="pm-past" aria-labelledby="past-title">
      <h3 id="past-title">최근 복습 기록</h3>
      {done.length === 0 ? (
        <p className="pm-meta">아직 마친 복습이 없어요.</p>
      ) : (
        <div className="pm-history">
          {done.map(({ record, review }) => (
            <article key={record.id + review.day} className="pm-entry">
              <small>
                {shortDate(review.done_at)}　·　{review.day}일 차
              </small>
              <strong>{record.topic}</strong>
              <b data-result={review.result}>{RESULT_WORDS[review.result]}</b>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
