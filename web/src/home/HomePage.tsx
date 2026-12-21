import { useState } from "react";
import { Artwork, usePause } from "../design/Artwork";
// 홈 화면 (/)
// 큰 그림: 기록(GET /api/records)과 단원 시도(GET /api/attempts)를 한 번 불러와서
//   - 둘 다 0건이면 첫 방문 화면(Hero)
//   - 하나라도 있으면 돌아온 학습자 화면: 이어서 학습 · 오늘의 복습 · 최근 시도 · 최근 기록 · 미해결 질문 · 별자리
//   - 시도 목록을 못 불러와도(옛 서버 등) 첫 화면 판단은 기록만으로 한다
//   - 불러오지 못하면(서버 꺼짐 등) 첫 방문 화면에 서버 문구를 함께 보여 준다 (학습은 시작할 수 있게)
import { useContext } from "react";
import { SignedIn } from "../shell/Account";
import { Link, useLocation, useNavigate } from "react-router";
import { useApi } from "../api";
import { ReviewList } from "../components/ReviewList";
import { FIRST_OPEN_UNIT } from "../content/course";
import { dateOnly } from "../schedule";
import {
  RESULT_LABELS,
  attemptOpenQuestions,
  newestFirst,
} from "../pages/AttemptViews";
import type { Attempt, LearningRecord } from "../types";
import { Constellation } from "./Constellation";
import { Hero } from "./Hero";
import "./home.css";

const RECENT_COUNT = 3;

export function HomePage() {
  const signedIn = useContext(SignedIn);
  const state = useApi<LearningRecord[]>("/api/records");
  const attemptsState = useApi<Attempt[]>("/api/attempts");
  const location = useLocation();
  const saved = (location.state as { saved?: LearningRecord } | null)?.saved; // 새로 공부하기에서 막 저장한 기록

  if (state.status === "loading" || attemptsState.status === "loading")
    return <p className="muted">불러오는 중…</p>;
  const attempts = attemptsState.status === "ok" ? attemptsState.data : [];
  if (state.status === "error")
    return (
      <Hero
        notice={
          <p className="error hero__notice" role="alert">
            {state.message}
          </p>
        }
      />
    );
  if (!signedIn && state.data.length === 0 && attempts.length === 0)
    return <Hero />;
  return (
    <ReturningHome records={state.data} attempts={attempts} saved={saved} />
  );
}

function ReturningHome({
  records,
  attempts,
  saved,
}: {
  records: LearningRecord[];
  attempts: Attempt[];
  saved?: LearningRecord;
}) {
  const [paused, pause] = usePause();
  const [selection, select] = useState("");
  const picked = records.find((item) => item.topic.trim() === selection);
  const lastAttempt = newestFirst(attempts)[0];
  const navigate = useNavigate();
  // 최근 기록: 만든 시각이 늦은 순서
  const recent = [...records]
    .sort((a, b) => b.created_at.localeCompare(a.created_at))
    .slice(0, RECENT_COUNT);
  // 미해결 질문: 단원 시도(최근 것부터)와 기록의 open_questions를 주제와 함께 모은다 (옛 기록에 칸이 없으면 건너뛴다)
  const openQuestions = [
    ...attemptOpenQuestions(attempts),
    ...records.flatMap((record) =>
      (record.open_questions ?? [])
        .filter((q) => q.trim() !== "")
        .map((question) => ({ question, topic: record.topic })),
    ),
  ];

  return (
    <div className="home prism-home">
      <h1 className="page-title">오늘의 학습</h1>
      <p className="page-lead">
        이 서버에 저장된 학습 기록입니다. 모든 계정이 함께 봅니다.
      </p>

      {saved && (
        <p className="done" role="status">
          기록을 저장했습니다: <strong>{saved.topic}</strong>. 1·3·7일 뒤 오늘의
          복습에 나타납니다.
        </p>
      )}

      <div className="home__grid">
        <article className="card home__continue">
          <Artwork kind="sky" paused={paused} />
          <button
            className="motion-control"
            aria-label={paused ? "은하 회전 재생" : "은하 회전 정지"}
            onClick={() => pause(!paused)}
          >
            {paused ? "▷" : "Ⅱ"}
          </button>
          <p className="eyebrow">PYTHON 기초　/　{FIRST_OPEN_UNIT.numbers}</p>
          <h2>{FIRST_OPEN_UNIT.title}</h2>
          <p className="muted">
            {lastAttempt
              ? `지난 시도: ${dateOnly(lastAttempt.created_at)} · ${RESULT_LABELS[lastAttempt.independent_result]}`
              : FIRST_OPEN_UNIT.summary}
          </p>
          <Link
            to={`/learn/${FIRST_OPEN_UNIT.lessonId}`}
            className="button primary"
          >
            이어서 학습하기
          </Link>
          <a className="journey-link" href="#map-title">
            학습 여정 보기　↓
          </a>
        </article>

        {/* 기존 "오늘의 복습" 목록을 그대로 쓴다. 복습하기를 누르면 /review/{id}/{차수}로 이동 */}
        <div className="home__reviews">
          <ReviewList
            onStart={(record, day) =>
              navigate(`/review/${record.id}/${day}`, { state: { record } })
            }
          />
        </div>

        <section
          className="home__constellation cosmos"
          aria-labelledby="map-title"
        >
          <div>
            <h2 id="map-title">학습 여정</h2>
            <p aria-live="polite">
              {picked
                ? picked.topic + " · 복습 " + picked.reviews.length + "건"
                : records.length
                  ? "별을 눌러 학습 기록을 확인해 보세요."
                  : "나의 지식 별자리"}
            </p>
            <Link to="/growth?tab=stars">전체 보기 →</Link>
          </div>
          <Constellation
            records={records}
            selected={selection}
            onSelect={select}
          />
        </section>
        <section aria-labelledby="recent-title">
          <h2 id="recent-title">최근 기록</h2>
          {recent.length === 0 && (
            <p className="muted">아직 저장한 복습 기록이 없습니다.</p>
          )}
          <ul className="list">
            {recent.map((record) => (
              <li key={record.id}>
                <strong>{record.topic}</strong>
                {record.id === saved?.id && (
                  <span className="tag new">새 기록</span>
                )}
                <span className="muted">
                  {dateOnly(record.created_at)} · 복습 {record.reviews.length}건
                </span>
              </li>
            ))}
          </ul>
          <Link to="/growth">기록 전체 보기 →</Link>
        </section>

        <section aria-labelledby="open-title">
          <h2 id="open-title">미해결 질문</h2>
          {openQuestions.length === 0 ? (
            <p className="muted">남겨 둔 질문이 없습니다.</p>
          ) : (
            <ul className="list">
              {openQuestions.map(({ question, topic }, i) => (
                <li key={i}>
                  <span>{question}</span>
                  <span className="muted">· {topic}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
