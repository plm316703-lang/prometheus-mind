// ② 상태 관리 계층 테스트: 화면을 그리지 않고 상태가 바뀌는 순서만 확인한다 (AI 작성: Claude)
import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountProvider, useAccount } from "../auth/AccountProvider";
import { mockApi } from "../test/helpers";
import type { Device } from "./accountApi";
import { useDevices } from "./useDevices";

const HERE: Device = { id: "a", user_agent: null, created_at: "2026-12-22T01:00:00+00:00", last_seen_at: null, current: true };
const OTHER: Device = { ...HERE, id: "b", current: false };
const SIGNED_IN = { "/api/auth/me": [200, { email: "learner@example.com", display_name: null }] as [number, unknown] };

afterEach(() => vi.unstubAllGlobals());

// 기기 상태와 앱 전체의 로그인 상태를 함께 본다
async function start(routes: Record<string, [number, unknown]>) {
  mockApi({ ...SIGNED_IN, "/api/auth/sessions": [200, [HERE, OTHER]], ...routes });
  const { result } = renderHook(() => ({ ...useDevices(), signedIn: useAccount().signedIn }), { wrapper: AccountProvider });
  expect(result.current.devices).toBeNull(); // 처음에는 "아직 못 불러옴"
  await waitFor(() => expect(result.current.signedIn).not.toBeNull());
  return result;
}

describe("useDevices", () => {
  it("처음 열리면 목록을 불러온다", async () => {
    const result = await start({});
    await waitFor(() => expect(result.current.devices).toEqual([HERE, OTHER]));
    expect(result.current.error).toBe("");
  });

  it("로그아웃하는 동안 그 기기를 처리 중으로 두고, 성공하면 목록에서 뺀다", async () => {
    const result = await start({ "/api/auth/sessions/b": [200, null] });
    await waitFor(() => expect(result.current.devices).toHaveLength(2));
    let done!: Promise<void>;
    act(() => { done = result.current.logout(OTHER); });
    expect(result.current.busyId).toBe("b");
    await act(() => done);
    expect(result.current).toMatchObject({ busyId: null, devices: [HERE], loggedOut: OTHER, error: "" });
  });

  it("실패하면 기기를 남기고 서버 문장을 알린다", async () => {
    const result = await start({ "/api/auth/sessions/b": [500, { detail: "잠시 뒤 다시 시도하세요." }] });
    await waitFor(() => expect(result.current.devices).toHaveLength(2));
    await act(() => result.current.logout(OTHER));
    expect(result.current).toMatchObject({ busyId: null, devices: [HERE, OTHER], loggedOut: null, error: "잠시 뒤 다시 시도하세요." });
  });

  it("그 사이 로그인이 끝났으면(401) 앱 전체를 로그인 안 한 상태로 바꾼다", async () => {
    const result = await start({ "/api/auth/sessions/b": [401, { detail: "로그인이 필요합니다." }] });
    await waitFor(() => expect(result.current.devices).toHaveLength(2));
    await act(() => result.current.logout(OTHER));
    expect(result.current).toMatchObject({ signedIn: false, error: "" });
  });
});
