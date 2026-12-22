// 복구 확인 화면 테스트: 직접 고르기 전에는 복구되지 않고, 서버의 답마다 알맞은 다음 단계로 간다 (AI 작성: Claude)
import { useState } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AccountRecovery } from "./AccountRecovery";

const email = "user@example.org";
const next = { onRecovered: vi.fn(), onKept: vi.fn(), onVerificationRequired: vi.fn(), onRestart: vi.fn() };

beforeEach(() => vi.stubEnv("TZ", "Asia/Seoul")); // 어느 컴퓨터에서 돌려도 한국 시각으로 확인한다
afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

// 로그인 창 대신 처리 중 상태를 기억해 주는 틀. answer는 서버의 답
function open(answer: () => Promise<Response>) {
  const fetchMock = vi.fn((_url: string, _init?: RequestInit) => answer());
  vi.stubGlobal("fetch", fetchMock);
  function Frame() {
    const [busy, setBusy] = useState(false);
    return (
      <dialog open>
        <AccountRecovery email={email} deleteAfter="2026-12-29T03:00:00+00:00" busy={busy} onBusyChange={setBusy} {...next} />
      </dialog>
    );
  }
  const view = render(<Frame />);
  const sent = () => fetchMock.mock.calls.map(([url, init]) => [url, JSON.parse(String(init?.body))]);
  return { ...view, sent };
}

const reply = (status: number, body: unknown) => async () => new Response(body === null ? null : JSON.stringify(body), { status });
const nextCalls = () => Object.values(next).reduce((count, mock) => count + mock.mock.calls.length, 0);

describe("AccountRecovery", () => {
  it("삭제 예정 시각을 이 컴퓨터의 시간대로 보여 준다", () => {
    open(reply(204, null));
    expect(screen.getByText("2026년 12월 29일 오후 12:00")).toBeTruthy(); // UTC 03:00 = 한국 12:00
  });

  it("고르지 않고 Esc나 닫기로 나가면 아무 요청도 보내지 않는다", () => {
    const { container, unmount, sent } = open(reply(200, { email }));
    const dialog = container.querySelector("dialog")!;
    fireEvent(dialog, new Event("cancel", { cancelable: true })); // Esc를 누르면 브라우저가 보내는 신호
    fireEvent(dialog, new Event("close"));
    unmount();
    expect(sent()).toEqual([]);
    expect(nextCalls()).toBe(0);
  });

  it("계정 복구를 누르면 confirm: true를 한 번 보내고 사용자 정보를 넘긴다", async () => {
    const user = { email, display_name: null, email_verified: true, deletion_cancelled: true };
    const { sent } = open(reply(200, user));
    fireEvent.click(screen.getByText("계정 복구"));
    expect((screen.getByText("처리 중…") as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByText("탈퇴 유지") as HTMLButtonElement).disabled).toBe(true); // 답이 오기 전에 반대로 고를 수 없다
    await waitFor(() => expect(next.onRecovered).toHaveBeenCalledWith(user));
    expect(sent()).toEqual([["/api/auth/recovery", { email, confirm: true }]]);
    expect(nextCalls()).toBe(1);
  });

  it("탈퇴 유지를 누르면 confirm: false를 보내고 로그인하지 않는다", async () => {
    const { sent } = open(reply(204, null));
    fireEvent.click(screen.getByText("탈퇴 유지"));
    await waitFor(() => expect(next.onKept).toHaveBeenCalledOnce());
    expect(sent()).toEqual([["/api/auth/recovery", { email, confirm: false }]]);
    expect(nextCalls()).toBe(1);
  });

  it.each([
    ["EMAIL_VERIFICATION_REQUIRED", "onVerificationRequired"],
    ["CHALLENGE_EXPIRED", "onRestart"],
  ] as const)("403 %s이면 %s로만 넘어간다", async (code, handler) => {
    open(reply(403, { code, detail: "서버 안내" }));
    fireEvent.click(screen.getByText("계정 복구"));
    await waitFor(() => expect(next[handler]).toHaveBeenCalledWith("서버 안내"));
    expect(nextCalls()).toBe(1);
  });

  it("복구 응답에 사용자 정보가 없으면 로그인한 것으로 보지 않는다", async () => {
    open(reply(200, {}));
    fireEvent.click(screen.getByText("계정 복구"));
    await waitFor(() => expect(next.onRestart).toHaveBeenCalledOnce());
    expect(next.onRecovered).not.toHaveBeenCalled();
  });

  it("서버에 닿지 못하면 이유를 알리고 다시 고를 수 있다", async () => {
    open(() => Promise.reject(new TypeError("network")));
    fireEvent.click(screen.getByText("계정 복구"));
    expect((await screen.findByRole("alert")).textContent).toContain("서버에서 응답을 받지 못했습니다");
    expect((screen.getByText("계정 복구") as HTMLButtonElement).disabled).toBe(false);
    expect(nextCalls()).toBe(0);
  });
});
