// 서버 오류의 code 보존 테스트 (결정 0021 5항, AI 작성: Claude)
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, getJson } from "./api";
import { mockApi } from "./test/helpers";

afterEach(() => vi.unstubAllGlobals());

async function failure(status: number, body: unknown): Promise<ApiError> {
  mockApi({ "/api/x": [status, body] });
  return getJson("/api/x").then(() => { throw new Error("실패해야 한다"); }, (error) => error);
}

describe("ApiError.code", () => {
  it("서버가 보낸 code를 문장과 함께 담는다", async () => {
    const error = await failure(403, { detail: "이메일 인증이 필요합니다.", code: "EMAIL_VERIFICATION_REQUIRED" });
    expect(error).toBeInstanceOf(ApiError);
    expect([error.detail, error.status, error.code]).toEqual(["이메일 인증이 필요합니다.", 403, "EMAIL_VERIFICATION_REQUIRED"]);
  });

  it("code가 없는 지금의 응답은 undefined로 둔다", async () => {
    expect((await failure(401, { detail: "로그인이 필요합니다." })).code).toBeUndefined();
  });

  it("code가 숫자면 undefined로 둔다", async () => {
    expect((await failure(401, { detail: "로그인이 필요합니다.", code: 123 })).code).toBeUndefined();
  });
});
