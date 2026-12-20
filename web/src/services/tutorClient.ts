// 튜터(로컬 AI) 요청의 모양과, 화면에 보여 줄 메시지 모양
// 계약(docs/p0-api.md): api.ts의 askTutor(body, signal) → POST /api/tutor (Codex 담당).
// 아래 TutorRequest·TutorResponse는 계약을 그대로 옮겨 적었다. types.ts에 생기면 그쪽 타입으로 바꾼다.

export interface TutorRequest {
  role: "tutor" | "student"; // tutor = 학습자를 돕는 튜터, student = 학습자가 가르치는 AI 학생
  lesson_id: string;
  input: string; // 학습자가 "보내기"를 누른 현재 글만. 최대 4000자
  independent: boolean; // 독립 수행 중이면 서버가 403으로 거부한다 (화면은 애초에 부르지 않는다)
}

export interface TutorResponse {
  source: "ollama" | "hint"; // ollama = 로컬 AI가 만든 답, hint = 미리 써 둔 힌트·질문
  text: string;
  model: string | null; // hint면 null
}

// askTutor와 같은 모양의 함수
export type TutorClient = (body: TutorRequest, signal?: AbortSignal) => Promise<TutorResponse>;

export const TUTOR_INPUT_MAX = 4000;
export const TUTOR_FALLBACK_MS = 15_000; // 이 시간 안에 답이 없으면 미리 써 둔 힌트로 바꾼다

// ---- 화면 메시지 ----
// source는 "누가 만든 글인가"이다. 모든 AI·사전 작성 메시지에는 출처 배지를 붙인다 (헌장 3항: AI 판단은 제안으로 표시)
export type MessageSource = "local-ai" | "prepared" | "learner";

export interface ChatMessage {
  id: number;
  speaker: "learner" | "tutor" | "student";
  source: MessageSource;
  text: string;
  model: string | null;
  note?: string; // 화면 안내 (예: "15초 안에 답이 없어 사전 작성 힌트로 바꿨습니다"). 메시지 본문과 따로 보여 준다
}

// 배지 글자. 화면과 테스트가 같은 글자를 쓰도록 한곳에 둔다
export const SOURCE_LABELS: Record<Exclude<MessageSource, "learner">, string> = {
  "local-ai": "로컬 AI · 제안",
  prepared: "사전 작성",
};

// 서버 응답의 source를 화면 메시지 source로 바꾼다
export function messageSource(response: TutorResponse): MessageSource {
  return response.source === "ollama" ? "local-ai" : "prepared";
}
