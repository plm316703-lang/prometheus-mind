// 개발·테스트용 모의(mock) 튜터. api.ts의 askTutor(body, signal)와 같은 모양(TutorClient)이다.
// 로컬 AI(Ollama)를 흉내 내어 source "ollama"로 답한다. model 이름에 "mock"을 넣어 진짜 AI 답과 구분한다.
// 앱에서는 VITE_PROMETHEUS_MOCKS=1 일 때만 쓰인다 (services/index.tsx). 화면에는 "개발용 모의 응답" 띠가 함께 보인다.
import type { TutorClient } from "../services/tutorClient";
import type { TutorRequest, TutorResponse } from "../types";

// 역할별로 미리 정해 둔 모의 답 (실제 AI가 아니다)
function mockReply(body: TutorRequest): string {
  if (body.role === "student") {
    return "아, 그러면 =는 '같다'가 아니라 '오른쪽을 계산해서 왼쪽에 넣는다'는 뜻이군요. 그럼 count = count + 2를 두 번 쓰면 count는 얼마가 되나요?";
  }
  return "지금 코드에서 따옴표로 감싼 값과 감싸지 않은 값이 어떻게 다르게 출력되는지 먼저 살펴보면 어떨까요? (제안)";
}

export interface MockTutorOptions {
  delayMs?: number; // 답이 오기까지 걸리는 시간
}

export function createMockTutor({ delayMs = 1200 }: MockTutorOptions = {}): TutorClient {
  return (body, signal) =>
    new Promise<TutorResponse>((resolve, reject) => {
      if (body.independent) {
        // 실제 서버도 독립 수행 중 요청은 403으로 거부한다
        reject(new Error("독립 수행 중에는 튜터를 부를 수 없습니다. (HTTP 403)"));
        return;
      }
      const timer = setTimeout(
        () => resolve({ source: "ollama", text: mockReply(body), model: "mock-dev" }),
        delayMs,
      );
      // 취소 버튼(AbortController)을 누르면 기다리지 않고 바로 끝낸다
      signal?.addEventListener("abort", () => {
        clearTimeout(timer);
        reject(new DOMException("취소했습니다.", "AbortError"));
      });
    });
}

export const mockTutor: TutorClient = createMockTutor();
