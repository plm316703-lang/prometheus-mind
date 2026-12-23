// 튜터·AI 학생과의 대화 상태를 다루는 훅
// 큰 흐름: 보내기 → 학습자 메시지를 목록에 넣음 → 튜터 요청(AbortController 하나) → 생각 중(경과 초 표시)
//   - 답이 오면: 출처 배지(로컬 AI · 제안 / 사전 작성)와 함께 넣는다
//   - 15초 안에 답이 없으면: 요청을 끊고 미리 써 둔 글(fallback)을 "사전 작성"으로 넣는다
//   - 취소를 누르면: 요청을 끊고 아무것도 넣지 않는다
//   - 화면을 떠나면(단계 이동·독립 수행 시작으로 패널이 사라지면): 요청을 끊는다
// 늦게 도착한 답은 버린다: 요청마다 번호(token)를 주고, 지금 번호와 다르면 무시한다
// api.ts의 requestJson은 끊긴 요청도 일반 Error(서버 응답 없음)로 바꿔 던지므로,
//   오류 종류가 아니라 "이 요청을 우리가 끊었는가(signal.aborted)"로 판단해 오류를 보여 주지 않는다
import { learningNotice } from "../api";
import { useCallback, useEffect, useRef, useState } from "react";
import { TUTOR_FALLBACK_MS, TUTOR_INPUT_MAX, messageSource } from "../services/tutorClient";
import type { ChatMessage, TutorClient } from "../services/tutorClient";
import type { TutorResponse } from "../types";

interface Options {
  client: TutorClient | null; // null = 로컬 AI 연결 안 됨 → 바로 미리 써 둔 글을 쓴다
  role: "tutor" | "student";
  lessonId: string;
  code?: string; // 학습자의 지금 코드. 보낸 순간의 코드를 함께 보낸다
  error?: string; // 방금 실행에서 난 오류
  speaker: "tutor" | "student"; // 답하는 쪽 이름표
  fallback: () => string; // 미리 써 둔 글을 하나 꺼내 주는 함수 (힌트는 부를 때마다 다음 것)
  initial?: ChatMessage[]; // 처음부터 보여 줄 메시지 (예: AI 학생의 사전 작성 질문)
  onResponse?: (response: TutorResponse) => void; // 받은 답(사전 작성으로 바뀐 것 포함)을 부모에게 알린다 (시도 기록의 ai_sources)
}

export interface Thinking {
  startedAt: number;
  elapsed: number; // 초
}


export function useTutorChat({ client, role, lessonId, code, error, speaker, fallback, initial = [], onResponse }: Options) {
  const [rejected, setRejected] = useState<{ input: string; reason: string }>();
  const [messages, setMessages] = useState<ChatMessage[]>(initial);
  const [thinking, setThinking] = useState<Thinking | null>(null);
  const nextId = useRef(initial.length + 1);
  const token = useRef(0); // 지금 기다리는 요청 번호. 끊거나 새로 보내면 바뀐다
  const controller = useRef<AbortController | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const fallbackRef = useRef(fallback);

  const onResponseRef = useRef(onResponse);
  onResponseRef.current = onResponse;

  const push = useCallback((message: Omit<ChatMessage, "id">) => {
    setMessages((list) => [...list, { ...message, id: nextId.current++ }]);
  }, []);

  // 지금 요청을 끊는다. 번호를 바꿔서 늦게 온 답도 버려지게 한다
  const abortCurrent = useCallback(() => {
    token.current += 1;
    controller.current?.abort();
    controller.current = null;
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    setThinking(null);
  }, []);

  // 미리 써 둔 글을 "사전 작성" 메시지로 넣는다
  const pushPrepared = useCallback(
    (note: string) => {
      const text = fallbackRef.current();
      push({ speaker, source: "prepared", text, model: null, note });
      onResponseRef.current?.({ source: "hint", text, model: null });
    },
    [push, speaker],
  );

  const send = useCallback(
    (rawInput: string) => {
      const input = rawInput.trim().slice(0, TUTOR_INPUT_MAX);
      if (!input) return;
      setRejected(undefined);
      fallbackRef.current = fallback; // 보낸 시점의 그림을 기준으로 질문한다.
      abortCurrent(); // 이전 요청이 남아 있으면 끊는다
      push({ speaker: "learner", source: "learner", text: input, model: null });

      if (!client) {
        pushPrepared("로컬 AI가 연결되지 않아 사전 작성 내용을 보여 드립니다.");
        return;
      }

      const mine = ++token.current;
      const abort = new AbortController();
      controller.current = abort;
      setThinking({ startedAt: Date.now(), elapsed: 0 });

      // 15초가 지나면 요청을 끊고 미리 써 둔 글로 바꾼다 (서버도 15초에 hint를 준다. 먼저 오는 쪽을 쓴다)
      timer.current = setTimeout(() => {
        if (token.current !== mine) return;
        abortCurrent();
        pushPrepared(`로컬 AI가 ${TUTOR_FALLBACK_MS / 1000}초 안에 답하지 않아 사전 작성 내용을 보여 드립니다.`);
      }, TUTOR_FALLBACK_MS);

      client({ role, lesson_id: lessonId, input, code: code?.slice(0, TUTOR_INPUT_MAX), error, independent: false }, abort.signal)
        .then((response) => {
          if (token.current !== mine || abort.signal.aborted) return; // 늦게 온 답 → 버림
          abortCurrent();
          // 서버가 로컬 AI 대신 사전 작성 글(hint)로 답했으면: 서버는 늘 "첫" 힌트를 주므로,
          // 화면이 가진 "다음" 사전 작성 글로 바꿔 보여 준다 (같은 힌트가 되풀이되지 않고, 연 힌트로도 기록된다)
          if (response.source === "hint") {
            pushPrepared("이번에는 사전 작성 내용을 보여 드립니다.");
            return;
          }
          // 단원에 없는 질문: 서버가 미리 써 둔 안내다. 힌트를 쓰지 않고, 받은 답 기록(onResponse)에도 넣지 않는다
          if (response.source === "outside") {
            push({ speaker, source: "prepared", text: response.text, model: null, outside: true });
            return;
          }
          push({ speaker, source: messageSource(response), text: response.text, model: response.model });
          onResponseRef.current?.(response);
        })
        .catch((error) => {
          if (token.current !== mine || abort.signal.aborted) return; // 우리가 끊은 요청 → 조용히 끝
          abortCurrent();
          const reason = learningNotice(error);
          if (reason) {
            setRejected({ input: rawInput, reason });
            return;
          }
          pushPrepared("로컬 AI 요청이 실패해 사전 작성 내용을 보여 드립니다.");
        });
    },
    [abortCurrent, client, code, error, fallback, lessonId, push, pushPrepared, role, speaker],
  );

  // 생각 중일 때 1초마다 경과 시간을 늘린다
  useEffect(() => {
    if (!thinking) return;
    const tick = setInterval(() => {
      setThinking((t) => (t ? { ...t, elapsed: Math.floor((Date.now() - t.startedAt) / 1000) } : t));
    }, 1000);
    return () => clearInterval(tick);
  }, [thinking?.startedAt]); // 새 요청이 시작될 때만 타이머를 다시 건다

  // 화면에서 사라지면(단계 이동, 독립 수행 시작) 기다리던 요청을 끊는다
  useEffect(() => abortCurrent, [abortCurrent]);

  return { messages, rejected, thinking, send, cancel: abortCurrent };
}
