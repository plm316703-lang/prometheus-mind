// 테스트 공용 도우미: 가짜 API(fetch), 라우터·서비스로 감싼 렌더링, 움직임 줄이기 흉내
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";
import { DISCONNECTED, ServicesProvider } from "../services";
import type { LessonServices } from "../services";
import type { LearningRecord } from "../types";

// 주소마다 [상태 코드, 본문]을 돌려주는 가짜 fetch. 모르는 주소는 404
export function mockApi(routes: Record<string, [number, unknown]>) {
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    const [status, body] = routes[url] ?? [404, { detail: `없는 주소: ${url}` }];
    return new Response(JSON.stringify(body), { status });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

// 주소 path에서 시작하는 화면을 그린다 (서비스 기본값: 아무것도 연결 안 됨)
export function renderAt(path: string, ui: ReactNode, services: Partial<LessonServices> = {}) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ServicesProvider value={{ ...DISCONNECTED, ...services }}>{ui}</ServicesProvider>
    </MemoryRouter>,
  );
}

// 운영체제의 "움직임 줄이기" 설정을 흉내 낸다
export function stubReducedMotion(reduce: boolean) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      matches: reduce && query.includes("reduce"),
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    })),
  );
}

export function makeRecord(overrides: Partial<LearningRecord> = {}): LearningRecord {
  return {
    id: "11111111-1111-4111-8111-111111111111",
    schema_version: 4,
    revision: 1,
    created_at: "2026-12-10T10:00:00+09:00",
    topic: "기본 주제",
    source_note: "",
    questions: [{ question: "질문", answer: "설명", feedback: "피드백", written_by: null }],
    exercise: { task: "과제", expected: "기대", result: "pass", note: "메모" },
    reviews: [],
    open_questions: [],
    opened_helps: [],
    case: null,
    ...overrides,
  };
}
