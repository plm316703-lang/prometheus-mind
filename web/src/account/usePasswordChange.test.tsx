// ② 상태 관리 계층 테스트: 비밀번호 변경 (AI 작성: Claude)
import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountProvider, useAccount } from "../auth/AccountProvider";
import { mockApi } from "../test/helpers";
import { PASSWORD_MISMATCH, usePasswordChange } from "./usePasswordChange";

const INPUT = { current: "old-password", next: "new-password", confirm: "new-password" };

afterEach(() => vi.unstubAllGlobals());

async function start(status: number, body: unknown = null) {
  const fetchMock = mockApi({
    "/api/auth/me": [200, { email: "learner@example.com", display_name: null }],
    "/api/auth/password": [status, body],
  });
  const { result } = renderHook(() => ({ ...usePasswordChange(), signedIn: useAccount().signedIn }), { wrapper: AccountProvider });
  await waitFor(() => expect(result.current.signedIn).toBe(true));
  const sent = () => fetchMock.mock.calls.filter(([url]) => url === "/api/auth/password").length;
  return { result, sent };
}

describe("usePasswordChange", () => {
  it("처리 중을 거쳐 성공으로 끝난다", async () => {
    const { result } = await start(200);
    let answer!: Promise<boolean>;
    act(() => { answer = result.current.change(INPUT); });
    expect(result.current).toMatchObject({ busy: true, done: false });
    await act(async () => expect(await answer).toBe(true));
    expect(result.current).toMatchObject({ busy: false, done: true, error: "" });
  });

  it("새 비밀번호 두 칸이 다르면 서버에 보내지 않는다", async () => {
    const { result, sent } = await start(200);
    await act(async () => expect(await result.current.change({ ...INPUT, confirm: "typo-password" })).toBe(false));
    expect(result.current).toMatchObject({ busy: false, done: false, error: PASSWORD_MISMATCH });
    expect(sent()).toBe(0);
  });

  it("현재 비밀번호가 틀리면(403) 문장을 알리고 로그인은 유지한다", async () => {
    const { result } = await start(403, { detail: "현재 비밀번호가 맞지 않습니다." });
    await act(async () => expect(await result.current.change(INPUT)).toBe(false));
    expect(result.current).toMatchObject({ done: false, error: "현재 비밀번호가 맞지 않습니다.", signedIn: true });
  });

  it("로그인이 끝났으면(401) 앱 전체를 로그인 안 한 상태로 바꾼다", async () => {
    const { result } = await start(401, { detail: "로그인이 필요합니다." });
    await act(async () => expect(await result.current.change(INPUT)).toBe(false));
    expect(result.current).toMatchObject({ done: false, error: "", signedIn: false });
  });
});
