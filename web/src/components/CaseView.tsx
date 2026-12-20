// 학습 순환 ① 사례 보기 (GET /api/cases/review-today)
// 보여 주는 것: 제목, 규칙, 문제 속 기록 표, 판단 질문
// 보여 주지 않는 것: 정답(answer)은 그리지 않는다. 힌트(helps)는 개수만 알리고 내용은 닫아 둔다.
//   힌트를 열면 연 순서를 기록에 남겨야 하므로(0007 1항) 열기는 "새로 공부하기" 화면에서 한다
import { useApi } from "../api";
import type { Case } from "../types";
import { CaseProblem } from "./CaseProblem";
import { Loaded } from "./Loaded";

interface Props {
  onStudy: () => void; // "이 사례로 새로 공부하기"를 누르면 새로 공부하기 화면을 연다
}

export function CaseView({ onStudy }: Props) {
  const state = useApi<Case>("/api/cases/review-today");
  return (
    <section>
      <h2>첫 사례</h2>
      <Loaded state={state}>
        {(item) => (
          <article className="case">
            <CaseProblem item={item} />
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
            <button type="button" className="primary" onClick={onStudy}>
              이 사례로 새로 공부하기
            </button>
          </article>
        )}
      </Loaded>
    </section>
  );
}
