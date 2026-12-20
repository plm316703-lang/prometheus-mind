// 홈 화면 테스트: 실제 서버 대신 fetch를 가짜 응답으로 바꿔서 화면에 무엇이 보이는지 확인한다
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { App } from "./App";
import type { Case } from "./types";

// 테스트용 최소 사례. 정답과 힌트 본문은 화면에 나오면 안 되는 글자로 채운다
const sampleCase: Case = {
  id: "review-today",
  version: 1,
  title: "오늘 복습할 기록 고르기",
  authors: [{ type: "human", name: "tester", did: "작성" }],
  problem: {
    today: "2026-12-10",
    rule: "복습은 1·3·7일 뒤에 한다.",
    records: [{ name: "A", studied_on: "2026-12-08", done_days: [] }],
    questions: [{ question: "오늘 복습 목록에는 무엇이 나와야 할까요?", written_by: [] }],
  },
  answer: [{ record: "정답-기록-이름", days: [1] }],
  helps: [
    {
      id: "overdue",
      kind: "criterion",
      text: "힌트-본문-숨김",
      back_to_case: "돌아가기",
      example: null,
      written_by: [],
      source: { title: "t", url: "u" },
    },
  ],
};

// 주소마다 돌려줄 [상태 코드, 본문]을 받아 가짜 fetch를 설치한다
function mockApi(routes: Record<string, [number, unknown]>) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const [status, body] = routes[url];
      return new Response(JSON.stringify(body), { status });
    }),
  );
}

afterEach(() => {
  cleanup(); // 그린 화면 지우기
  vi.unstubAllGlobals(); // fetch 원래대로
});

describe("홈 화면", () => {
  it("기록이 0건이면 빈 상태 안내와 함께 첫 사례를 보여 준다", async () => {
    mockApi({
      "/api/reviews/today": [200, []],
      "/api/records": [200, []],
      "/api/cases/review-today": [200, sampleCase],
    });
    render(<App />);

    expect(await screen.findByText("오늘 할 복습이 없습니다.")).toBeTruthy();
    expect(await screen.findByText(/아직 저장한 기록이 없습니다/)).toBeTruthy();
    expect(await screen.findByText("오늘 복습할 기록 고르기")).toBeTruthy();
    expect(screen.getByText("오늘 복습 목록에는 무엇이 나와야 할까요?")).toBeTruthy();
    // 사례 보기 단계에서는 정답과 힌트 본문이 보이면 안 된다 (MVP 2장)
    expect(screen.queryByText(/정답-기록-이름/)).toBeNull();
    expect(screen.queryByText(/힌트-본문-숨김/)).toBeNull();
  });

  it("500 오류면 서버가 보낸 정해 둔 문구를 그대로 보여 준다", async () => {
    const detail = "기록 파일이 손상되어 읽을 수 없습니다. 원본 파일은 바꾸지 않았습니다.";
    mockApi({
      "/api/reviews/today": [500, { detail }],
      "/api/records": [500, { detail }],
      "/api/cases/review-today": [200, sampleCase],
    });
    render(<App />);

    const alerts = await screen.findAllByRole("alert");
    expect(alerts).toHaveLength(2);
    for (const alert of alerts) expect(alert.textContent).toBe(`${detail} (HTTP 500)`);
  });
});
