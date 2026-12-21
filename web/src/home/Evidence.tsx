import { useState } from "react";

// 공개된 demo/records.json 4건을 요약한 예시. 개인 기록을 읽거나 저장하지 않는다.
const samples = [
  {
    label: "복습 통과",
    title: "다시 풀었을 때 얼마나 통과했을까요?",
    note: "차수별 통과 건수 / 응시 건수 · 건너뛴 1회 제외",
    bars: [["1일 차", 3, 4], ["3일 차", 2, 3], ["7일 차", 1, 1]],
  },
  {
    label: "받은 도움",
    title: "어느 문제에서 힌트를 더 열었을까요?",
    note: "문제마다 열어 본 도움 수입니다. 혼자 푼 정도를 뜻하지 않습니다.",
    bars: [["복습 대상", 1], ["밀린 복습", 2], ["예정일 계산", 1], ["차수 짝짓기", 2]],
  },
  {
    label: "첫 풀이",
    title: "처음 풀었을 때의 결과는 어땠을까요?",
    note: "첫 풀이 결과 4건 · 도움을 받은 풀이도 포함합니다.",
    bars: [["통과", 2, 4], ["미통과", 2, 4]],
  },
] as const;

export function Evidence() {
  const [selected, select] = useState(0);
  const sample = samples[selected];
  return (
    <div className="evidence">
      <h2>성장의 증거</h2>
      <div className="evidence__options" role="group" aria-label="시연 지표">
        {samples.map(({ label }, i) => (
          <button key={label} type="button" aria-pressed={selected === i} onClick={() => select(i)}>{label}</button>
        ))}
      </div>
      <figure aria-live="polite">
        <figcaption><span>시연 데이터 · 예시 기록 4건</span>{sample.title}</figcaption>
        {sample.bars.map(([label, count, total]) => (
          <div className="evidence__row" key={label}>
            {label}
            <div aria-hidden="true"><div style={{ width: `${100 * count / (total ?? 2)}%` }} /></div>
            <strong>{total ? `${count} / ${total}` : `${count}개`}</strong>
          </div>
        ))}
        <p>{sample.note}</p>
      </figure>
    </div>
  );
}
