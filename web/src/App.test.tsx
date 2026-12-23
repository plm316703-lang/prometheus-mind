// 주소별 화면과 홈 화면 테스트: 실제 서버 대신 fetch를 가짜 응답으로 바꿔서 화면에 무엇이 보이는지 확인한다
import { afterEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { getJson, postJson } from "./api";
import { App } from "./App";
import { JourneyMap } from "./home/JourneyMap";
import { PYTHON_COURSE } from "./content/course";
import { makeRecord, mockApi, renderAt, stubReducedMotion } from "./test/helpers";
import type { Attempt, Case } from "./types";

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

const records = [
  makeRecord({
    id: "a",
    topic: "변수 정리",
    created_at: "2026-12-08T10:00:00+09:00",
    open_questions: ["=는 왜 같다가 아닐까?"],
    case: { id: "review-today", version: 1 },
  }),
  makeRecord({ id: "b", topic: "복습 고르기", created_at: "2026-12-09T10:00:00+09:00", case: { id: "review-today", version: 1 } }),
  makeRecord({ id: "c", topic: "변수 정리", created_at: "2026-12-10T10:00:00+09:00" }),
];

// 테스트용 단원 시도 한 건 (마무리에서 질문 하나를 남겼다)
const attempt: Attempt = {
  id: "t1",
  lesson_id: "variables",
  lesson_version: 1,
  code: 'print("hi")',
  failures: ["SyntaxError"],
  output: "hi\n",
  explanation_before: "",
  explanation_after: "",
  helps: ["hint:1"],
  ai_sources: [
    { source: "hint", text: "튜터 힌트", model: null },
    { source: "lmstudio", text: "학생 질문", model: "test-model" },
  ],
  independent_code: "",
  independent_output: "",
  independent_result: "pass",
  open_questions: ["문자열과 숫자를 더하면?", "  "],
  schema_version: 1,
  created_at: "2026-12-20T12:00:00Z",
};

afterEach(() => {
  cleanup(); // 그린 화면 지우기
  vi.unstubAllGlobals(); // fetch·matchMedia 원래대로
});

describe("로그인과 성장 화면", () => {
  it("로그인한 사용자는 기록이 없어도 학습 홈에서 시작한다", async () => {
    mockApi({
      "/api/auth/me": [200, { email: "learner@example.com" }],
      "/api/records": [200, []], "/api/attempts": [200, []], "/api/reviews/today": [200, []],
    });
    renderAt("/", <App />);
    expect(await screen.findByText("오늘의 학습")).toBeTruthy();
    expect(screen.getByRole("button", { name: "내 계정" })).toBeTruthy();
  });

  it("통과 비율에서 미시도와 건너뜀을 제외하고 실제 실패 기록을 연다", async () => {
    const done_at = attempt.created_at;
    mockApi({ ...ME,
      "/api/attempts": [200, [attempt, {...attempt, id:"t2", failures:[], independent_result:"untried"}]],
      "/api/records": [200, [makeRecord({ reviews: [
        {day:1, done_at, result:"skip"}, {day:3, done_at, result:"fail"}
      ] })]],
    });
    renderAt("/growth", <App />);
    expect((await screen.findByText("독립 수행 통과", {selector:"section"})).textContent).toContain("1 / 1");
    expect(screen.getByText("복습 통과").textContent).toContain("0 / 1");
    fireEvent.click(screen.getByRole("link", { name:"실패 기록" }));
    expect(await screen.findByText("SyntaxError")).toBeTruthy();
  });

  it("복습 메뉴에서도 질문의 답을 노출하지 않는다", async () => {
    mockApi({ ...ME, "/api/reviews/today": [200, [{ record: records[0], days:[1] }]]});
    renderAt("/review", <App />);
    expect(await screen.findByRole("button", { name:/혼자 다시 풀기/ })).toBeTruthy();
    expect(screen.queryByText(/지난 풀이 메모/)).toBeNull();
  });
});

// 개인 홈은 로그인한 사람에게만 보인다 (로그인 안 하면 소개 화면)
const ME: Record<string, [number, unknown]> = { "/api/auth/me": [200, { email: "learner@example.com" }] };

describe("홈 화면", () => {
  it("첫 방문(기록 0건)이면 철학과 첫 단원 링크를 보여 준다", async () => {
    mockApi({ "/api/auth/me": [401, {}], "/api/records": [200, []] });
    renderAt("/", <App />);

    expect(await screen.findByRole("heading", { level: 1, name: "함께 배우고, 스스로 해내는 힘." })).toBeTruthy();
    expect(screen.getByRole("link", { name: "파이썬 시작하기" }).getAttribute("href")).toBe("/learn/variables");
    expect(screen.queryByText("오늘의 복습")).toBeNull(); // 돌아온 학습자 화면 조각은 없다
    expect(screen.getByTestId("embers")).toBeTruthy(); // 움직임 줄이기가 꺼져 있으면 불씨를 그린다
  });

  it("푸터의 자료와 참여 링크 12개가 프로젝트 GitHub로 연결된다", async () => {
    mockApi({ "/api/auth/me": [401, {}], "/api/records": [200, []], "/api/attempts": [200, []] });
    renderAt("/", <App />);
    const footer = within(await screen.findByRole("navigation", { name: "GitHub 프로젝트 자료" }));
    const links = footer.getAllByRole("link");
    expect(links).toHaveLength(12);
    for (const link of links) {
      const url = new URL((link as HTMLAnchorElement).href);
      expect(url.origin).toBe("https://github.com");
      expect(url.pathname.split("/").slice(1, 3)).toEqual(["plm316703-lang", "prometheus-mind"]);
    }
    for (const [name, title] of [["오류 제보", "[오류]"], ["아이디어 제안", "[제안]"]]) {
      const issue = new URL((footer.getByRole("link", { name }) as HTMLAnchorElement).href);
      expect(issue.pathname.endsWith("/issues/new")).toBe(true);
      expect(issue.searchParams.get("title")?.trim()).toBe(title);
    }
  });

  it("개인정보처리방침은 로그인하지 않아도 어느 화면에서나 볼 수 있다", async () => {
    mockApi({ "/api/auth/me": [401, {}], "/api/records": [200, []], "/api/attempts": [200, []] });
    renderAt("/learn", <App />);
    fireEvent.click(await screen.findByRole("link", { name: "개인정보처리방침" }));
    expect(await screen.findByRole("heading", { name: "개인정보처리방침" })).toBeTruthy();
    expect(screen.getByText(/아직 확정하지 않은 초안/)).toBeTruthy();
  });

  it("시연 그래프는 복습과 첫 풀이, 받은 도움을 구분한다", async () => {
    mockApi({ "/api/auth/me": [401, {}], "/api/records": [200, []], "/api/attempts": [200, []] });
    renderAt("/", <App />);
    const chart = within(await screen.findByRole("figure"));
    expect(chart.getByText(/시연 데이터/)).toBeTruthy();
    expect(chart.getByText("2 / 3")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "받은 도움" }));
    expect(chart.getAllByText("2개")).toHaveLength(2);
    fireEvent.click(screen.getByRole("button", { name: "첫 풀이" }));
    expect(chart.getAllByText("2 / 4")).toHaveLength(2);
  });

  it("로그인하지 않았으면 기록이 있어도 소개 화면을 보여 준다", async () => {
    mockApi({ "/api/auth/me": [401, {}], "/api/records": [200, records], "/api/reviews/today": [200, []] });
    renderAt("/", <App />);
    expect(await screen.findByRole("heading", { level: 1, name: "함께 배우고, 스스로 해내는 힘." })).toBeTruthy();
    expect(screen.queryByText("오늘의 학습")).toBeNull();
  });

  it("로그인했으면 이어서 학습·오늘의 복습·학습 여정·최근 기록·미해결 질문을 보여 준다", async () => {
    mockApi({
      ...ME, "/api/attempts": [200, []],
      "/api/records": [200, records],
      "/api/reviews/today": [200, [{ record: records[0], days: [1] }]],
    });
    renderAt("/", <App />);

    expect(await screen.findByText("오늘의 학습")).toBeTruthy();
    expect(screen.getByRole("link", { name: "이어서 학습하기" })).toBeTruthy();
    expect(await screen.findByRole("button", { name: /1일 차 복습하기/ })).toBeTruthy();
    expect(screen.getByText("=는 왜 같다가 아닐까?")).toBeTruthy();
    // 학습 여정의 별 = 실제 기록 하나하나 (날짜순으로 잇는다, 지어낸 별 없음)
    expect(screen.getAllByTestId("star")).toHaveLength(records.length);
    expect(screen.queryByRole("heading", { name: "함께 배우고, 스스로 해내는 힘." })).toBeNull();
  });

  it("이어서 학습하기는 마지막에 시도한 단원으로 간다", async () => {
    const last = { ...attempt, id: "t9", lesson_id: "conditionals", created_at: "2099-01-01T00:00:00Z" };
    mockApi({ ...ME, "/api/records": [200, records], "/api/attempts": [200, [attempt, last]], "/api/reviews/today": [200, []] });
    renderAt("/", <App />);
    const link = await screen.findByRole("link", { name: "이어서 학습하기" });
    expect(link.getAttribute("href")).toBe("/learn/conditionals");
    expect(screen.getByRole("heading", { level: 2, name: "조건문" })).toBeTruthy();
  });

  it("단원 시도에서 남긴 미해결 질문도 단원 이름과 함께 보여 준다 (빈 줄은 빼고)", async () => {
    mockApi({ ...ME, "/api/records": [200, records], "/api/attempts": [200, [attempt]], "/api/reviews/today": [200, []] });
    renderAt("/", <App />);
    const section = (await screen.findByRole("heading", { name: "미해결 질문" })).closest("section")!;
    expect(await within(section).findByText("문자열과 숫자를 더하면?")).toBeTruthy();
    expect(within(section).getByText("· 변수와 출력")).toBeTruthy();
    expect(within(section).getByText("=는 왜 같다가 아닐까?")).toBeTruthy(); // 기존 기록의 질문도 그대로
    expect(within(section).getAllByRole("listitem")).toHaveLength(2);
  });

  it("오늘의 복습에서 복습하기를 누르면 /review/:id/:day 화면으로 간다", async () => {
    mockApi({
      ...ME, "/api/attempts": [200, []],
      "/api/records": [200, records],
      "/api/reviews/today": [200, [{ record: records[0], days: [1] }]],
    });
    renderAt("/", <App />);
    fireEvent.click(await screen.findByRole("button", { name: /1일 차 복습하기/ }));
    expect(await screen.findByText(/복습하기: 변수 정리 · 1일 차/)).toBeTruthy();
  });

  it("기록을 불러오지 못하면 서버 문구를 보여 주되 학습은 시작할 수 있다", async () => {
    const detail = "저장된 기록이 손상되어 읽을 수 없습니다. 원본은 바꾸지 않았습니다.";
    mockApi({ ...ME,  "/api/records": [500, { detail }] });
    renderAt("/", <App />);

    expect((await screen.findByRole("alert")).textContent).toBe(`${detail} (HTTP 500)`);
    expect(screen.getByRole("link", { name: "파이썬 시작하기" })).toBeTruthy();
  });

  it("움직임 줄이기가 켜져 있으면 불씨 애니메이션을 그리지 않는다", async () => {
    stubReducedMotion(true);
    mockApi({ "/api/auth/me": [401, {}], "/api/records": [200, []] });
    renderAt("/", <App />);
    await screen.findByRole("heading", { name: "함께 배우고, 스스로 해내는 힘." });
    expect(screen.queryByTestId("embers")).toBeNull();
  });

  it("학습 여정은 기록이 없으면 아무것도 지어내지 않고 안내만 보여 준다", () => {
    renderAt("/", <JourneyMap records={[]} />);
    expect(screen.queryAllByTestId("star")).toHaveLength(0);
    expect(screen.getByText(/기록을 저장하면/)).toBeTruthy();
  });
});

describe("주소별 화면", () => {
  it("/learn에서 Python을 선택하면 단원 01~11을 보여 주고, 목차에서 연 단원만 링크다", () => {
    renderAt("/learn", <App />);
    fireEvent.click(screen.getByRole("link", { name: /단원 선택/ }));
    const list = screen.getByRole("list", { name: "" }) ?? screen.getAllByRole("list")[0];
    const items = within(list).getAllByRole("listitem");
    expect(items).toHaveLength(10); // 01–02를 한 칸으로 합쳐 10칸 = 단원 01~11
    // 열린 단원 수는 목차(course.json)에서 센다 → 단원을 하나씩 열 때마다 테스트를 고치지 않아도 된다
    const opened = PYTHON_COURSE.filter((unit) => unit.lessonId);
    const links = within(list).getAllByRole("link").map((a) => a.getAttribute("href"));
    expect(links).toEqual(opened.map((unit) => `/learn/${unit.lessonId}`));
    expect(links[0]).toBe("/learn/variables"); // 첫 단원은 늘 변수와 출력
    expect(within(list).queryAllByText("준비 중")).toHaveLength(PYTHON_COURSE.length - opened.length); // 다 열리면 0개
  });

  it("/growth는 기록 목록과 준비 중인 자리를 보여 준다", async () => {
    mockApi({ ...ME,  "/api/records": [200, records] });
    renderAt("/growth", <App />);
    expect(await screen.findByText("기록 목록")).toBeTruthy();
    fireEvent.click(screen.getByRole("link", { name: "코드 변화" }));
    expect(await screen.findByText("개념 지도")).toBeTruthy();
  });

  it("/growth의 단원 시도는 단원 이름·AI 답·실습 실패·남긴 질문을 보여 준다", async () => {
    mockApi({ ...ME,  "/api/records": [200, records], "/api/attempts": [200, [attempt]] });
    renderAt("/growth", <App />);
    const list = await screen.findByRole("list", { name: "단원 시도 목록" });
    expect(within(list).getByText("변수와 출력")).toBeTruthy();
    expect(within(list).queryByText("variables")).toBeNull();
    // 사전 작성 힌트(hint) 1개는 세지 않고, 진짜 AI 답 1개만 센다
    expect(list.textContent).toContain("AI 답 1개 · 실습 실패 1번");
    expect(within(list).getByText("질문: 문자열과 숫자를 더하면?")).toBeTruthy();
  });

  it("/review/:id/:day를 직접 열면 기록 목록에서 그 기록을 찾아 복습 화면을 연다", async () => {
    mockApi({ ...ME,  "/api/records": [200, records] });
    renderAt("/review/b/3", <App />);
    expect(await screen.findByText(/복습하기: 복습 고르기 · 3일 차/)).toBeTruthy();
  });

  it("/review의 차수가 1·3·7이 아니면 오류를 보여 준다", async () => {
    mockApi(ME);
    renderAt("/review/b/2", <App />);
    expect((await screen.findByRole("alert")).textContent).toContain("1·3·7");
  });

  it("/study는 기존 사례 학습을 열고 정답은 보여 주지 않는다", async () => {
    mockApi({ ...ME,  "/api/cases/review-today": [200, sampleCase] });
    renderAt("/study", <App />);
    expect(await screen.findByText("새로 공부하기")).toBeTruthy();
    expect((await screen.findAllByText(/무엇이 나와야 할까요/)).length).toBeGreaterThan(0);
    expect(screen.queryByText(/정답-기록-이름/)).toBeNull();
  });

  it("없는 주소는 안내를 보여 준다", () => {
    renderAt("/nowhere", <App />);
    expect(screen.getByText("찾을 수 없는 화면입니다")).toBeTruthy();
  });

  it("메뉴에 홈·학습·복습·성장이 있고 테마 버튼으로 data-theme를 바꾼다", () => {
    renderAt("/learn", <App />);
    const nav = screen.getByRole("navigation", { name: "주요 메뉴" });
    expect(within(nav).getAllByRole("link").map((a) => a.textContent)).toEqual(["홈", "학습", "복습", "성장"]);
    const toggle = screen.getByRole("button", { name: /화면 테마/ });
    fireEvent.click(toggle); // system → light
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    fireEvent.click(toggle); // light → dark
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    fireEvent.click(toggle); // dark → system
    expect(document.documentElement.hasAttribute("data-theme")).toBe(false);
  });

  it("모의 기능이 켜져 있으면 실제가 아니라는 띠를 보여 준다", () => {
    renderAt("/learn", <App />, { mocked: true });
    expect(screen.getByRole("note").textContent).toContain("실제가 아닙니다");
  });
});

describe("학습 기록과 세션 경계", () => {
  const a = { id: "a", email: "a@example.org" };
  const b = { id: "b", email: "b@example.org" };

  it.each(["/", "/study", "/learn/variables", "/review", "/review/a/1", "/growth", "/%67rowth"])(
    "로그인 전에는 %s에서 개인 API를 호출하지 않는다", async path => {
      const requests = mockApi({ "/api/auth/me": [401, {}] });
      renderAt(path, <App />);
      if (path === "/") await screen.findByRole("heading", { level: 1 });
      else await screen.findByText(/로그인이 필요합니다/);
      expect(requests.mock.calls.map(([url]) => url)).toEqual(["/api/auth/me"]);
    },
  );

  it("세션 확인 실패는 기록 0건이나 로그아웃으로 보이지 않는다", async () => {
    mockApi({ "/api/auth/me": [503, {}] });
    renderAt("/", <App />);
    expect((await screen.findByRole("alert")).textContent).toContain("계정을 확인하지 못했습니다");
    expect(screen.queryByText("첫 학습 시작하기")).toBeNull();
  });

  it.each([a, b])("만료 후 계정 $id로 로그인하면 본인 초안만 복원한다", async next => {
    mockApi({
      "/api/auth/me": [200, a], "/api/auth/login": [200, next],
      "/api/cases/review-today": [200, sampleCase], "/api/attempts": [401, {}],
    });
    const { container } = renderAt("/study", <App />);
    const [input] = await screen.findAllByLabelText(/내 설명/);
    const draft = "지금 쓰던 설명";
    fireEvent.input(input, { target: { value: draft } });
    await act(async () => { await expect(getJson("/api/attempts")).rejects.toMatchObject({ status: 401 }); });
    expect(container.querySelector("main")!.hidden).toBe(true);
    expect(JSON.stringify([localStorage, sessionStorage])).not.toContain(draft);
    const dialog = container.querySelector("dialog")!;
    fireEvent.change(dialog.querySelector("input[name=email]")!, { target: { value: next.email } });
    fireEvent.change(dialog.querySelector("input[name=password]")!, { target: { value: "test-only" } });
    fireEvent.submit(dialog.querySelector("form")!);
    await screen.findByRole("button", { name: "내 계정" });
    const [restored] = await screen.findAllByLabelText<HTMLTextAreaElement>(/내 설명/);
    expect(container.querySelector("main")!.hidden).toBe(false);
    expect(restored.value).toBe(next.id === a.id ? draft : "");
  });

  it("계정 교체 전 조회가 늦게 끝나도 새 화면에 반영되지 않는다", async () => {
    let resolveLate!: (response: Response) => void;
    const late = new Promise<Response>(resolve => { resolveLate = resolve; });
    const routes: Record<string, [number, unknown]> = {
      "/api/auth/me": [200, a], "/api/records": [200, []], "/api/attempts": [200, []],
    };
    const requests = mockApi(routes);
    const fallback = requests.getMockImplementation()!;
    let recordsStarted = false;
    requests.mockImplementation((url, init) => {
      if (url === "/api/records" && !recordsStarted) {
        recordsStarted = true;
        return late;
      }
      return fallback(url, init);
    });
    renderAt("/growth", <App />);
    await waitFor(() => expect(recordsStarted).toBe(true));
    routes["/api/auth/me"] = [200, b];
    fireEvent(window, new Event("pm-account-changed"));
    await screen.findByText(/첫 학습을 마치면/);
    await act(async () => { resolveLate(Response.json(records)); });
    expect(screen.queryByText("변수 정리")).toBeNull();
    expect(screen.getByText(/첫 학습을 마치면/)).toBeTruthy();
  });

  it("학습 조회와 저장, 튜터 요청에만 화면의 회원 ID를 보낸다", async () => {
    const reads = ["/api/records", "/api/attempts", "/api/reviews/today"];
    const writes = ["/api/records", "/api/records/abc/reviews", "/api/attempts", "/api/tutor", "/api/tutor/passages"];
    const routes: Record<string, [number, unknown]> = { "/api/auth/me": [200, a] };
    for (const path of [...reads, ...writes]) routes[path] = [200, []];
    const requests = mockApi(routes);
    renderAt("/learn", <App />);
    await screen.findByRole("button", { name: "내 계정" });
    for (const path of reads) await getJson(path);
    for (const path of writes) await postJson(path, {});
    for (const [path, init] of requests.mock.calls) {
      const headers = new Headers(init?.headers);
      expect(headers.get("X-Prometheus-User")).toBe(path === "/api/auth/me" ? null : a.id);
      if (init?.method === "POST") expect(headers.get("Content-Type")).toBe("application/json");
    }
  });

  it("409 ACCOUNT_CHANGED를 받으면 앞 계정의 설명을 지우고 새 계정으로 조회한다", async () => {
    const routes: Record<string, [number, unknown]> = {
      "/api/auth/me": [200, a], "/api/cases/review-today": [200, sampleCase],
      "/api/attempts": [409, { code: "ACCOUNT_CHANGED", detail: "계정이 바뀌었습니다." }],
    };
    const requests = mockApi(routes);
    renderAt("/study", <App />);
    const [input] = await screen.findAllByLabelText(/내 설명/);
    const draft = "앞 계정의 설명";
    fireEvent.input(input, { target: { value: draft } });
    routes["/api/auth/me"] = [200, b];
    await act(async () => {
      await expect(getJson("/api/attempts")).rejects.toMatchObject({ status: 409, code: "ACCOUNT_CHANGED" });
    });
    const [restored] = await screen.findAllByLabelText<HTMLTextAreaElement>(/내 설명/);
    expect(restored.value).toBe("");
    expect(screen.queryByDisplayValue(draft)).toBeNull();
    routes["/api/attempts"] = [200, []];
    await getJson("/api/attempts");
    const ids = requests.mock.calls.filter(([path]) => path === "/api/attempts")
      .map(([, init]) => new Headers(init?.headers).get("X-Prometheus-User"));
    expect(ids).toEqual([a.id, b.id]);
  });

  it("다른 탭에서 계정이 바뀌면 이전 초안을 보내지 않는다", async () => {
    const routes: Record<string, [number, unknown]> = {
      "/api/auth/me": [200, a], "/api/cases/review-today": [200, sampleCase],
    };
    const requests = mockApi(routes);
    renderAt("/study", <App />);
    await screen.findByText("새로 공부하기");
    routes["/api/auth/me"] = [200, b];
    await act(async () => {
      await expect(postJson("/api/records", {})).rejects.toThrow("계정이 바뀌어");
    });
    expect(requests.mock.calls.some(([url]) => url === "/api/records")).toBe(false);
  });
});
