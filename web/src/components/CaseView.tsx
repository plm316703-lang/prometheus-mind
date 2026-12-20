// 학습 순환 ① 사례 보기 (GET /api/cases/review-today)
// 보여 주는 것: 제목, 규칙, 문제 속 기록 표, 판단 질문
// 보여 주지 않는 것: 정답(answer)은 그리지 않는다. 힌트(helps)는 개수만 알리고 내용은 닫아 둔다.
//   힌트를 열면 연 순서를 기록에 남겨야 하므로(0007 1항) 열기는 "새로 공부하기" 화면에서 한다
import { useApi } from "../api";
import type { Case } from "../types";
import { Loaded } from "./Loaded";

export function CaseView() {
  const state = useApi<Case>("/api/cases/review-today");
  return (
    <section>
      <h2>첫 사례</h2>
      <Loaded state={state}>
        {(item) => (
          <article className="case">
            <h3>{item.title}</h3>
            <p>{item.problem.rule}</p>
            <p className="muted">문제 속 오늘: {item.problem.today}</p>
            <table>
              <thead>
                <tr>
                  <th>기록</th>
                  <th>공부한 날</th>
                  <th>이미 한 복습</th>
                </tr>
              </thead>
              <tbody>
                {item.problem.records.map((record) => (
                  <tr key={record.name}>
                    <td>{record.name}</td>
                    <td>{record.studied_on}</td>
                    <td>
                      {record.done_days.length ? record.done_days.map((d) => `${d}일 차`).join(", ") : "없음"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <h4>질문</h4>
            <ol>
              {item.problem.questions.map((q) => (
                <li key={q.question}>{q.question}</li>
              ))}
            </ol>
            <p className="muted">
              힌트 {item.helps.length}개는 닫혀 있습니다. 막힐 때 "새로 공부하기"에서 골라 열 수 있고, 연 힌트는 기록에
              남습니다.
            </p>
            {/* 다음 화면 자리: "이 사례로 새로 공부하기" 버튼 → POST /api/records */}
          </article>
        )}
      </Loaded>
    </section>
  );
}
