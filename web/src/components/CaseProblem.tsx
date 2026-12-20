// 사례의 문제 부분(제목·규칙·문제 속 기록 표)을 그리는 조각. 홈의 "첫 사례"와 "새로 공부하기"가 함께 쓴다
// 정답(answer)과 힌트(helps)는 여기서 그리지 않는다
import type { Case } from "../types";

export function CaseProblem({ item }: { item: Case }) {
  return (
    <>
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
              <td>{record.done_days.length ? record.done_days.map((d) => `${d}일 차`).join(", ") : "없음"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
