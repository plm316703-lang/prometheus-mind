// 새로 공부하기·복습하기·"밀림" 표시 테스트: 실제 서버 대신 가짜 fetch를 쓴다
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { ReviewList } from "./components/ReviewList";
import { ReviewView } from "./components/ReviewView";
import { StudyView } from "./components/StudyView";
import { isOverdue } from "./schedule";
import type { Case, LearningRecord } from "./types";

const sampleCase: Case = {
  id: "review-today",
  version: 1,
  title: "오늘 복습할 기록 고르기",
  authors: [{ type: "human", name: "tester", did: "작성" }],
  problem: {
    today: "2026-12-10",
    rule: "복습은 1·3·7일 뒤에 한다.",
    records: [{ name: "A", studied_on: "2026-12-08", done_days: [] }],
    questions: [{ question: "무엇이 나와야 할까요?", written_by: [{ type: "human", name: "tester", did: "질문" }] }],
  },
  answer: [{ record: "정답-기록-이름", days: [1] }],
  helps: ["first", "second"].map((id) => ({
    id,
    kind: "criterion" as const,
    text: `${id}-본문`,
    back_to_case: "돌아가기",
    example: null,
    written_by: [],
    source: { title: "t", url: "docs/MVP.md" },
  })),
};

const sampleRecord: LearningRecord = {
  id: "11111111-1111-4111-8111-111111111111",
  schema_version: 4,
  revision: 1,
  created_at: "2020-01-01T10:00:00+09:00", // 아주 옛날 → 1일 차는 밀린 복습
  topic: "복습 주제",
  source_note: "",
  questions: [{ question: "지난 질문", answer: "지난-설명-숨김", feedback: "지난-피드백-숨김", written_by: null }],
  exercise: { task: "함수 작성", expected: "A의 [1]", result: "pass", note: "풀이-메모-숨김" },
  reviews: [],
  open_questions: [],
  opened_helps: [],
  case: null,
};

// 주소마다 [상태 코드, 본문]을 돌려주는 가짜 fetch. 보낸 요청은 calls에 남는다
function mockApi(routes: Record<string, [number, unknown]>) {
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    const [status, body] = routes[url];
    return new Response(JSON.stringify(body), { status });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("새로 공부하기", () => {
  it("도움은 연 것만 보이고, 연 순서대로 POST /api/records에 담긴다", async () => {
    const saved = { ...sampleRecord, id: "saved-id" };
    const fetchMock = mockApi({
      "/api/cases/review-today": [200, sampleCase],
      "/api/records": [201, saved],
    });
    const onSaved = vi.fn();
    render(<StudyView onSaved={onSaved} onCancel={() => {}} />);

    await screen.findByText("무엇이 나와야 할까요?", { exact: false });
    // 열기 전: 도움 본문과 정답은 보이지 않는다
    expect(screen.queryByText("first-본문")).toBeNull();
    expect(screen.queryByText(/정답-기록-이름/)).toBeNull();

    // second를 먼저, first를 나중에 연다
    fireEvent.click(screen.getByRole("button", { name: /second/ }));
    expect(screen.getByText("second-본문")).toBeTruthy();
    expect(screen.queryByText("first-본문")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /first/ }));

    fireEvent.change(screen.getByLabelText(/내 설명/), { target: { value: "A의 1일 차" } });
    fireEvent.click(screen.getByLabelText("pass"));
    fireEvent.click(screen.getByRole("button", { name: "기록 저장하기" }));

    await vi.waitFor(() => expect(onSaved).toHaveBeenCalledWith(saved));
    const [, init] = fetchMock.mock.calls.find(([url]) => url === "/api/records")!;
    const body = JSON.parse(init!.body as string);
    expect(body.opened_helps).toEqual(["second", "first"]);
    expect(body.questions[0].answer).toBe("A의 1일 차");
    expect(body.exercise.result).toBe("pass");
    expect(body.case).toEqual({ id: "review-today", version: 1 });
  });

  it("저장이 400이면 서버 문구를 보여 주고 화면에 머문다", async () => {
    mockApi({
      "/api/cases/review-today": [200, sampleCase],
      "/api/records": [400, { detail: "사례 버전이 현재 사례와 다릅니다." }],
    });
    const onSaved = vi.fn();
    render(<StudyView onSaved={onSaved} onCancel={() => {}} />);
    await screen.findByText("무엇이 나와야 할까요?", { exact: false });
    fireEvent.click(screen.getByLabelText("fail"));
    fireEvent.click(screen.getByRole("button", { name: "기록 저장하기" }));

    expect((await screen.findByRole("alert")).textContent).toBe("사례 버전이 현재 사례와 다릅니다. (HTTP 400)");
    expect(onSaved).not.toHaveBeenCalled();
  });
});

describe("복습하기", () => {
  it("결과를 내기 전에는 지난 설명·피드백·풀이 메모를 숨기고, 낸 뒤에 보여 준다", async () => {
    const updated = { ...sampleRecord, reviews: [{ day: 1, done_at: "2026-12-20T10:00:00+09:00", result: "pass" }] };
    const fetchMock = mockApi({ [`/api/records/${sampleRecord.id}/reviews`]: [201, updated] });
    render(<ReviewView record={sampleRecord} day={1} onHome={() => {}} />);

    // 제출 전: 질문과 과제·통과 기준만 보인다
    expect(screen.getByText("지난 질문")).toBeTruthy();
    expect(screen.getByText("함수 작성")).toBeTruthy();
    expect(screen.getByText("A의 [1]")).toBeTruthy();
    expect(screen.queryByText(/지난-설명-숨김/)).toBeNull();
    expect(screen.queryByText(/지난-피드백-숨김/)).toBeNull();
    expect(screen.queryByText(/풀이-메모-숨김/)).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /^pass/ }));

    expect(await screen.findByText(/지난-설명-숨김/)).toBeTruthy();
    expect(screen.getByText(/지난-피드백-숨김/)).toBeTruthy();
    expect(screen.getByText(/풀이-메모-숨김/)).toBeTruthy();
    const [, init] = fetchMock.mock.calls[0];
    expect(JSON.parse(init!.body as string)).toEqual({ day: 1, result: "pass" });
    expect(new Headers(init!.headers).get("If-Match")).toBe('"1"');
  });

  it("400이면 서버 문구를 보여 주고 지난 설명은 계속 숨긴다", async () => {
    mockApi({ [`/api/records/${sampleRecord.id}/reviews`]: [400, { detail: "이미 기록된 복습 차수입니다." }] });
    render(<ReviewView record={sampleRecord} day={1} onHome={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: /^fail/ }));

    expect((await screen.findByRole("alert")).textContent).toBe("이미 기록된 복습 차수입니다. (HTTP 400)");
    expect(screen.queryByText(/지난-설명-숨김/)).toBeNull();
  });

  it("질문이 없고 과제만 있으면 과제·통과 기준을 보여 주고, 풀이 메모는 결과를 낸 뒤에 보여 준다", async () => {
    // 질문 글이 빈 칸인 옛 기록도 "질문 없음"으로 본다
    const record: LearningRecord = {
      ...sampleRecord,
      questions: [{ question: "  ", answer: "빈-질문-설명", feedback: "", written_by: null }],
    };
    const updated = { ...record, reviews: [{ day: 1, done_at: "2026-12-20T10:00:00+09:00", result: "fail" }] };
    mockApi({ [`/api/records/${record.id}/reviews`]: [201, updated] });
    render(<ReviewView record={record} day={1} onHome={() => {}} />);

    // 제출 전: "질문이 없습니다" 대신 과제와 통과 기준이 보이고, 결과 버튼은 누를 수 있다
    expect(screen.queryByText(/질문이 없습니다/)).toBeNull();
    expect(screen.getByText("함수 작성")).toBeTruthy();
    expect(screen.getByText("A의 [1]")).toBeTruthy();
    expect(screen.queryByText(/풀이-메모-숨김/)).toBeNull();
    expect(screen.queryByText(/빈-질문-설명/)).toBeNull();
    const failButton = screen.getByRole("button", { name: /^fail/ }) as HTMLButtonElement;
    expect(failButton.disabled).toBe(false);

    fireEvent.click(failButton);
    expect(await screen.findByText(/풀이-메모-숨김/)).toBeTruthy();
  });

  it("질문도 과제도 없으면 이유를 보여 주고 pass/fail/skip 버튼을 막는다", () => {
    // 옛 기록처럼 questions 칸이 없고, exercise 글자가 모두 빈 칸인 경우
    const record = {
      ...sampleRecord,
      questions: undefined,
      exercise: { task: "", expected: " ", result: "pass", note: "풀이-메모-숨김" },
    } as unknown as LearningRecord;
    const fetchMock = mockApi({});
    render(<ReviewView record={record} day={1} onHome={() => {}} />);

    expect(screen.getByRole("note").textContent).toContain("결과를 남길 수 없습니다");
    for (const name of [/^pass/, /^fail/, /^skip/]) {
      const button = screen.getByRole("button", { name }) as HTMLButtonElement;
      expect(button.disabled).toBe(true);
      fireEvent.click(button);
    }
    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.queryByText(/풀이-메모-숨김/)).toBeNull();
    // 홈으로 버튼은 그대로 쓸 수 있다
    expect((screen.getByRole("button", { name: "홈으로" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("질문이 없고 과제에 통과 기준(expected)만 있으면 버튼을 막고 요청을 보내지 않는다", () => {
    const record: LearningRecord = {
      ...sampleRecord,
      questions: [],
      exercise: { task: "  ", expected: "42", result: "pass", note: "풀이-메모-숨김" },
    };
    const fetchMock = mockApi({});
    render(<ReviewView record={record} day={1} onHome={() => {}} />);

    expect(screen.getByRole("note").textContent).toContain("결과를 남길 수 없습니다");
    for (const name of [/^pass/, /^fail/, /^skip/]) {
      const button = screen.getByRole("button", { name }) as HTMLButtonElement;
      expect(button.disabled).toBe(true);
      fireEvent.click(button);
    }
    expect(fetchMock).toHaveBeenCalledTimes(0);
  });

  it("질문이 없고 과제(task)만 있고 통과 기준이 비어 있으면 과제를 보여 주고 버튼을 누를 수 있다", () => {
    const record: LearningRecord = {
      ...sampleRecord,
      questions: [],
      exercise: { task: "함수 작성", expected: "", result: "pass", note: "풀이-메모-숨김" },
    };
    render(<ReviewView record={record} day={1} onHome={() => {}} />);

    expect(screen.getByText("함수 작성")).toBeTruthy();
    expect(screen.queryByText(/통과 기준:/)).toBeNull();
    // "다시 풀 내용이 없다"는 안내가 없어야 한다.
    // (role="note" 전체로 찾으면 안 된다: 코드 편집기를 늦게 불러오는(lazy) 편집기 안내문도 note라서,
    //  앞 테스트가 편집기를 이미 불러왔는지에 따라 결과가 바뀌었다 — 가끔 실패하던 원인, 2026-12-21)
    expect(screen.queryByText(/다시 풀 내용/)).toBeNull();
    for (const name of [/^pass/, /^fail/, /^skip/]) {
      expect((screen.getByRole("button", { name }) as HTMLButtonElement).disabled).toBe(false);
    }
  });

  it("통과 기준이 비어 있으면 기준과 비교하라는 안내 대신 과제대로 되는지 확인하라고 안내한다", () => {
    const record: LearningRecord = {
      ...sampleRecord,
      exercise: { task: "함수 작성", expected: " ", result: "pass", note: "" },
    };
    render(<ReviewView record={record} day={1} onHome={() => {}} />);

    expect(screen.getByText("함수 작성")).toBeTruthy();
    expect(screen.queryByText(/통과 기준/)).toBeNull();
    expect(screen.getByText(/과제가 요구한 대로 동작하는지/)).toBeTruthy();
  });

  it("진짜 질문이 있고 task가 비어 있어도 지난 풀이 메모는 결과를 낸 뒤에 보여 준다", async () => {
    const record: LearningRecord = {
      ...sampleRecord,
      exercise: { task: "", expected: "42", result: "pass", note: "빈과제-풀이-메모" },
    };
    const updated = { ...record, reviews: [{ day: 1, done_at: "2026-12-20T10:00:00+09:00", result: "pass" }] };
    mockApi({ [`/api/records/${record.id}/reviews`]: [201, updated] });
    render(<ReviewView record={record} day={1} onHome={() => {}} />);

    // 제출 전: 질문만 보이고 과제 칸·메모는 숨긴다
    expect(screen.getByText("지난 질문")).toBeTruthy();
    expect(screen.queryByText(/빈과제-풀이-메모/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^pass/ }));

    // 제출 뒤: 지난 설명·피드백·풀이 메모가 모두 열린다
    expect(await screen.findByText(/빈과제-풀이-메모/)).toBeTruthy();
    expect(screen.getByText(/지난-설명-숨김/)).toBeTruthy();
    expect(screen.getByText(/지난-피드백-숨김/)).toBeTruthy();
  });

  it("진짜 질문이 있으면 질문 글이 빈 질문도 예전처럼 보이고, 그 지난 설명은 결과를 낸 뒤에 열린다", async () => {
    const record: LearningRecord = {
      ...sampleRecord,
      questions: [
        ...sampleRecord.questions,
        { question: "", answer: "빈-질문-설명", feedback: "", written_by: null },
      ],
    };
    const updated = { ...record, reviews: [{ day: 1, done_at: "2026-12-20T10:00:00+09:00", result: "pass" }] };
    mockApi({ [`/api/records/${record.id}/reviews`]: [201, updated] });
    render(<ReviewView record={record} day={1} onHome={() => {}} />);

    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    expect(screen.queryByText(/빈-질문-설명/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^pass/ }));
    expect(await screen.findByText(/빈-질문-설명/)).toBeTruthy();
  });

  it("질문도 없고 exercise가 null이어도 화면이 깨지지 않고 버튼을 막는다", () => {
    const record: LearningRecord = { ...sampleRecord, questions: [], exercise: null };
    render(<ReviewView record={record} day={3} onHome={() => {}} />);

    expect(screen.getByRole("note").textContent).toContain("결과를 남길 수 없습니다");
    expect((screen.getByRole("button", { name: /^pass/ }) as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("밀림 표시", () => {
  it("예정일이 오늘보다 앞이면 밀림, 오늘이면 밀림이 아니다", () => {
    expect(isOverdue("2026-12-08T23:30:00+09:00", 1, "2026-12-10")).toBe(true); // 예정일 12-09
    expect(isOverdue("2026-12-09T00:10:00+09:00", 1, "2026-12-10")).toBe(false); // 예정일 12-10 = 오늘
    expect(isOverdue("2026-12-30T10:00:00+09:00", 3, "2027-01-02")).toBe(false); // 해가 바뀌어도 12-30 + 3 = 01-02
  });

  it("오늘의 복습 목록에서 밀린 차수에 밀림 표시가 붙는다", async () => {
    mockApi({ "/api/reviews/today": [200, [{ record: sampleRecord, days: [1] }]] });
    render(<ReviewList onStart={() => {}} />);
    const button = await screen.findByRole("button", { name: /1일 차 복습하기/ });
    expect(button.textContent).toContain("밀림");
  });
});
