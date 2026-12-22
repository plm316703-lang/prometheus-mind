// 「더 도움받기」 테스트: 튜터 답 뒤에만 나오고, 단원 원문과 출처를 보여 주며, 실패·취소를 처리한다
import { afterEach, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { PassageFinder, TutorClient } from "../services/tutorClient";
import type { PassageResponse } from "../types";
import { TutorPanel } from "./TutorPanel";

afterEach(cleanup);

const tutor: TutorClient = async () => ({ source: "lmstudio", text: "`money`는 어떻게 바뀌나요?", model: "m" });
const answer: PassageResponse = {
  method: "embedding",
  passages: [
    { kind: "lesson", lesson_id: "while-loops", title: "while 반복문", text: "`while`은 조건이 참인 동안 되풀이해요.", current: true },
    { kind: "lesson", lesson_id: "variables", title: "변수와 출력", text: "예제 코드\nprint(1)", current: false },
  ],
};

function panel(find: PassageFinder | null, client: TutorClient = tutor) {
  return render(<TutorPanel client={client} findPassages={find} lessonId="while-loops" code="" nextHint={() => "힌트"} onClose={() => {}} onResponse={() => {}} />);
}
async function send(text: string) {
  fireEvent.change(screen.getByLabelText("튜터에게 보낼 질문"), { target: { value: text } });
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "보내기" })); });
}
const more = () => screen.queryByRole("button", { name: "더 도움받기" });
const clickMore = () => act(async () => { fireEvent.click(more()!); });

it("튜터 답을 받은 뒤에만 나오고, 누르면 단원 원문과 출처를 보여 준다", async () => {
  const find = vi.fn<PassageFinder>(async () => answer);
  panel(find);
  expect(more()).toBeNull();
  await send("반복이 안 끝나요");
  expect(find).not.toHaveBeenCalled(); // 누르기 전에는 찾지 않는다
  expect(screen.getByText("money", { selector: "code" })).toBeTruthy(); // 튜터가 쓴 `money`는 코드 글자로 보인다
  await clickMore();
  expect(find.mock.calls[0][0]).toEqual({ lesson_id: "while-loops", input: "반복이 안 끝나요", independent: false });
  expect(screen.getByText("while", { selector: "code" })).toBeTruthy();
  expect(screen.getByText(/「while 반복문」 \(지금 단원\)/)).toBeTruthy();
  expect(screen.getByText(/「변수와 출력」 \(다른 단원\)/)).toBeTruthy();
  expect(screen.getByText("print(1)", { selector: "pre" })).toBeTruthy();
  await send("다음 질문"); // 새 질문을 하면 처음 상태로 돌아간다
  expect(screen.queryByText("print(1)")).toBeNull();
  expect(more()).toBeTruthy();
});

it("찾지 못하면 알리고 다시 누를 수 있다", async () => {
  const find = vi.fn<PassageFinder>().mockRejectedValueOnce(new Error("x")).mockResolvedValueOnce(answer);
  panel(find);
  await send("질문");
  await clickMore();
  expect(screen.getByRole("alert")).toBeTruthy();
  await clickMore();
  expect(screen.getByText("print(1)")).toBeTruthy();
});

it("패널이 사라지면 기다리던 요청을 끊는다", async () => {
  const find = vi.fn<PassageFinder>(() => new Promise(() => {}));
  const view = panel(find);
  await send("질문");
  await clickMore();
  view.unmount();
  expect(find.mock.calls[0][1]?.aborted).toBe(true);
});

it("튜터를 기다리는 동안이나 검색이 연결되지 않았으면 보이지 않는다", async () => {
  const view = panel(async () => answer, () => new Promise(() => {}));
  await send("질문");
  expect(more()).toBeNull();
  view.unmount();
  panel(null);
  await send("질문");
  expect(more()).toBeNull();
});

it("오류 설명은 단원 원문과 다른 이름표를 달고, 방금 난 오류를 함께 보낸다", async () => {
  const find = vi.fn<PassageFinder>(async () => ({
    method: "keyword",
    passages: [{ kind: "error", lesson_id: null, title: "TypeError", text: "종류가 맞지 않는다는 뜻입니다.", current: false }, answer.passages[0]],
  }));
  const ask = vi.fn<TutorClient>(tutor);
  render(
    <TutorPanel client={ask} findPassages={find} lessonId="while-loops" code="" error="TypeError (1번째 줄): x" nextHint={() => "힌트"} onClose={() => {}} onResponse={() => {}} />,
  );
  await send("왜 안 돼요?");
  await clickMore();
  expect(ask.mock.calls[0][0].error).toBe("TypeError (1번째 줄): x");
  expect(find.mock.calls[0][0].error).toBe("TypeError (1번째 줄): x");
  expect(screen.getByText("오류 설명")).toBeTruthy();
  expect(screen.getByText("단원 원문")).toBeTruthy();
});

it("단원에 없는 질문이면 안내만 보여 주고, 힌트도 답 기록도 쓰지 않는다", async () => {
  const find = vi.fn<PassageFinder>(async () => answer);
  const nextHint = vi.fn(() => "힌트");
  const onResponse = vi.fn();
  const client: TutorClient = async () => ({ source: "outside", text: "이 질문의 답은 단원에서 찾지 못했습니다.", model: null });
  render(<TutorPanel client={client} findPassages={find} lessonId="while-loops" code="" nextHint={nextHint} onClose={() => {}} onResponse={onResponse} />);
  await send("오늘 점심 뭐 먹지?");
  expect(screen.getByText("이 질문의 답은 단원에서 찾지 못했습니다.")).toBeTruthy();
  expect(screen.getByText("사전 작성")).toBeTruthy(); // AI가 쓴 글이 아니다
  expect(nextHint).not.toHaveBeenCalled();
  expect(onResponse).not.toHaveBeenCalled();
  expect(more()).toBeNull();
  // 잘못 가렸을 때를 위해 가까운 글을 볼 길은 남긴다
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "그래도 가까운 단원 글 보기" })); });
  expect(screen.getByText("print(1)")).toBeTruthy();
});
