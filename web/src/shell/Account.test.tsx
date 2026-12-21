// 로그인 창 테스트: 실패 문구에 "(HTTP 401)" 같은 번호를 붙이지 않는다 (AI 작성: Claude)
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { mockApi } from "../test/helpers";
import { Account } from "./Account";

describe("로그인 창", () => {
  it("로그인에 실패하면 서버 문장만 보여 준다 (상태 번호 없이)", async () => {
    const detail = "이메일 또는 비밀번호가 맞지 않습니다.";
    mockApi({ "/api/auth/me": [401, { detail: "로그인이 필요합니다." }], "/api/auth/login": [401, { detail }] });
    const onChange = vi.fn();
    const { container } = render(<Account onChange={onChange} />);
    // 닫힌 dialog 안의 칸은 접근성 트리에서 숨겨져 있으므로 이름(name)으로 직접 찾는다
    fireEvent.change(container.querySelector("input[name=email]")!, { target: { value: "a@example.com" } });
    fireEvent.change(container.querySelector("input[name=password]")!, { target: { value: "wrong-password" } });
    fireEvent.submit(container.querySelector("form")!);
    const message = await screen.findByText(detail);
    expect(message.textContent).toBe(detail);
    expect(container.textContent).not.toContain("HTTP");
    expect(onChange).toHaveBeenLastCalledWith(false); // 확인 결과: 로그인 안 함
  });
});
