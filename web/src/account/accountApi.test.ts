// ① 서버 요청 계층 테스트: 화면 없이 주소·방식·실패 처리만 확인한다 (AI 작성: Claude)
import { afterEach, describe, expect, it, vi } from "vitest";
import { mockApi } from "../test/helpers";
import { changePassword, getDevices, logoutDevice } from "./accountApi";

afterEach(() => vi.unstubAllGlobals());

describe("getDevices", () => {
  it("서버가 준 기기 목록을 그대로 돌려준다", async () => {
    const list = [{ id: "a", user_agent: null, created_at: "2026-12-22T01:00:00+00:00", last_seen_at: null, current: true }];
    mockApi({ "/api/auth/sessions": [200, list] });
    expect(await getDevices()).toEqual(list);
  });
});

describe("logoutDevice", () => {
  it("그 기기 주소로 DELETE를 보낸다", async () => {
    const fetchMock = mockApi({ "/api/auth/sessions/b": [200, null] });
    await logoutDevice("b");
    const [url, init] = fetchMock.mock.calls[0];
    expect([url, init?.method]).toEqual(["/api/auth/sessions/b", "DELETE"]);
  });

  it("이미 로그아웃된 기기(404)는 성공으로 본다", async () => {
    mockApi({ "/api/auth/sessions/b": [404, { detail: "그런 로그인 기기가 없습니다." }] });
    await expect(logoutDevice("b")).resolves.toBeUndefined();
  });

  it.each([401, 500])("다른 실패(%i)는 숨기지 않고 위 계층에 알린다", async (status) => {
    mockApi({ "/api/auth/sessions/b": [status, { detail: "실패" }] });
    await expect(logoutDevice("b")).rejects.toMatchObject({ status, detail: "실패" });
  });
});

describe("changePassword", () => {
  it("현재 비밀번호와 새 비밀번호를 서버가 정한 이름으로 보낸다", async () => {
    const fetchMock = mockApi({ "/api/auth/password": [200, null] });
    await changePassword("old-password", "new-password");
    const [url, init] = fetchMock.mock.calls[0];
    expect([url, init?.method]).toEqual(["/api/auth/password", "POST"]);
    expect(JSON.parse(init!.body as string)).toEqual({ current_password: "old-password", new_password: "new-password" });
  });

  it.each([401, 403, 422])("실패(%i)는 서버 문장과 함께 위 계층에 알린다", async (status) => {
    mockApi({ "/api/auth/password": [status, { detail: "실패" }] });
    await expect(changePassword("a", "b")).rejects.toMatchObject({ status, detail: "실패" });
  });
});
