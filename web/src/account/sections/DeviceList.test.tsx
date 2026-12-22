// ③ 화면 조각 계층 테스트: 서버 없이, 받은 값대로 그리는지만 확인한다 (AI 작성: Claude)
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Device } from "../accountApi";
import { DeviceList } from "./DeviceList";

const WINDOWS: Device = { id: "a", user_agent: "Windows NT 10.0 Chrome/143.0", created_at: "2026-12-20T01:00:00+00:00", last_seen_at: null, current: true };
const PHONE: Device = { ...WINDOWS, id: "b", user_agent: "iPhone Safari/604.1", current: false };
const MAC: Device = { ...WINDOWS, id: "c", user_agent: "Mac OS X Firefox/140.0", current: false };

describe("DeviceList", () => {
  it("지금 기기는 표시만 하고, 다른 기기에만 로그아웃 버튼을 둔다", () => {
    render(<DeviceList devices={[WINDOWS, PHONE]} busyId={null} onLogout={() => {}} />);
    expect(screen.getAllByText("이 기기")).toHaveLength(1);
    expect(screen.getAllByRole("button").map((b) => b.getAttribute("aria-label"))).toEqual(["iPhone · Safari 로그아웃"]);
  });

  it("버튼을 누르면 어느 기기인지 알린다", () => {
    const onLogout = vi.fn();
    render(<DeviceList devices={[WINDOWS, PHONE, MAC]} busyId={null} onLogout={onLogout} />);
    fireEvent.click(screen.getByRole("button", { name: "Mac · Firefox 로그아웃" }));
    expect(onLogout.mock.calls).toEqual([[MAC]]);
  });

  it("처리 중이면 그 기기에 '처리 중…'을 보이고 모든 버튼을 막는다", () => {
    render(<DeviceList devices={[WINDOWS, PHONE, MAC]} busyId="b" onLogout={() => {}} />);
    const buttons = screen.getAllByRole("button") as HTMLButtonElement[];
    expect(buttons.map((b) => b.textContent)).toEqual(["처리 중…", "로그아웃"]);
    expect(buttons.every((b) => b.disabled)).toBe(true);
  });

  it("기기가 없으면 안내를 보여 준다", () => {
    render(<DeviceList devices={[]} busyId={null} onLogout={() => {}} />);
    expect(screen.getByText("표시할 기기가 없습니다.")).toBeTruthy();
  });
});
