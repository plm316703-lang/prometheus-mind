// 과정 목록 (/learn): 단원 01~11을 보여 준다. 열린 단원만 누를 수 있고, 나머지는 "준비 중"으로 잠가 둔다
// 아래에는 기존 사례 학습("오늘 복습할 기록 고르기")으로 가는 길도 남겨 둔다
import { Link } from "react-router";
import { PYTHON_COURSE } from "../content/course";
import "./pages.css";

export function CoursePage() {
  return (
    <div>
      <h1 className="page-title">배우기</h1>
      <p className="page-lead">Python 기초. 한 단원씩 배우고, 마지막에는 도움 없이 혼자 풀어 봅니다.</p>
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
      <section>
        <h2>사례로 공부하기</h2>
        <p className="muted">"오늘 복습할 기록 고르기" 사례로 판단 → 설명 → 코드 순서를 연습하고 기록을 남깁니다.</p>
        <Link to="/study" className="button">
          사례 학습 열기
        </Link>
      </section>
    </div>
  );
}
