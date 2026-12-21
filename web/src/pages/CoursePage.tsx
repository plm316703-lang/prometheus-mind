import { useState } from "react";
import { Artwork, usePause } from "../design/Artwork";
import { Link } from "react-router";
import { FIRST_OPEN_UNIT, PYTHON_COURSE } from "../content/course";
import "./pages.css";

export function CoursePage() {
  const [paused, pause] = usePause();
  return (
    <div className="library">
      <div className="library-title">
        <h1 className="page-title">전체 학습 과정</h1>
        <button className="ghost small" onClick={() => pause(!paused)}>
          {paused ? "▷ 회전 재생" : "Ⅱ 회전 정지"}
        </button>
      </div>
      <div className="volumes">
        <article>
          <Artwork kind="python" paused={paused} />
          <div>
            <small>01　/　기초 과정</small>
            <h2>Python 기초</h2>
            <p>
              변수에 값을 담고, 조건과 반복을 다루며 나만의 함수를 만들어
              봅니다.
            </p>
          </div>
          <footer>
            <small>첫 단원　{FIRST_OPEN_UNIT.title}</small>
            <Link to="/learn/python" className="button primary">
              단원 선택 →
            </Link>
          </footer>
        </article>
        <article>
          <Artwork kind="case" paused={paused} />
          <div>
            <small>02　/　사례 학습</small>
            <h2>오늘 복습할 기록 고르기</h2>
            <p>
              복습 날짜가 지난 기록을 찾아내는 규칙을 직접 설명하고 코드로 옮겨
              봅니다.
            </p>
          </div>
          <footer>
            <small>판단　→　설명　→　코드</small>
            <Link to="/study" className="button">
              사례 학습 열기 →
            </Link>
          </footer>
        </article>
      </div>
      <h3>준비 중인 과정</h3>
      <div className="upcoming">
        {["웹 개발 기초", "데이터 분석 입문"].map((name) => (
          <section key={name}>
            {name}
            <span className="badge locked">준비 중</span>
          </section>
        ))}
      </div>
    </div>
  );
}

// 단원 미리보기의 짧은 예시. 실제 실행은 학습 화면에서만 한다.
const previews: [string[], string][] = [
  [['name = "하늘"', "print(name)"], "하늘"],
  [['age = "20"', "print(int(age) + 1)"], "21"],
  [["price = 1200", "print(price * 3)"], "3600"],
  [['name = input("이름은? ")', "print(name)"], "하늘 입력 시 → 하늘"],
  [["days = 3", "if days >= 3:", '    print("복습할 시간")'], "복습할 시간"],
  [
    ["total = 0", "for day in [1, 3, 7]:", "    total += day", "print(total)"],
    "11",
  ],
  [["n = 0", "while n < 3:", "    n += 1", "print(n)"], "3"],
  [["days = [1, 3, 7]", "print(days[1])"], "3"],
  [['user = {"name": "하늘"}', 'print(user["name"])'], "하늘"],
  [["def double(n):", "    return n * 2", "print(double(7))"], "14"],
];
export function PythonPage() {
  const [selected, choose] = useState(0);
  const unit = PYTHON_COURSE[selected];
  const preview = previews[selected];
  return (
    <div className="library">
      <Link to="/learn">← 전체 학습 과정</Link>
      <h1 className="page-title">Python 기초</h1>
      <p className="muted">01–11 단원　·　첫 두 단원은 함께 배워요.</p>
      <div className="units catalogue">
        <ol className="course">
          {PYTHON_COURSE.map((item, i) => {
            const body = (
              <>
                <span className="course__number">{item.numbers}</span>
                <strong>{item.title}</strong>
                <span>{item.lessonId ? "→" : "준비 중"}</span>
              </>
            );
            return (
              <li key={item.numbers}>
                {item.lessonId ? (
                  <Link className="course__item" to={`/learn/${item.lessonId}`}>
                    {body}
                  </Link>
                ) : (
                  <button
                    className="course__item"
                    aria-pressed={selected === i}
                    onClick={() => choose(i)}
                  >
                    {body}
                  </button>
                )}
              </li>
            );
          })}
        </ol>
        <section aria-live="polite">
          <small>UNIT　{unit.numbers}</small>
          <h2>{unit.title}</h2>
          <p>{unit.summary}</p>
          {preview && (
            <div className="example">
              <small>example.py　·　Python</small>
              <pre>{preview[0].join("\n")}</pre>
              <small>예상 출력　 {preview[1]}</small>
            </div>
          )}
          {unit.lessonId ? (
            <Link className="button primary" to={`/learn/${unit.lessonId}`}>
              학습 시작하기 →
            </Link>
          ) : (
            <button onClick={() => choose(0)}>첫 단원 보기 ←</button>
          )}
        </section>
      </div>
    </div>
  );
}
