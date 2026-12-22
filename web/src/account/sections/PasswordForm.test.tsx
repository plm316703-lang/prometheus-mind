// ③ 화면 조각 계층 테스트: 비밀번호 입력 칸 (AI 작성: Claude)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { PasswordForm } from "./PasswordForm";

const field = (label: string) => screen.getByLabelText(label) as HTMLInputElement;
const LABELS = ["현재 비밀번호", "새 비밀번호", "새 비밀번호 확인"];

function fill() {
  LABELS.forEach((label, i) => fireEvent.change(field(label), { target: { value: `password-${i}` } }));
}
const submit = () => act(async () => void fireEvent.submit(screen.getByRole("button", { name: "비밀번호 변경" }).closest("form")!));

describe("PasswordForm", () => {
  it("세 칸의 값을 넘기고, 성공하면 칸을 비운다", async () => {
    const onSubmit = vi.fn(async () => true);
    render(<PasswordForm email="a@example.com" busy={false} onSubmit={onSubmit} />);
    fill();
    await submit();
    expect(onSubmit.mock.calls).toEqual([[{ current: "password-0", next: "password-1", confirm: "password-2" }]]);
    expect(LABELS.map((label) => field(label).value)).toEqual(["", "", ""]);
  });

  it("실패하면 적은 내용을 남긴다", async () => {
    render(<PasswordForm email="a@example.com" busy={false} onSubmit={async () => false} />);
    fill();
    await submit();
    expect(field("현재 비밀번호").value).toBe("password-0");
  });

  it("처음에는 가려져 있고, 보기를 누르면 세 칸이 모두 보인다", () => {
    render(<PasswordForm email="a@example.com" busy={false} onSubmit={async () => true} />);
    const types = () => LABELS.map((label) => field(label).type);
    expect(types()).toEqual(["password", "password", "password"]);
    fireEvent.click(screen.getByRole("button", { name: "비밀번호 보기" }));
    expect(types()).toEqual(["text", "text", "text"]);
  });

  it("처리 중이면 변경 버튼을 막는다", () => {
    render(<PasswordForm email="a@example.com" busy onSubmit={async () => true} />);
    expect((screen.getByRole("button", { name: "처리 중…" }) as HTMLButtonElement).disabled).toBe(true);
  });
});
