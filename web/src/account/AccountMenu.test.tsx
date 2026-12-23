// 계정 버튼·로그인 창 테스트: shell/Account.tsx를 나눈 뒤에도 동작이 그대로인지 확인한다 (AI 작성: Claude)
import { beforeAll, describe, expect, it } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { AccountProvider, useAccount } from "../auth/AccountProvider";
import { mockApi } from "../test/helpers";
import { AccountMenu } from "./AccountMenu";

const NOT_SIGNED_IN: [number, unknown] = [401, { detail: "로그인이 필요합니다." }];
const USER = { email: "learner@example.com", display_name: null };

// jsdom에 dialog 열기·닫기가 없으면 최소한의 흉내를 넣는다 (진짜 동작은 브라우저에서 확인한다)
beforeAll(() => {
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) { this.open = true; };
  HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) { this.open = false; };
});

// 다른 화면이 읽는 로그인 상태를 글자로 보여 주는 시험용 조각
function State() {
  return <output>{String(useAccount().signedIn)}</output>;
}

function show() {
  return render(<MemoryRouter><AccountProvider><AccountMenu /><State /></AccountProvider></MemoryRouter>).container;
}

function submitLogin(container: HTMLElement) {
  // 닫힌 dialog 안의 칸은 접근성 트리에서 숨겨져 있으므로 이름(name)으로 직접 찾는다
  fireEvent.change(container.querySelector("input[name=email]")!, { target: { value: USER.email } });
  fireEvent.change(container.querySelector("input[name=password]")!, { target: { value: "any-password" } });
  fireEvent.submit(container.querySelector("form")!);
}

describe("계정 버튼과 로그인 창", () => {
  it("확인이 끝나기 전에는 버튼을 막고 상태를 '확인 중'으로 둔다", async () => {
    mockApi({ "/api/auth/me": [200, USER] });
    const container = show();
    expect(container.querySelector("output")!.textContent).toBe("null");
    expect((screen.getByRole("button", { name: "로그인" }) as HTMLButtonElement).disabled).toBe(true);
    expect(await screen.findByRole("button", { name: "내 계정" })).toBeTruthy();
    expect(container.querySelector("output")!.textContent).toBe("true");
  });

  it("로그인에 실패하면 서버 문장만 보여 준다 (상태 번호 없이)", async () => {
    const detail = "이메일 또는 비밀번호가 맞지 않습니다.";
    mockApi({ "/api/auth/me": NOT_SIGNED_IN, "/api/auth/login": [401, { detail, code: "INVALID_CREDENTIALS" }] });
    const container = show();
    submitLogin(container);
    expect((await screen.findByText(detail)).textContent).toBe(detail);
    expect(container.textContent).not.toContain("HTTP");
    expect(container.querySelector("output")!.textContent).toBe("false");
  });

  it("추가 단계가 필요하다는 403은 로그인으로 처리하지 않는다 (0021 5항)", async () => {
    const detail = "이메일 인증이 필요합니다.";
    mockApi({ "/api/auth/me": NOT_SIGNED_IN, "/api/auth/login": [403, { detail, code: "EMAIL_VERIFICATION_REQUIRED" }] });
    const container = show();
    submitLogin(container);
    expect(await screen.findByText(detail)).toBeTruthy();
    expect(container.querySelector("output")!.textContent).toBe("false");
  });

  it("로그인하면 다른 화면에도 바로 알려지고, 로그아웃하면 되돌아온다", async () => {
    const fetchMock = mockApi({
      "/api/auth/me": NOT_SIGNED_IN,
      "/api/auth/login": [200, { ...USER, deletion_cancelled: true }],
      "/api/auth/logout": [200, null],
    });
    const container = show();
    submitLogin(container);
    expect((await screen.findByRole("button", { name: "내 계정" })).textContent).toBe("L");
    expect(container.querySelector("output")!.textContent).toBe("true");
    expect(screen.getByText("탈퇴가 취소되었습니다.")).toBeTruthy();

    fireEvent.submit(container.querySelector("form")!);
    await waitFor(() => expect(container.querySelector("output")!.textContent).toBe("false"));
    expect(fetchMock.mock.calls.at(-1)![0]).toBe("/api/auth/logout");
    expect(screen.queryByText("탈퇴가 취소되었습니다.")).toBeNull();
  });

  it("회원가입은 먼저 인증번호를 요청한다", async () => {
    const send = "/api/auth/verification/send";
    const fetchMock = mockApi({ "/api/auth/me": NOT_SIGNED_IN, [send]: [200, { retry_after: 60 }] });
    const container = show();
    fireEvent.click(screen.getByText("회원가입"));
    fireEvent.click(screen.getByLabelText("만 14세 이상"));
    fireEvent.click(container.querySelector("input[name=policy]")!);
    fireEvent.change(container.querySelector("input[name=email]")!, { target: { value: USER.email } });
    fireEvent.submit(container.querySelector("form")!);
    await screen.findByText("인증번호 입력");
    expect(fetchMock.mock.calls.at(-1)![0]).toBe(send);
  });
});
