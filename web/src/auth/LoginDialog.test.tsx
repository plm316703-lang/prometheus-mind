// 인증번호 판정은 서버의 책임이다. 여기서는 서버 응답에 따른 화면과 로그인 상태만 확인한다.
import { afterEach, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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
  const { container } = render(<AccountProvider><AccountMenu /><State /></AccountProvider>);
  await waitFor(() => expect(container.querySelector("output")?.textContent).toBe("false"));
  const dialog = container.querySelector("dialog")!;
  dialog.open = true;
  dialog.close = vi.fn();
  const input = (name: string, value: string) =>
    fireEvent.change(dialog.querySelector("input[name=" + name + "]")!, { target: { value } });
  const submit = () => fireEvent.submit(dialog.querySelector("form")!);
  return { routes, fetch, dialog, input, submit };
}

it("가입은 이메일 확인 뒤에만 비밀번호를 받고 가입 완료 응답에서 로그인한다", async () => {
  const { fetch, dialog, input, submit } = await openDialog();
  fireEvent.click(screen.getByText("회원가입"));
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
  const { routes, input, submit } = await openDialog();
  fireEvent.click(screen.getByText("회원가입"));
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
  const { routes, dialog, input, submit } = await openDialog();
  fireEvent.click(screen.getByText("회원가입"));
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
