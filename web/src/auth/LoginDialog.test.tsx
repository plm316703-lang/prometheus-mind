// 인증번호 판정은 서버의 책임이다. 여기서는 서버 응답에 따른 화면과 로그인 상태만 확인한다.
import { afterEach, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { AccountProvider, useAccount } from "./AccountProvider";
import { AccountMenu } from "../account/AccountMenu";
import { mockApi } from "../test/helpers";

const email = "user@example.org";
const send = "/api/auth/verification/send";
const verify = "/api/auth/verification/verify";

function State() {
  return <output>{String(useAccount().signedIn)}</output>;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

async function openDialog() {
  const routes: Record<string, [number, unknown]> = {
    "/api/auth/me": [401, { detail: "로그인 필요" }],
    "/api/auth/login": [403, { code: "EMAIL_VERIFICATION_REQUIRED", detail: "인증 필요" }],
    [send]: [200, { retry_after: 60 }],
    [verify]: [200, { verified: true }],
    "/api/auth/register": [201, { email }],
  };
  const fetch = mockApi(routes);
  const { container } = render(<MemoryRouter><AccountProvider><AccountMenu /><State /></AccountProvider></MemoryRouter>);
  await waitFor(() => expect(container.querySelector("output")?.textContent).toBe("false"));
  const dialog = container.querySelector("dialog")!;
  dialog.open = true;
  dialog.close = vi.fn();
  const input = (name: string, value: string) =>
    fireEvent.change(dialog.querySelector("input[name=" + name + "]")!, { target: { value } });
  const submit = () => fireEvent.submit(dialog.querySelector("form")!);
  // 회원가입을 열고 나이 확인과 처리방침 동의까지 마친다 (0026)
  const signUp = () => {
    fireEvent.click(screen.getByText("회원가입"));
    fireEvent.click(screen.getByLabelText("만 14세 이상"));
    fireEvent.click(screen.getByRole("checkbox", { hidden: true }));
  };
  return { routes, fetch, dialog, input, submit, signUp };
}

it("가입은 이메일 확인 뒤에만 비밀번호를 받고 가입 완료 응답에서 로그인한다", async () => {
  const { fetch, dialog, input, submit, signUp } = await openDialog();
  signUp();
  expect(dialog.querySelector("[name=password]")).toBeNull();
  input("email", email);
  submit();
  await screen.findByText("인증번호 입력");
  expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body))).toEqual({ email, purpose: "register" });
  expect((screen.getByText(/재전송까지/) as HTMLButtonElement).disabled).toBe(true);
  input("code", "012345");
  submit();
  await screen.findByText("비밀번호 설정");
  expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body)).code).toBe("012345");
  expect(screen.getByText("false")).toBeTruthy();
  input("password", "dummy-only");
  submit();
  await screen.findByText("true");
  expect(fetch.mock.calls.at(-1)?.[0]).toBe("/api/auth/register");
  expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body))).toEqual(
    { email, password: "dummy-only", age_14_or_older: true, policy_agreed: true });
});

it("기존 회원의 403 응답 뒤 주소를 수정하고 인증에 성공해야 로그인한다", async () => {
  const { routes, fetch, dialog, input, submit } = await openDialog();
  input("email", "old@example.org");
  input("password", "dummy-only");
  submit();
  await screen.findByText("인증 필요");
  expect(dialog.querySelector("[name=password]")).toBeNull();
  input("email", email);
  submit();
  await screen.findByText("인증번호 입력");
  expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body))).toEqual({ email, purpose: "login" });
  routes[verify] = [400, { code: "INVALID_VERIFICATION_CODE", detail: "오류" }];
  input("code", "111111");
  submit();
  await screen.findByText(/인증번호가 다릅니다/);
  expect(screen.getByText("false")).toBeTruthy();
  routes[verify] = [200, { email }];
  input("code", "012345");
  submit();
  await screen.findByText("true");
});

it("만료 후에는 새 번호를 요구하며 발송 제한을 로그인 성공으로 처리하지 않는다", async () => {
  const { routes, input, submit, signUp } = await openDialog();
  signUp();
  input("email", email);
  routes[send] = [200, { retry_after: 0 }];
  submit();
  await screen.findByText("인증번호 입력");
  routes[verify] = [400, { code: "NEW_VERIFICATION_CODE_REQUIRED", detail: "만료" }];
  input("code", "012345");
  submit();
  await screen.findByText(/새 번호를 요청하세요/);
  expect((screen.getByText("인증번호 확인") as HTMLButtonElement).disabled).toBe(true);
  routes[send] = [429, { code: "RATE_LIMITED", detail: "발송 한도 초과" }];
  fireEvent.click(screen.getByText("인증번호 재전송"));
  await screen.findByText("발송 한도 초과");
  expect(screen.getByText("false")).toBeTruthy();
});

it("가입 권한이 만료되면 비밀번호를 지우고 이메일 단계로 돌아간다", async () => {
  const { routes, dialog, input, submit, signUp } = await openDialog();
  signUp();
  input("email", email);
  submit();
  await screen.findByText("인증번호 입력");
  input("code", "012345");
  submit();
  await screen.findByText("비밀번호 설정");
  routes["/api/auth/register"] = [403, { code: "CHALLENGE_EXPIRED", detail: "인증을 다시 시작하세요." }];
  input("password", "dummy-only");
  submit();
  await screen.findByText("인증을 다시 시작하세요.");
  expect(dialog.querySelector("[name=password]")).toBeNull();
  expect((dialog.querySelector("[name=email]") as HTMLInputElement).value).toBe(email);
  expect(screen.getByText("false")).toBeTruthy();
});

it("재설정은 이메일 확인 후 새 비밀번호를 보내고 로그인 화면으로 돌아온다", async () => {
  const { fetch, dialog, input, submit } = await openDialog();
  input("email", email);
  input("password", "old-password");
  fireEvent.click(screen.getByText("비밀번호를 잊으셨나요?"));
  expect(dialog.querySelector("[name=password]")).toBeNull();
  submit();
  await screen.findByText("인증번호 입력");
  expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body))).toEqual({ email, purpose: "reset" });
  expect(screen.getByText(/인증된 계정이 있으면/)).toBeTruthy();
  input("code", "123456");
  submit();
  await screen.findByText("새 비밀번호 설정");
  expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body))).toEqual({ email, purpose: "reset", code: "123456" });
  expect((dialog.querySelector("[name=password]") as HTMLInputElement).value).toBe("");
  input("password", "replacement-test-password");
  fetch.mockResolvedValueOnce(new Response(null, { status: 204 }));
  submit();
  await screen.findByText(/새 비밀번호로 다시 로그인/);
  expect(fetch.mock.calls.at(-1)?.[0]).toBe("/api/auth/password/reset");
  expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body))).toEqual({ email, new_password: "replacement-test-password" });
  expect((dialog.querySelector("[name=password]") as HTMLInputElement).value).toBe("");
  expect(screen.getByText("false")).toBeTruthy();
  expect(dialog.close).not.toHaveBeenCalled();
});

it("재설정 권한 만료 시 로그인하지 않고 주소 확인부터 다시 시작한다", async () => {
  const { routes, dialog, input, submit } = await openDialog();
  fireEvent.click(screen.getByText("비밀번호를 잊으셨나요?"));
  input("email", email);
  submit();
  await screen.findByText("인증번호 입력");
  input("code", "012345");
  submit();
  await screen.findByText("새 비밀번호 설정");
  routes["/api/auth/password/reset"] = [403, { code: "CHALLENGE_EXPIRED", detail: "인증 만료" }];
  input("password", "replacement-test-password");
  submit();
  await screen.findByText("인증 만료");
  expect(dialog.querySelector("[name=password]")).toBeNull();
  expect(screen.getByText("인증번호 보내기")).toBeTruthy();
  expect(screen.getByText("false")).toBeTruthy();
});

// 탈퇴 신청 중인 계정으로 로그인해 복구 화면까지 간다
async function openRecovery() {
  const state = await openDialog();
  state.routes["/api/auth/login"] = [403, {
    code: "ACCOUNT_RECOVERY_REQUIRED", detail: "복구 선택", delete_after: "2026-12-31T10:00:00Z",
  }];
  state.input("email", email);
  state.input("password", "dummy-only");
  state.submit();
  await screen.findByText("탈퇴 신청 중인 계정");
  const recoveries = () => state.fetch.mock.calls.filter(([url]) => url === "/api/auth/recovery")
    .map(([, init]) => JSON.parse(String(init?.body)));
  return { ...state, recoveries };
}

it("복구 화면은 기한을 보여 주고, 고르기 전에는 요청을 보내지 않으며 비밀번호를 남기지 않는다", async () => {
  const { dialog, recoveries } = await openRecovery();
  expect(dialog.querySelector("time")!.textContent).toContain("2026년 12월 31일");
  expect(dialog.querySelector("[name=password]")).toBeNull();
  fireEvent(dialog, new Event("close")); // 닫기 버튼이나 Esc로 창이 닫힌 뒤
  expect(await screen.findByText("비밀번호를 잊으셨나요?")).toBeTruthy(); // 다시 열면 로그인부터 시작한다
  expect(recoveries()).toEqual([]);
  expect(screen.getByText("false")).toBeTruthy();
});

it("계정 복구를 누르면 한 번만 요청하고 로그인한다", async () => {
  const { routes, dialog, recoveries } = await openRecovery();
  routes["/api/auth/recovery"] = [200, { email, deletion_cancelled: true }];
  const button = screen.getByText("계정 복구");
  fireEvent.click(button);
  fireEvent.click(button);
  const escape = new Event("cancel", { cancelable: true });
  fireEvent(dialog, escape);
  expect(escape.defaultPrevented).toBe(true); // 처리 중에는 Esc로 닫히지 않는다
  expect((screen.getByLabelText("닫기") as HTMLButtonElement).disabled).toBe(true);
  await screen.findByText("true");
  expect(recoveries()).toEqual([{ email, confirm: true }]);
});

it("탈퇴 유지를 누르면 로그인하지 않고 로그인 화면으로 돌아온다", async () => {
  const { fetch, dialog, recoveries } = await openRecovery();
  fetch.mockResolvedValueOnce(new Response(null, { status: 204 }));
  fireEvent.click(screen.getByText("탈퇴 유지"));
  await screen.findByText(/탈퇴 신청을 유지합니다/);
  expect(recoveries()).toEqual([{ email, confirm: false }]);
  expect(screen.getByText("false")).toBeTruthy();
  expect(dialog.close).not.toHaveBeenCalled();
});

it("복구 뒤 이메일 인증이 남으면 다시 복구하지 않고 로그인용 인증으로 이어간다", async () => {
  const { routes, fetch, submit, recoveries } = await openRecovery();
  routes["/api/auth/recovery"] = [403, { code: "EMAIL_VERIFICATION_REQUIRED", detail: "복구 후 인증 필요" }];
  fireEvent.click(screen.getByText("계정 복구"));
  await screen.findByText("복구 후 인증 필요");
  expect(screen.getByText("false")).toBeTruthy();
  submit();
  await screen.findByText("인증번호 입력");
  expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body))).toEqual({ email, purpose: "login" });
  expect(recoveries()).toHaveLength(1);
});

it("복구 권한이 만료되면 로그인하지 않고 비밀번호부터 다시 받는다", async () => {
  const { routes, dialog } = await openRecovery();
  routes["/api/auth/recovery"] = [403, { code: "CHALLENGE_EXPIRED", detail: "복구 권한 만료" }];
  fireEvent.click(screen.getByText("계정 복구"));
  await screen.findByText("복구 권한 만료");
  expect((dialog.querySelector("[name=password]") as HTMLInputElement).value).toBe("");
  expect(screen.getByText("false")).toBeTruthy();
  expect(dialog.close).not.toHaveBeenCalled();
});

it.each([undefined, "invalid"])("삭제 예정 시각이 유효하지 않으면 복구 화면을 열지 않는다 (%s)", async (deadline) => {
  const { routes, fetch, input, submit } = await openDialog();
  routes["/api/auth/login"] = [403, {
    code: "ACCOUNT_RECOVERY_REQUIRED", detail: "복구 선택", delete_after: deadline,
  }];
  input("email", email);
  input("password", "dummy-only");
  submit();
  await screen.findByRole("alert");
  expect(screen.queryByText("계정 복구")).toBeNull();
  expect(fetch.mock.calls.at(-1)?.[0]).toBe("/api/auth/login");
  expect(screen.getByText("false")).toBeTruthy();
});

it.each([{}, { verified: false }])("인증 성공 표시가 없으면 새 비밀번호 입력을 열지 않는다 (%j)", async (body) => {
  const { routes, input, submit, dialog } = await openDialog();
  fireEvent.click(screen.getByText("비밀번호를 잊으셨나요?"));
  input("email", email);
  submit();
  await screen.findByText("인증번호 입력");
  routes[verify] = [200, body];
  input("code", "012345");
  submit();
  await waitFor(() => expect((dialog.querySelector("button.primary") as HTMLButtonElement).disabled).toBe(false));
  expect(dialog.querySelector("[name=password]")).toBeNull();
  expect(screen.getByRole("alert").textContent).toContain("인증 결과");
  expect(screen.getByText("false")).toBeTruthy();
});

it("새 비밀번호가 거절되면 재설정 화면에서 수정하고 다시 제출할 수 있다", async () => {
  const { routes, input, submit, fetch } = await openDialog();
  fireEvent.click(screen.getByText("비밀번호를 잊으셨나요?"));
  input("email", email);
  submit();
  await screen.findByText("인증번호 입력");
  routes[verify] = [200, { verified: true }];
  input("code", "012345");
  submit();
  await screen.findByText("새 비밀번호 설정");
  routes["/api/auth/password/reset"] = [422, { detail: "비밀번호는 8자 이상이어야 합니다." }];
  input("password", "short");
  submit();
  await screen.findByText("비밀번호는 8자 이상이어야 합니다.");
  expect(screen.getByText("false")).toBeTruthy();
  fetch.mockResolvedValueOnce(new Response(null, { status: 204 }));
  input("password", "replacement-test-password");
  submit();
  await screen.findByText(/새 비밀번호로 다시 로그인/);
  expect(fetch.mock.calls.filter(([url]) => url === send)).toHaveLength(1);
  expect(fetch.mock.calls.filter(([url]) => url === verify)).toHaveLength(1);
});

it("만 14세 미만이거나 동의하지 않으면 이메일을 서버로 보내지 않는다", async () => {
  const { fetch, input, submit } = await openDialog();
  fireEvent.click(screen.getByText("회원가입"));
  input("email", email);
  const calls = fetch.mock.calls.length;
  submit(); // 아무것도 고르지 않음
  fireEvent.click(screen.getByLabelText("만 14세 이상"));
  submit(); // 동의하지 않음
  fireEvent.click(screen.getByRole("checkbox", { hidden: true }));
  fireEvent.click(screen.getByLabelText("만 14세 미만"));
  expect(screen.getByText(/보호자 동의 기능을 준비/)).toBeTruthy();
  expect((screen.getByText("인증번호 보내기") as HTMLButtonElement).disabled).toBe(true);
  submit(); // 만 14세 미만
  expect(fetch.mock.calls.length).toBe(calls);
  // 로그인으로 갔다 오면 앞에서 고른 답이 남지 않는다 (같은 컴퓨터를 다음 사람이 쓸 때)
  fireEvent.click(screen.getByText("로그인으로 돌아가기"));
  fireEvent.click(screen.getByText("회원가입"));
  expect((screen.getByLabelText("만 14세 미만") as HTMLInputElement).checked).toBe(false);
  expect((screen.getByRole("checkbox", { hidden: true }) as HTMLInputElement).checked).toBe(false);
});
