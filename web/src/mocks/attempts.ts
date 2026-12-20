// 개발용 모의 시도 저장: 아무 데도 저장하지 않고 잠시 뒤 성공을 돌려준다 (VITE_PROMETHEUS_MOCKS=1 일 때만)
import type { AttemptRequest } from "../types";

export function mockSaveAttempt(body: AttemptRequest): Promise<AttemptRequest> {
  return new Promise((resolve) => setTimeout(() => resolve(body), 400));
}
