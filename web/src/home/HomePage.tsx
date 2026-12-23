// 홈 화면 (/)
// 큰 그림: 기록(GET /api/records)과 단원 시도(GET /api/attempts)를 한 번 불러와서
//   - 로그인하지 않았으면 소개 화면(Hero: 프로젝트 소개·성장의 증거·앞으로의 계획·바닥글)
//   - 로그인했으면 개인 홈 (Codex 통합 시안 prometheus-six.html의 "홈" 구조, AI 작성: Claude)
//       ① 은하 첫 화면: 이어서 학습할 단원 + "이어서 학습하기"
//       ② 오늘의 복습 한 줄: 남은 복습을 바로 시작하는 버튼
//       ③ 학습 여정: 기록을 날짜순으로 이은 선 + 고른 기록의 남은 질문
//       ④ 최근 기록 · 미해결 질문 두 단
//   - 불러오지 못하면(서버 꺼짐 등) 첫 방문 화면에 서버 문구를 함께 보여 준다 (학습은 시작할 수 있게)
import { Link, useLocation, useNavigate } from "react-router";
import { useApi } from "../api";
import { useAccount } from "../auth/AccountProvider";
import { FIRST_OPEN_UNIT, PYTHON_COURSE } from "../content/course";
import { Artwork, usePause } from "../design/Artwork";
import { RESULT_LABELS, attemptOpenQuestions, newestFirst } from "../pages/AttemptViews";
import { dateOnly, isOverdue, localToday } from "../schedule";
import type { Attempt, DueReview, LearningRecord } from "../types";
import { Hero } from "./Hero";
import { JourneyMap } from "./JourneyMap";
import "./home.css";

const RECENT_COUNT = 3;
const SUMMARY_COUNT = 3; // 한 줄 요약에 바로 보여 줄 복습 수 (나머지는 "외 N건")

export function HomePage() {
  const { signedIn } = useAccount();
  if (signedIn === null) return <p className="muted">계정 확인 중…</p>;
  return signedIn ? <PersonalHome /> : <Hero />;
}

function PersonalHome() {
  const state = useApi<LearningRecord[]>("/api/records");
  const attemptsState = useApi<Attempt[]>("/api/attempts");
  const location = useLocation();
  const savedId = (location.state as { savedId?: string } | null)?.savedId;
  if (state.status === "loading" || attemptsState.status === "loading")
    return <p className="muted">불러오는 중…</p>;
  if (state.status === "error" || attemptsState.status === "error")
    return <Hero notice={<div>
      <p className="error hero__notice" role="alert">
        {state.status === "error" ? state.message : attemptsState.status === "error" && attemptsState.message}
      </p>
      <button onClick={() => window.location.reload()}>다시 시도</button>
    </div>} />;
  return <ReturningHome records={state.data} attempts={attemptsState.data} saved={state.data.find(item => item.id === savedId)} />;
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
  const lastAttempt = newestFirst(attempts)[0];
  // 이어서 할 단원: 마지막에 시도한 단원. 시도가 없으면 첫 단원
  const unit = PYTHON_COURSE.find((item) => item.lessonId === lastAttempt?.lesson_id) ?? FIRST_OPEN_UNIT;
  // 최근 기록: 만든 시각이 늦은 순서
  const recent = [...records].sort((a, b) => b.created_at.localeCompare(a.created_at)).slice(0, RECENT_COUNT);
  // 미해결 질문: 단원 시도(최근 것부터)와 기록의 open_questions를 주제와 함께 모은다 (옛 기록에 칸이 없으면 건너뛴다)
  const openQuestions = [
    ...attemptOpenQuestions(attempts),
    ...records.flatMap((record) =>
      (record.open_questions ?? []).filter((q) => q.trim() !== "").map((question) => ({ question, topic: record.topic })),
    ),
  ];

  return (
    <div className="pm-home">
      {/* 화면 읽기 프로그램용 제목. 눈에 보이는 큰 제목은 단원 이름이다 */}
      <h1 className="pm-sr">오늘의 학습</h1>

      {saved && (
        <p className="done" role="status">
          기록을 저장했습니다: <strong>{saved.topic}</strong>. 1·3·7일 뒤 오늘의 복습에 나타납니다.
        </p>
      )}

      {/* ① 은하 첫 화면: 화면 폭 끝까지 */}
      <section className="pm-universe" aria-label="이어서 학습하기">
        <Artwork kind="sky" paused={paused} />
        <div className="pm-copy">
          <small>PYTHON 기초　·　{unit.numbers}</small>
          <h2>{unit.title}</h2>
          <p>
            {lastAttempt
              ? `지난 시도: ${dateOnly(lastAttempt.created_at)} · ${RESULT_LABELS[lastAttempt.independent_result]}`
              : "값에 이름을 붙이고 화면에 출력해 보세요."}
          </p>
          <Link to={`/learn/${unit.lessonId}`} className="pm-start">
            {records.length || attempts.length ? "이어서 학습하기" : "첫 학습 시작하기"} <span aria-hidden="true">→</span>
          </Link>
        </div>
        <button
          className="pm-pause"
          aria-label={paused ? "은하 회전 재생" : "은하 회전 정지"}
          onClick={() => pause(!paused)}
        >
          {paused ? "▷" : "Ⅱ"}
        </button>
        <a className="pm-map" href="#journey-title">
          학습 여정 보기　↓
        </a>
      </section>

      {/* ② 오늘의 복습 한 줄 */}
      <TodaySummary />

      {/* ③ 학습 여정 */}
      <section className="pm-pathway" aria-labelledby="journey-title">
        <div className="pm-subheading">
          <h2 id="journey-title">학습 여정</h2>
          <Link to="/growth">기록 전체 보기　↗</Link>
        </div>
        <JourneyMap records={records} />
      </section>

      {/* ④ 최근 기록 · 미해결 질문 */}
      <div className="pm-below">
        <section aria-labelledby="recent-title">
          <div className="pm-subheading">
            <h2 id="recent-title">최근 기록</h2>
            <Link to="/growth">기록 전체 보기　↗</Link>
          </div>
          {recent.length === 0 && <p className="muted">아직 저장한 복습 기록이 없습니다.</p>}
          <ul className="pm-rows">
            {recent.map((record) => (
              <li key={record.id}>
                <span>
                  {record.topic}
                  {record.id === saved?.id && <span className="tag new">새 기록</span>}
                </span>
                <small>
                  {dateOnly(record.created_at).slice(5).replace("-", ".")} · 복습 {record.reviews.length}건
                </small>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="open-title">
          <div className="pm-subheading">
            <h2 id="open-title">미해결 질문</h2>
            <Link to="/growth?tab=questions">모두 보기　↗</Link>
          </div>
          {openQuestions.length === 0 ? (
            <p className="muted">남겨 둔 질문이 없습니다.</p>
          ) : (
            <ul className="pm-rows">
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

// 오늘의 복습 한 줄 (GET /api/reviews/today)
// 복습 화면 규칙(MVP 2장): 주제와 차수만 보여 준다. 지난 설명·피드백은 여기서 그리지 않는다
function TodaySummary() {
  const state = useApi<DueReview[]>("/api/reviews/today");
  const navigate = useNavigate();
  const today = localToday();
  // 기록 × 차수를 한 줄씩 펼친다 (한 기록에 밀린 차수가 둘일 수도 있다)
  const due = state.status === "ok" ? state.data.flatMap(({ record, days }) => days.map((day) => ({ record, day }))) : [];
  return (
    <div className="pm-summary">
      <strong>
        <svg width="20" height="20" viewBox="0 0 24 24" stroke="currentColor" fill="none" strokeWidth="1.6" strokeLinecap="round" aria-hidden="true">
          <path d="M3 12a9 9 0 0 1 16-5l2 3m0-6v6h-6M21 13a9 9 0 0 1-16 4l-2-3m0 6v-6h6" />
        </svg>
        오늘의 복습
      </strong>
      <span className="pm-summary__items">
        {state.status === "loading" && "불러오는 중…"}
        {state.status === "error" && state.message}
        {state.status === "ok" && due.length === 0 && "오늘 예정된 복습이 없어요."}
        {due.slice(0, SUMMARY_COUNT).map(({ record, day }) => (
          <button
            key={record.id + day}
            type="button"
            className="pm-chip"
            onClick={() => navigate(`/review/${record.id}/${day}`)}
          >
            {record.topic} · {day}일 차 복습하기
            {isOverdue(record.created_at, day, today) && <span className="tag late">밀림</span>}
          </button>
        ))}
        {due.length > SUMMARY_COUNT && <span className="muted">외 {due.length - SUMMARY_COUNT}건</span>}
      </span>
      <Link to="/review">복습 기록　↗</Link>
    </div>
  );
}
