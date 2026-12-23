// 「더 도움받기」: 튜터의 질문만으로 부족할 때, 관련 있는 단원 원문(오류를 물었으면 오류 설명도)을 출처와 함께 보여 준다 (로컬 RAG 2단계)
// - AI가 새로 쓴 설명이 아니라 단원에 있는 글 그대로다. 그래서 AI가 틀린 내용을 섞을 수 없다
// - 질문이 바뀌면 TutorPanel이 key를 바꿔 처음 상태로 되돌린다
// - 패널이 사라지면(독립 수행 등) 기다리던 요청을 끊는다
import { useEffect, useRef, useState } from "react";
import type { PassageFinder } from "../services/tutorClient";
import type { Passage } from "../types";
import { learningNotice } from "../api";
import { InlineCode } from "./InlineCode";

interface Props {
  find: PassageFinder;
  lessonId: string;
  question: string; // 학습자가 마지막으로 보낸 질문
  error?: string; // 방금 실행에서 난 오류
  outside?: boolean; // 튜터가 "단원에 없는 질문"이라고 했는가. 잘못 가렸을 수도 있으므로 찾아볼 길은 남긴다
}

type State = { status: "idle" | "loading" } | { status: "error"; message?: string } | { status: "ok"; passages: Passage[] };

const EXAMPLE = "예제 코드\n"; // 서버가 예제 조각 앞에 붙이는 제목 (lesson_search.py)

export function MoreHelp({ find, lessonId, question, error, outside }: Props) {
  const [state, setState] = useState<State>({ status: "idle" });
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  const open = async () => {
    const controller = new AbortController();
    request.current = controller;
    setState({ status: "loading" });
    try {
      const { passages } = await find({ lesson_id: lessonId, input: question, error, independent: false }, controller.signal);
      if (!controller.signal.aborted) setState({ status: "ok", passages });
    } catch (error) {
      if (!controller.signal.aborted) setState({ status: "error", message: learningNotice(error) });
    }
  };

  if (state.status === "ok") {
    return (
      <div className="passages" role="region" aria-label="단원에서 찾은 내용">
        {state.passages.map((passage) => (
          <article key={passage.lesson_id ?? passage.title} className="passages__item">
            <p className="chat__meta">
              <span className="badge prepared">{passage.kind === "error" ? "오류 설명" : "단원 원문"}</span>
              <span>
                {passage.kind === "error" ? passage.title : `출처: 「${passage.title}」 ${passage.current ? "(지금 단원)" : "(다른 단원)"}`}
              </span>
            </p>
            {passage.text.startsWith(EXAMPLE) ? (
              <pre className="code-sample">{passage.text.slice(EXAMPLE.length)}</pre>
            ) : (
              <p className="chat__text">
                <InlineCode text={passage.text} />
              </p>
            )}
          </article>
        ))}
      </div>
    );
  }
  return (
    <div className="passages__ask">
      {state.status === "error" && <p role="alert">{state.message ?? "단원 내용을 찾지 못했습니다. 다시 눌러 주세요."}</p>}
      <button type="button" className="small" onClick={open} disabled={state.status === "loading"}>
        {state.status === "loading" ? "단원에서 찾는 중…" : outside ? "그래도 가까운 단원 글 보기" : "더 도움받기"}
      </button>
    </div>
  );
}
