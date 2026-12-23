// 단원 학습 화면 테스트: 모의 실행기·가짜 튜터를 넣고, 실행/멈춤·출처 배지·15초 대체·요청 끊기·독립 수행·저장을 확인한다
import { afterEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { NO_SERVER_DETAIL } from "../api";
import { loadBundledLesson } from "../content/lesson";
import { createMockRunner } from "../mocks/runner";
import type { LessonServices } from "../services";
import type { TutorClient } from "../services/tutorClient";
import { renderAt, stubReducedMotion } from "../test/helpers";
import type { AttemptRequest, TutorResponse } from "../types";
import { LessonPage } from "./LessonPage";

// CodeMirror는 화면 크기를 재야 해서 jsdom에서 쓰기 어렵다 → 같은 역할의 textarea로 바꿔 끼운다
vi.mock("./CodeEditor", () => ({
  CodeEditor: ({ value, onChange, label }: { value: string; onChange: (v: string) => void; label: string }) => (
    <textarea aria-label={label} value={value} onChange={(e) => onChange(e.target.value)} />
  ),
}));

const SOLUTION = 'fruit = "사과"\ncount = 3\nprint("과일:", fruit)\nprint("개수:", count)\nprint("두 개를 더 사면:", count + 2)';
const INDEPENDENT_SOLUTION =
  'city = "서울"\ntemp = 2\nprint("도시:", city)\nprint("아침 기온:", temp)\ntemp = temp + 5\nprint("오후 기온:", temp)';

// 나중에 직접 끝낼 수 있는 가짜 튜터 요청 (늦게 온 답·끊긴 요청을 흉내 낸다)
function deferredTutor() {
  const calls: { signal: AbortSignal; resolve: (r: TutorResponse) => void; reject: (e: Error) => void }[] = [];
  const client: TutorClient = (_body, signal) =>
    new Promise((resolve, reject) => {
      calls.push({ signal: signal!, resolve, reject });
      // api.ts의 requestJson처럼: 끊긴 요청은 AbortError가 아니라 일반 오류(서버 응답 없음)로 바뀌어 온다
      signal?.addEventListener("abort", () => reject(new Error(NO_SERVER_DETAIL)));
    });
  return { client, calls };
}

async function renderLesson(services: Partial<LessonServices> = {}, path = "/learn/variables") {
  const view = renderAt(
    path,
    <Routes>
      <Route path="/learn/:unitId" element={<LessonPage />} />
      <Route path="/growth" element={<p>성장 화면</p>} />
    </Routes>,
    { runner: createMockRunner({ loadDelayMs: 0, runDelayMs: 0 }), getLesson: loadBundledLesson, ...services },
  );
  await act(async () => {}); // 단원 불러오기(Promise)를 끝낸다
  return view;
}

// 단계 표시줄에서 단계로 이동
function goStep(label: string) {
  fireEvent.click(within(screen.getByRole("list", { name: "단계" })).getByRole("button", { name: new RegExp(label) }));
}

function setEditor(label: string, code: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value: code } });
}

async function runAndWait() {
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "▶ 실행" }));
    await new Promise((r) => setTimeout(r, 5)); // 모의 실행기(지연 0)가 끝날 때까지
  });
}

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("단원 바탕 자료", () => {
  it("배우기 단계 맨 아래에 참고한 오픈소스의 이름·라이선스·저작권·참고한 것을 보여 준다", async () => {
    const source = { name: "futurecoder", url: "https://github.com/alexmojaki/futurecoder", license: "MIT",
      copyright: "(c) 2020 Alex Hall", used_for: "설명 순서 참고" };
    const getLesson = async (id: string) => ({ ...(await loadBundledLesson(id)), sources: [source] });
    await renderLesson({ getLesson });
    const box = within(screen.getByRole("contentinfo", { name: "바탕 자료" }));
    expect(box.getByRole("link", { name: "futurecoder" }).getAttribute("href")).toBe(source.url);
    expect(box.getByText(/MIT · \(c\) 2020 Alex Hall/)).toBeTruthy();
    expect(box.getByText("설명 순서 참고")).toBeTruthy();
  });

  it("직접 쓴 단원(바탕 자료 없음)은 아무것도 그리지 않는다", async () => {
    await renderLesson(); // variables: sources []
    expect(screen.queryByRole("contentinfo", { name: "바탕 자료" })).toBeNull();
  });
});

describe("단원 불러오기", () => {
  it("서비스의 getLesson으로 단원을 불러와 배우기 단계를 보여 준다", async () => {
    const getLesson = vi.fn(loadBundledLesson);
    await renderLesson({ getLesson });
    expect(getLesson).toHaveBeenCalledWith("variables");
    expect(screen.getByRole("heading", { level: 1, name: "변수와 출력" })).toBeTruthy();
  });

  it("잠긴 단원은 서버에 묻지 않고 준비 중 안내를 보여 준다", async () => {
    const getLesson = vi.fn(loadBundledLesson);
    await renderLesson({ getLesson }, "/learn/loops");
    expect(getLesson).not.toHaveBeenCalled();
    expect(screen.getByText("준비 중이거나 없는 단원입니다")).toBeTruthy();
  });
});

describe("코드 실행", () => {
  it("실행기 안내를 늘 보여 주고, 기대 출력과 같으면 통과를 알린다", async () => {
    await renderLesson();
    goStep("직접 작성·실행");
    expect(screen.getByRole("note").textContent).toContain("진짜 Python으로 실행해요");
    setEditor("연습 코드 편집기", SOLUTION);
    await runAndWait();
    expect(screen.getByText("기대 출력과 같아요!")).toBeTruthy();
  });

  it("단원에 미리 정한 입력값이 있으면 보여 주고 실행기에 넘긴다 (0020)", async () => {
    const runner = createMockRunner({ loadDelayMs: 0, runDelayMs: 0 });
    const run = vi.spyOn(runner, "run");
    const getLesson = async (id: string) => ({ ...(await loadBundledLesson(id)), inputs: ["민혁", "20"] });
    await renderLesson({ runner, getLesson });
    goStep("직접 작성·실행");
    expect(screen.getByText(/이번 실행의 입력값/).textContent).toContain("민혁");
    await runAndWait();
    expect(run).toHaveBeenLastCalledWith(expect.any(String), expect.objectContaining({ inputs: ["민혁", "20"] }));
  });

  it("입력값이 없는 단원은 입력값 줄을 보여 주지 않는다", async () => {
    await renderLesson();
    goStep("직접 작성·실행");
    expect(screen.queryByText(/이번 실행의 입력값/)).toBeNull();
  });

  it("멈춤을 누르면 멈췄다고 알리고, 멈춘 뒤 다시 실행할 수 있다", async () => {
    await renderLesson();
    goStep("직접 작성·실행");
    setEditor("연습 코드 편집기", "# mock:timeout");
    fireEvent.click(screen.getByRole("button", { name: "▶ 실행" }));
    expect(await screen.findByText(/실행 중…/)).toBeTruthy();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "■ 멈춤" }));
    });
    expect(screen.getByText("실행을 멈췄습니다.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "↻ 다시 실행" })).toBeTruthy();
    expect(screen.queryByText("기대 출력과 같아요!")).toBeNull(); // 멈춘 실행은 통과가 아니다

    setEditor("연습 코드 편집기", SOLUTION);
    await runAndWait();
    expect(screen.getByText("기대 출력과 같아요!")).toBeTruthy();
  });

  it("문법 오류면 오류 종류·줄 번호와 친절한 안내를 보여 준다", async () => {
    await renderLesson();
    goStep("직접 작성·실행");
    setEditor("연습 코드 편집기", 'fruit = "사과"\nx = 3 * 2'); // 모의 실행기는 곱셈을 몰라 SyntaxError를 낸다
    await runAndWait();
    const alert = screen.getByRole("alert");
    expect(alert.textContent).toContain("SyntaxError");
    expect(alert.textContent).toContain("2번째 줄");
    expect(alert.textContent).toContain("문법이 맞지 않아요");
  });

  it("움직임 줄이기가 켜져 있으면 성공 불꽃이 움직이지 않는다", async () => {
    stubReducedMotion(true);
    await renderLesson();
    goStep("직접 작성·실행");
    setEditor("연습 코드 편집기", SOLUTION);
    await runAndWait();
    expect(screen.getByRole("img", { name: "성공" }).getAttribute("data-animated")).toBe("false");
  });

  it("움직임 줄이기가 꺼져 있으면 성공 불꽃이 움직인다", async () => {
    stubReducedMotion(false);
    await renderLesson();
    goStep("직접 작성·실행");
    setEditor("연습 코드 편집기", SOLUTION);
    await runAndWait();
    expect(screen.getByRole("img", { name: "성공" }).getAttribute("data-animated")).toBe("true");
  });
});

describe("출처 배지와 튜터", () => {
  it("사전 작성 힌트에는 '사전 작성', 로컬 AI 답에는 '로컬 AI · 제안' 배지를 붙인다", async () => {
    const tutor = vi.fn<TutorClient>(async () => ({ source: "ollama", text: "AI의 제안 답", model: "qwen3:8b" }));
    await renderLesson({ tutor });
    goStep("직접 작성·실행");
    fireEvent.click(screen.getByRole("button", { name: /힌트 1 열기/ }));
    const hints = screen.getByRole("region", { name: "힌트" });
    expect(within(hints).getByText("사전 작성")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "튜터에게 묻기" }));
    fireEvent.change(screen.getByLabelText("튜터에게 보낼 질문"), { target: { value: "어디가 틀렸나요?" } });
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "보내기" }));
    });
    const panel = screen.getByRole("complementary", { name: "튜터" });
    expect(within(panel).getByText("AI의 제안 답")).toBeTruthy();
    expect(within(panel).getByText("로컬 AI · 제안")).toBeTruthy();
    expect(typeof tutor.mock.calls[0][0].code).toBe("string"); // 지금 코드도 함께 보낸다
  });

  it("방금 실행에서 난 오류를 튜터에게 알려 주고, 다시 실행해 오류가 사라지면 보내지 않는다", async () => {
    const tutor = vi.fn<TutorClient>(async () => ({ source: "lmstudio", text: "무엇이 다른가요?", model: "m" }));
    await renderLesson({ tutor });
    goStep("직접 작성·실행");
    fireEvent.click(screen.getByRole("button", { name: "튜터에게 묻기" }));
    const ask = async () => {
      fireEvent.change(screen.getByLabelText("튜터에게 보낼 질문"), { target: { value: "왜 안 돼요?" } });
      await act(async () => { fireEvent.click(screen.getByRole("button", { name: "보내기" })); });
      return tutor.mock.calls.at(-1)![0].error;
    };
    expect(await ask()).toBeUndefined(); // 아직 실행하지 않았다
    setEditor("연습 코드 편집기", 'print("1" + 2)');
    await runAndWait();
    expect(screen.getByText(/종류가 다른 값끼리 계산했어요/)).toBeTruthy(); // 한 줄 안내도 errors.json에서 읽는다
    expect(await ask()).toMatch(/^TypeError \(1번째 줄\): /);
    setEditor("연습 코드 편집기", "print(1)");
    await runAndWait();
    expect(await ask()).toBeUndefined();
  });

  it("서버가 hint로 답하면 다음 사전 작성 힌트를 '사전 작성' 배지와 함께 차례로 보여 준다", async () => {
    const lesson = await loadBundledLesson("variables");
    const tutor: TutorClient = async () => ({ source: "hint", text: lesson.hints[0], model: null });
    await renderLesson({ tutor });
    fireEvent.click(screen.getByRole("button", { name: "튜터에게 묻기" }));
    for (const question of ["모르겠어요", "아직도 모르겠어요"]) {
      fireEvent.change(screen.getByLabelText("튜터에게 보낼 질문"), { target: { value: question } });
      await act(async () => {
        fireEvent.click(screen.getByRole("button", { name: "보내기" }));
      });
    }
    const panel = screen.getByRole("complementary", { name: "튜터" });
    expect(within(panel).getByText(lesson.hints[0])).toBeTruthy();
    expect(within(panel).getByText(lesson.hints[1])).toBeTruthy(); // 같은 첫 힌트를 되풀이하지 않는다
    expect(within(panel).getAllByText("사전 작성")).toHaveLength(2);
    expect(within(panel).getAllByText("이번에는 사전 작성 내용을 보여 드립니다.")).toHaveLength(2);
    expect(within(panel).queryByText("로컬 AI · 제안")).toBeNull();
  });

  it("15초 안에 답이 없으면 경과 초를 보여 주다가 요청을 끊고 사전 작성 힌트로 바꾼다", async () => {
    vi.useFakeTimers();
    const { client, calls } = deferredTutor();
    await renderLesson({ tutor: client });
    fireEvent.click(screen.getByRole("button", { name: "튜터에게 묻기" }));
    fireEvent.change(screen.getByLabelText("튜터에게 보낼 질문"), { target: { value: "도와주세요" } });
    fireEvent.click(screen.getByRole("button", { name: "보내기" }));
    await act(async () => {
      vi.advanceTimersByTime(3000);
    });
    expect(screen.getByText(/튜터가 생각하는 중… 3초/)).toBeTruthy();
    await act(async () => {
      vi.advanceTimersByTime(12_000);
    });
    expect(calls[0].signal.aborted).toBe(true);
    const panel = screen.getByRole("complementary", { name: "튜터" });
    expect(within(panel).getByText(/15초 안에 답하지 않아/)).toBeTruthy();
    expect(within(panel).getByText("사전 작성")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull(); // 끊긴 요청의 오류 문구는 보여 주지 않는다
    // 늦게 온 답은 버린다
    await act(async () => calls[0].resolve({ source: "ollama", text: "늦게 온 답", model: "m" }));
    expect(screen.queryByText("늦게 온 답")).toBeNull();
  });

  it("취소를 누르면 요청을 끊고, 끊긴 요청의 오류도 늦은 답도 보여 주지 않는다", async () => {
    const { client, calls } = deferredTutor();
    await renderLesson({ tutor: client });
    fireEvent.click(screen.getByRole("button", { name: "튜터에게 묻기" }));
    fireEvent.change(screen.getByLabelText("튜터에게 보낼 질문"), { target: { value: "도와주세요" } });
    fireEvent.click(screen.getByRole("button", { name: "보내기" }));
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "취소" }));
    });
    expect(calls[0].signal.aborted).toBe(true);
    expect(screen.queryByText(/생각하는 중/)).toBeNull();
    expect(screen.queryByText(NO_SERVER_DETAIL)).toBeNull();
    expect(screen.queryByText("사전 작성")).toBeNull(); // 취소는 대체 힌트도 넣지 않는다
    await act(async () => calls[0].resolve({ source: "ollama", text: "늦게 온 답", model: "m" }));
    expect(screen.queryByText("늦게 온 답")).toBeNull();
  });

  it("로컬 AI가 연결되지 않았으면 바로 사전 작성 힌트를 안내와 함께 보여 준다", async () => {
    await renderLesson({ tutor: null });
    fireEvent.click(screen.getByRole("button", { name: "튜터에게 묻기" }));
    fireEvent.change(screen.getByLabelText("튜터에게 보낼 질문"), { target: { value: "도와주세요" } });
    fireEvent.click(screen.getByRole("button", { name: "보내기" }));
    const panel = screen.getByRole("complementary", { name: "튜터" });
    expect(within(panel).getByText(/연결되지 않아 사전 작성 내용을/)).toBeTruthy();
    expect(within(panel).getByText("사전 작성")).toBeTruthy();
  });
});

describe("독립 수행", () => {
  it("들어가면 기다리던 튜터 요청을 끊고, 튜터·힌트·이전 코드를 숨기며, 늦게 온 답을 버린다", async () => {
    const { client, calls } = deferredTutor();
    await renderLesson({ tutor: client });
    goStep("직접 작성·실행");
    setEditor("연습 코드 편집기", SOLUTION);
    fireEvent.click(screen.getByRole("button", { name: /힌트 1 열기/ }));
    fireEvent.click(screen.getByRole("button", { name: "튜터에게 묻기" }));
    fireEvent.change(screen.getByLabelText("튜터에게 보낼 질문"), { target: { value: "도와주세요" } });
    fireEvent.click(screen.getByRole("button", { name: "보내기" }));
    expect(calls).toHaveLength(1);

    await act(async () => goStep("독립 수행"));
    expect(calls[0].signal.aborted).toBe(true);
    expect(screen.queryByRole("complementary", { name: "튜터" })).toBeNull();
    expect(screen.queryByRole("button", { name: "튜터에게 묻기" })).toBeNull();
    expect(screen.queryByRole("region", { name: "힌트" })).toBeNull();
    expect(screen.queryByText(/힌트 \d 열기/)).toBeNull();
    expect((screen.getByLabelText("독립 수행 코드 편집기") as HTMLTextAreaElement).value).toBe(""); // 연습 코드는 보이지 않는다
    expect(screen.getByText(/튜터와 힌트를 숨겼습니다/)).toBeTruthy();

    await act(async () => calls[0].resolve({ source: "ollama", text: "늦게 온 답", model: "m" }));
    expect(screen.queryByText("늦게 온 답")).toBeNull();
    expect(screen.queryByText(NO_SERVER_DETAIL)).toBeNull();
  });
});

describe("설명 수정과 저장", () => {
  it("처음 설명과 고친 설명을 둘 다 남기고, 저장 본문에 first_code·code·설명·독립 수행 결과를 담는다", async () => {
    const saved: AttemptRequest[] = [];
    let failOnce = true;
    const saveAttempt = vi.fn(async (body: AttemptRequest) => {
      saved.push(body);
      if (failOnce) {
        failOnce = false;
        throw new Error("잠시 저장하지 못했습니다. (HTTP 500)");
      }
      return body;
    });
    await renderLesson({ tutor: null, saveAttempt });

    // 연습: 처음엔 틀린 코드로 실행 → 고쳐서 통과
    goStep("직접 작성·실행");
    setEditor("연습 코드 편집기", 'print("처음")');
    await runAndWait();
    setEditor("연습 코드 편집기", SOLUTION);
    await runAndWait();

    // 가르치기 → 설명 수정
    goStep("가르치기");
    fireEvent.change(screen.getByLabelText("AI 학생에게 할 설명"), { target: { value: "=는 넣는다는 뜻" } });
    fireEvent.click(screen.getByRole("button", { name: "설명 보내기" }));
    goStep("설명 수정");
    expect(screen.getByTestId("explanation-before").textContent).toBe("=는 넣는다는 뜻");
    fireEvent.change(screen.getByLabelText("고친 설명"), { target: { value: "=는 오른쪽 값을 왼쪽 이름에 넣는다" } });
    fireEvent.click(screen.getByRole("button", { name: "고친 설명 담기" }));
    expect(screen.getByTestId("explanation-before").textContent).toBe("=는 넣는다는 뜻");
    expect(screen.getByTestId("explanation-after").textContent).toBe("=는 오른쪽 값을 왼쪽 이름에 넣는다");

    // 독립 수행 → 마치기 → 저장 (한 번 실패 후 다시 저장)
    goStep("독립 수행");
    setEditor("독립 수행 코드 편집기", INDEPENDENT_SOLUTION);
    await runAndWait();
    fireEvent.click(screen.getByRole("button", { name: "마치기" }));
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "이번 시도 저장" }));
    });
    expect(screen.getByRole("alert").textContent).toContain("HTTP 500");
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "이번 시도 저장" }));
    });
    expect(screen.getByText(/저장했습니다/)).toBeTruthy();

    expect(saved).toHaveLength(2);
    expect(saved[1].id).toBe(saved[0].id); // 같은 본문 재시도는 같은 id
    expect(saved[1]).toMatchObject({
      lesson_id: "variables",
      lesson_version: 1,
      first_code: 'print("처음")',
      code: SOLUTION,
      explanation_before: "=는 넣는다는 뜻",
      explanation_after: "=는 오른쪽 값을 왼쪽 이름에 넣는다",
      independent_code: INDEPENDENT_SOLUTION,
      independent_result: "pass",
      helps: [],
    });
    expect(saved[1].failures).toHaveLength(1);
    expect(saved[1].ai_sources).toEqual([{ source: "hint", text: expect.any(String), model: null }]); // AI 학생 대체 질문
  });

  it("연습 코드를 한 번도 실행하지 않았으면 first_code 칸을 빼고 저장한다", async () => {
    const saveAttempt = vi.fn(async (body: AttemptRequest) => body);
    await renderLesson({ saveAttempt });
    goStep("독립 수행");
    fireEvent.click(screen.getByRole("button", { name: "마치기" }));
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "이번 시도 저장" }));
    });
    const body = saveAttempt.mock.calls[0][0];
    expect("first_code" in body).toBe(false);
    expect(body.independent_result).toBe("untried");
    expect(body.code).toBe((await loadBundledLesson("variables")).starter_code);
  });
});

describe("개념 지도", () => {
  afterEach(() => vi.unstubAllGlobals());

  async function draw(tutor: TutorClient | null, saveAttempt: LessonServices["saveAttempt"]) {
    vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
    await renderLesson({ tutor, saveAttempt });
    goStep("가르치기");
    fireEvent.click(screen.getByText(/사각형 추가/));
    setEditor("도형 글", "출력");
    fireEvent.click(screen.getByText(/원 추가/));
    setEditor("도형 글", "변수");
    const select = screen.getByLabelText("화살표 도착") as HTMLSelectElement;
    fireEvent.change(select, { target: { value: select.options[1].value } });
    setEditor("AI 학생에게 할 설명", "변수 값을 출력해요");
  }

  it("보낼 때만 그림을 포함하고 독립 수행으로 전환하면 늦은 질문을 버린다", async () => {
    const pending = deferredTutor();
    const tutor = vi.fn(pending.client);
    await draw(tutor, null);
    expect(tutor).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("그림과 설명 보내기"));
    expect(tutor.mock.calls[0][0]).toMatchObject({role: "student", diagram: {edges: [expect.any(Object)]}});
    goStep("독립 수행");
    expect(pending.calls[0].signal.aborted).toBe(true);
    await act(async () => pending.calls[0].resolve({source:"ollama", model:"local", text:"늦은 질문"}));
    expect(screen.queryByText("늦은 질문")).toBeNull();
    expect(screen.queryByText(/사각형 추가/)).toBeNull();
  });

  it("미연결 질문과 그림 수정 전후를 보존하고 도형을 지우면 연결도 지운다", async () => {
    const save = vi.fn(async (body: AttemptRequest) => body);
    await draw(null, save);
    fireEvent.click(screen.getByText("그림과 설명 보내기"));
    expect(screen.getByText(/변수 → 출력.*화살표는/)).toBeTruthy();
    goStep("설명 수정");
    fireEvent.click(screen.getByText("선택 도형 삭제"));
    expect(screen.queryByText("화살표 삭제")).toBeNull();
    setEditor("도형 글", "변수 이름");
    setEditor("고친 설명", "이름으로 값을 찾아요");
    fireEvent.click(screen.getByText("고친 그림과 설명 담기"));
    goStep("독립 수행");
    fireEvent.click(screen.getByText("마치기"));
    await act(async () => { fireEvent.click(screen.getByText("이번 시도 저장")); });
    const body = save.mock.calls[0][0];
    expect(body.diagram_before?.edges).toHaveLength(1);
    expect(body.diagram_before?.nodes[1].label).toBe("변수");
    expect(body.diagram_after).toMatchObject({nodes: [{label: "변수 이름"}], edges: []});
    expect(body.ai_sources[0].source).toBe("hint");
  });
});

describe("학습 요청을 거절해도 작성 내용 유지", () => {
  it.each([401, 413, 429])("시도 저장 %i 이후 같은 코드와 ID로 재시도한다", async status => {
    const { App } = await import("../App");
    const { saveAttempt } = await import("../api");
    const user = { id: "one", email: "one@example.org" };
    const sent: AttemptRequest[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, options?: RequestInit) => {
      if (url === "/api/auth/me" || url === "/api/auth/login") return Response.json(user);
      if (url !== "/api/attempts") throw new Error("예상 밖 요청");
      sent.push(JSON.parse(String(options?.body)));
      return Response.json({}, { status: sent.length === 1 ? status : 200 });
    }));
    const { container } = renderAt("/learn/variables", <App />, { getLesson: loadBundledLesson, saveAttempt });
    await screen.findByRole("list", { name: "단계" });
    goStep("직접 작성·실행");
    setEditor("연습 코드 편집기", SOLUTION);
    goStep("독립 수행");
    fireEvent.click(screen.getByRole("button", { name: "마치기" }));
    const save = () => fireEvent.click(screen.getByRole("button", { name: "이번 시도 저장" }));
    save();
    if (status === 401) {
      await screen.findByText("다시 로그인해 주세요");
      expect(container.querySelector("main")!.hidden).toBe(true);
      const dialog = container.querySelector("dialog")!;
      fireEvent.change(dialog.querySelector("input[name=email]")!, { target: { value: user.email } });
      fireEvent.change(dialog.querySelector("input[name=password]")!, { target: { value: crypto.randomUUID() } });
      fireEvent.submit(dialog.querySelector("form")!);
      await screen.findByRole("button", { name: "내 계정" });
    } else {
      await screen.findByText(status === 413 ? /내용을 줄여/ : /잠시 뒤 다시/);
    }
    await act(async () => { save(); });
    expect(sent).toHaveLength(2);
    expect(sent[0].code).toBe(SOLUTION);
    expect(sent[0].id).toBeTruthy();
    expect(sent[1]).toEqual(sent[0]);
  });

  it.each([413, 429])("튜터 %i 때 입력칸에 질문을 복원하고 이유를 알린다", async status => {
    const { askTutor } = await import("../api");
    vi.stubGlobal("fetch", async () => Response.json({}, { status }));
    await renderLesson({ tutor: askTutor });
    goStep("직접 작성·실행");
    fireEvent.click(screen.getByRole("button", { name: "튜터에게 묻기" }));
    const input = screen.getByLabelText("튜터에게 보낼 질문") as HTMLTextAreaElement;
    fireEvent.change(input, { target: { value: "변수란?" } });
    fireEvent.click(screen.getByRole("button", { name: "보내기" }));
    await screen.findByText(status === 413 ? /내용을 줄여/ : /잠시 뒤 다시/);
    await waitFor(() => expect(input.value).toBe("변수란?"));
  });
});
