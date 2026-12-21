// 과정 목록 (/learn): 단원 01~11을 보여 준다. 열린 단원만 누를 수 있고, 나머지는 "준비 중"으로 잠가 둔다
// 아래에는 기존 사례 학습("오늘 복습할 기록 고르기")으로 가는 길도 남겨 둔다
import { Link } from "react-router";
import { FIRST_OPEN_UNIT, PYTHON_COURSE } from "../content/course";
import "./pages.css";

export function CoursePage() {
  return (
    <div>
      <h1 className="page-title">전체 학습 과정</h1>
      <p className="page-lead">개념을 배우고, 직접 만들어 보고, 혼자서 다시 풀어 보세요.</p>
      <div className="cosmos feature">
        <div><small>01 — 11</small><h2>Python 기초</h2>
          <p>첫 변수부터 작은 프로그램까지.</p>
          <Link to="/learn/python" className="button">단원 선택 →</Link>
        </div>
        <Orbit />
      </div>
      <div className="tiles">
        <section><h2>사례로 공부하기</h2>
          <p className="muted">오늘 복습할 기록을 고르는 과정을 코드로 옮겨 보세요.</p>
          <Link to="/study">사례 학습 열기 →</Link>
        </section>
        {["웹 개발 기초", "데이터 분석 입문"].map(name => <section key={name}><h2>{name}</h2><span className="badge locked">준비 중</span></section>)}
      </div>
    </div>
  );
}

export function Orbit() {
  return <svg className="orbit" viewBox="0 0 400 200" aria-hidden="true">
    {[-22, 0, 22].map(angle => <g key={angle} transform={`rotate(${angle} 200 100)`}>
      <ellipse cx="200" cy="100" rx="175" ry="48" stroke="#b7d9ff" strokeOpacity=".48" fill="none"/>
      <circle cx="340" cy="71.2" r="3" fill="white" />
    </g>)}
    <path d="M200 64 Q202 98 232 100 Q202 102 200 136 Q198 102 168 100 Q198 98 200 64" fill="#ffb66c" />
  </svg>;
}

export function PythonPage() {
  return (
    <div>
      <Link to="/learn">← 전체 학습 과정</Link>
      <h1 className="page-title">Python 기초</h1>
      <div className="units">
        <div className="cosmos feature">
          <Orbit />
          <div><small>첫 단원 · {FIRST_OPEN_UNIT.numbers}</small>
            <h2>{FIRST_OPEN_UNIT.title}</h2><p>{FIRST_OPEN_UNIT.summary}</p>
            <Link className="button" to={`/learn/${FIRST_OPEN_UNIT.lessonId}`}>학습 시작하기 →</Link>
          </div>
        </div>
      <ol className="course">
        {PYTHON_COURSE.map((unit) => {
          const body = (
            <>
              <span className="course__number">{unit.numbers}</span>
              <span className="course__text">
                <strong>{unit.title}</strong>
                <span className="muted">{unit.summary}</span>
              </span>
              {unit.lessonId ? (
                <span className="course__go" aria-hidden="true">
                  →
                </span>
              ) : (
                <span className="badge locked">준비 중</span>
              )}
            </>
          );
          return (
            <li key={unit.numbers}>
              {unit.lessonId ? (
                <Link to={`/learn/${unit.lessonId}`} className="course__item course__item--open">
                  {body}
                </Link>
              ) : (
                // 잠긴 단원은 링크가 아니다. aria-disabled로 화면 읽기 프로그램에도 잠김을 알린다
                <div className="course__item course__item--locked" aria-disabled="true">
                  {body}
                </div>
              )}
            </li>
          );
        })}
      </ol>
      </div>
    </div>
  );
}
