// 튜터(로컬 AI) 요청 함수의 모양과, 화면에 보여 줄 메시지 모양
// 요청·응답 타입(TutorRequest·TutorResponse)은 types.ts(계약)에 있고, 실제 함수는 api.ts의 askTutor다.
import type { OutsideNotice, PassageRequest, PassageResponse, TutorRequest, TutorResponse } from "../types";

// askTutor와 같은 모양의 함수
export type TutorClient = (body: TutorRequest, signal?: AbortSignal) => Promise<TutorResponse | OutsideNotice>;

// 「더 도움받기」: 질문과 관련 있는 단원 원문을 찾는 함수 (api.ts의 findPassages와 같은 모양)
export type PassageFinder = (body: PassageRequest, signal?: AbortSignal) => Promise<PassageResponse>;

export const TUTOR_INPUT_MAX = 4000; // 계약: 보낼 수 있는 글자 수
export const TUTOR_FALLBACK_MS = 15_000; // 이 시간 안에 답이 없으면 미리 써 둔 글로 바꾼다 (서버도 15초)

// ---- 화면 메시지 (화면 전용) ----
// source는 "누가 만든 글인가"이다. 모든 AI·사전 작성 메시지에는 출처 배지를 붙인다 (헌장 3항: AI 판단은 제안으로 표시)
export type MessageSource = "local-ai" | "prepared" | "learner";

export interface ChatMessage {
  id: number;
  speaker: "learner" | "tutor" | "student";
  source: MessageSource;
  text: string;
  model: string | null;
  outside?: boolean; // 단원에 없는 질문이라는 안내인가
  note?: string; // 화면 안내 (예: "15초 안에 답이 없어 사전 작성 내용으로 바꿨습니다"). 본문과 따로 보여 준다
}

// 배지 글자. 화면과 테스트가 같은 글자를 쓰도록 한곳에 둔다
export const SOURCE_LABELS: Record<Exclude<MessageSource, "learner">, string> = {
  "local-ai": "로컬 AI · 제안",
  prepared: "사전 작성",
};

// 서버 응답의 source를 화면 메시지 source로 바꾼다 (ollama·lmstudio = 로컬 AI, hint = 사전 작성)
export function messageSource(response: TutorResponse): MessageSource {
  return response.source === "hint" ? "prepared" : "local-ai";
}
