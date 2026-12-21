import { useState } from "react";
import { Link } from "react-router";
import { buildStars, Constellation } from "../home/Constellation";
import { addDays, dateOnly, localToday } from "../schedule";
import type { Attempt, LearningRecord } from "../types";
import { attemptOpenQuestions, lessonTitle, newestFirst } from "./AttemptViews";

export const tabs = {overview: "개요", stars: "지식 별자리", failures: "실패 기록", questions: "미해결 질문"};

type Props = { attempts: Attempt[]; records: LearningRecord[]; tab: string };

export function Insights({ attempts, records, tab }: Props) {
  const [topic, select] = useState("");
  const stars = buildStars(records);
  const reviews = records.flatMap(r => r.reviews).filter(r => r.result !== "skip");
  const independent = attempts.filter(a => a.independent_result !== "untried");
  const questions = [...attemptOpenQuestions(attempts), ...records.flatMap(r =>
    (r.open_questions ?? []).filter(q => q.trim()).map(question => ({question, topic: r.topic})))];

  if (tab === "questions") return <section><h2>미해결 질문 · {questions.length}</h2>
    {!questions.length && <p>남겨 둔 질문이 없습니다.</p>}
    {questions.map(({topic, question}, i) => <p className="entry" key={i}><small>{topic}</small>{question}</p>)}
  </section>;

  if (tab === "failures") {
    const failures = newestFirst(attempts).flatMap(a => a.failures.map(reason =>
      ({topic: lessonTitle(a.lesson_id), date: dateOnly(a.created_at), reason})));
    return <section><h2>직접 작성에서 통과하지 못한 실행 · {failures.length}</h2>
      {!failures.length && <p>저장된 실패 기록이 없습니다.</p>}
      {failures.map(({topic, date, reason}, i) => <div className="entry" key={i}>
        <small>{date} · {topic}</small><pre>{reason}</pre>
      </div>)}
    </section>;
  }

  if (tab === "stars") return <>
    <div className="cosmos expanded"><h2>지식 별자리</h2><Constellation records={records} selected={topic} onSelect={select} /></div>
    <section><h2>주제별 기록</h2>
      <div className="actions"><button aria-pressed={!topic} onClick={() => select("")}>전체</button>
        {stars.map(s => <button key={s.topic} aria-pressed={topic === s.topic} onClick={() => select(s.topic)}>{s.topic} · {s.count}</button>)}
      </div>
      {newestFirstRecords(records).filter(r => !topic || r.topic.trim() === topic).map(r =>
        <p className="entry" key={r.id}><small>{dateOnly(r.created_at)} · 복습 {r.reviews.length}건</small>{r.topic}</p>)}
    </section>
  </>;

  const today = localToday();
  const activity = new Map<string, number>();
  for (const timestamp of [...records, ...attempts].map(r => r.created_at).concat(reviews.map(r => r.done_at))) {
    const date = dateOnly(timestamp);
    activity.set(date, (activity.get(date) ?? 0) + 1);
  }
  const days = Array.from({length:84}, (_, i) => addDays(today, i - 83));
  const weeks = [0,1,2,3].map(i => {
    const start = addDays(today, 7*i - 27);
    const end = addDays(start, 6);
    const week = independent.filter(a => dateOnly(a.created_at) >= start && dateOnly(a.created_at) <= end);
    return {start, end, total:week.length, pass:week.filter(a => a.independent_result === "pass").length};
  });
  const peak = Math.max(1, ...weeks.map(w => w.total));
  return <>
    <div className="cosmos sky">
      <div className="star-map"><h2>지식 별자리</h2><Constellation records={records} selected={topic} onSelect={select} /></div>
 <div className="star-detail" aria-live="polite"><small>기록한 주제 {stars.length}개</small><h2>{topic||"주제별 기록"}</h2>
 {topic?<p>학습 기록 {stars.find(s=>s.topic===topic)?.count}건　·　복습 {records.filter(r=>r.topic.trim()===topic).flatMap(r=>r.reviews).length}건</p>:<p>별을 선택하면 주제별 기록이 열려요.</p>}
 <Link to="?tab=stars">확대해서 보기 ↗</Link></div>
    </div>
    <div className="tiles stats">
      <section>독립 수행 통과<strong>{independent.filter(a => a.independent_result === "pass").length} / {independent.length}</strong></section>
      <section>복습 통과<strong>{reviews.filter(r => r.result === "pass").length} / {reviews.length}</strong></section>
      <section><Link to="?tab=questions">미해결 질문 →</Link><strong>{questions.length}</strong></section>
    </div>
    <div className="charts">
      <section><h2>학습 활동 달력</h2>
        <p className="muted">{days[0]} — {today} · {days.filter(d => activity.has(d)).length}일 활동</p>
        <div className="calendar">{days.map(d => {
          const count = activity.get(d) ?? 0;
          const label = d + " · " + count + "건";
          return <span key={d} role="img" aria-label={label} title={label} data-level={Math.min(count,3)} />;
        })}</div>
        <small>학습 저장과 복습 횟수 · 진할수록 많음 · 건너뜀 제외</small>
      </section>
      <section><h2>성장 추이</h2><p className="muted">최근 4주 · 독립 수행 통과 / 시도</p>
        {weeks.map(w => <div className="trend" key={w.start}>
          <span>{w.start.slice(5)} ~ {w.end.slice(5)}</span>
          <div><div style={{width:w.total / peak * 100 + "%"}}><div style={{width:w.pass / (w.total || 1) * 100 + "%"}} /></div></div>
          <strong>{w.pass} / {w.total}</strong>
        </div>)}
        <small>주황색은 통과, 회색은 나머지 시도입니다.</small>
      </section>
    </div>
  </>;
}

function newestFirstRecords(records: LearningRecord[]) {
  return [...records].sort((a,b) => b.created_at.localeCompare(a.created_at));
}
