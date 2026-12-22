import { afterEach, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { AccountMenu } from "../account/AccountMenu";
import { mockApi } from "../test/helpers";
import { AccountProvider, useAccount } from "./AccountProvider";

const previous = "old@example.org";
const email = "new@example.org";
const send = "/api/auth/email-change/send";
const verify = "/api/auth/email-change/verify";

function Address() {
  return <output data-testid="address">{useAccount().user?.email}</output>;
}

afterEach(() => vi.unstubAllGlobals());

async function open(verified: unknown = true) {
  const routes: Record<string, [number, unknown]> = {
    "/api/auth/me": [200, { email: previous, email_verified: verified }],
    [send]: [200, { retry_after: 0 }],
    [verify]: [200, { email, email_verified: true }],
  };
  const fetch = mockApi(routes);
  const { container } = render(<MemoryRouter><AccountProvider><AccountMenu /><Address /></AccountProvider></MemoryRouter>);
  await screen.findByText(previous, { selector: "output" });
  const dialog = container.querySelector("dialog")!;
  dialog.open = true;
  return { dialog, fetch, routes };
}

async function requestCode() {
  const state = await open();
  fireEvent.click(screen.getByText("이메일 변경"));
  fireEvent.change(screen.getByLabelText("새 이메일"), { target: { value: email } });
  fireEvent.click(screen.getByText("인증번호 보내기"));
  await screen.findByLabelText("현재 비밀번호");
  return state;
}

function confirmChange() {
  fireEvent.change(screen.getByLabelText("인증번호 6자리"), { target: { value: "001234" } });
  fireEvent.change(screen.getByLabelText("현재 비밀번호"), { target: { value: "test-only" } });
  fireEvent.click(screen.getByText("이메일 변경 확정"));
}

it.each([false, "false", 1, null])("인증 여부가 true일 때만 이메일 변경을 허용한다 (%j)", async (value) => {
  await open(value);
  expect(screen.queryByText("이메일 변경")).toBeNull();
});

it("기존 주소를 유지하다가 서버가 확인한 새 주소만 표시한다", async () => {
  const { fetch } = await requestCode();
  expect(screen.getByTestId("address").textContent).toBe(previous);
  expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body))).toEqual({ email });
  confirmChange();
  await screen.findByText("로그인 이메일이 변경되었습니다.");
  expect(screen.getByTestId("address").textContent).toBe(email);
  expect(fetch.mock.calls.at(-1)?.[0]).toBe(verify);
  expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body))).toEqual({
    email, code: "001234", current_password: "test-only",
  });
});

it("비밀번호 오류 시 입력값을 지우고 새 번호를 받아야 다시 확인할 수 있다", async () => {
  const { routes } = await requestCode();
  routes[verify] = [403, { code: "WRONG_PASSWORD", detail: "새 번호가 필요합니다." }];
  confirmChange();
  await screen.findByRole("alert");
  const password = screen.getByLabelText("현재 비밀번호") as HTMLInputElement;
  expect(password.value).toBe("");
  expect(password.disabled).toBe(true);
  expect(screen.getByTestId("address").textContent).toBe(previous);
  fireEvent.click(screen.getByText("인증번호 재전송"));
  await screen.findByText("이메일 변경 확정");
  expect(password.disabled).toBe(false);
});

it("인증 도중 취소하면 변경 요청 없이 내 계정으로 돌아간다", async () => {
  const { fetch } = await requestCode();
  fireEvent.click(screen.getByText("취소"));
  expect(screen.getByText("로그아웃")).toBeTruthy();
  expect(screen.getByTestId("address").textContent).toBe(previous);
  expect(fetch.mock.calls.at(-1)?.[0]).toBe(send);
});

it.each([false, "false", 1, null])("인증 완료 값이 true가 아니면 기존 주소를 유지한다 (%j)", async (value) => {
  const { routes } = await requestCode();
  routes[verify] = [200, { email, email_verified: value }];
  confirmChange();
  await screen.findByRole("alert");
  expect(screen.getByTestId("address").textContent).toBe(previous);
  expect(screen.queryByText("로그인 이메일이 변경되었습니다.")).toBeNull();
});

it("주소 수정 후 취소하면 입력한 비밀번호와 번호가 남지 않는다", async () => {
  await requestCode();
  fireEvent.change(screen.getByLabelText("인증번호 6자리"), { target: { value: "012345" } });
  fireEvent.change(screen.getByLabelText("현재 비밀번호"), { target: { value: "test-only" } });
  fireEvent.click(screen.getByText("주소 수정"));
  fireEvent.click(screen.getByText("취소"));
  fireEvent.click(screen.getByText("이메일 변경"));
  expect((screen.getByLabelText("새 이메일") as HTMLInputElement).value).toBe("");
  expect(screen.queryByLabelText("현재 비밀번호")).toBeNull();
  expect(screen.queryByLabelText("인증번호 6자리")).toBeNull();
});

it("확정 도중 세션이 만료되면 내 계정 정보를 지운다", async () => {
  const { routes } = await requestCode();
  routes[verify] = [401, { code: "NOT_AUTHENTICATED", detail: "다시 로그인하세요." }];
  confirmChange();
  await screen.findByRole("button", { name: "로그인" });
  expect(screen.getByTestId("address").textContent).toBe("");
});

it("비밀번호를 5번 틀려 로그아웃되면(401) 이유를 알린다", async () => {
  const { routes } = await requestCode();
  const detail = "비밀번호를 5번 틀려 이 기기에서 로그아웃했습니다. 다시 로그인하세요.";
  routes[verify] = [401, { code: "NOT_AUTHENTICATED", detail }];
  confirmChange();
  expect(await screen.findByText(detail)).toBeTruthy();
  expect(screen.getByTestId("address").textContent).toBe("");
});
