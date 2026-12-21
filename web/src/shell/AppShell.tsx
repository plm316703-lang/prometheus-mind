// 모든 화면을 감싸는 틀: 위쪽 머리말(로고·메뉴·테마 버튼)과 본문 자리
// 모의(mock) 기능이 켜져 있으면 머리말 아래에 경고 띠를 보여 준다 (모의 답이 실제 AI로 보이지 않게)
import { Account, SignedIn } from "./Account";
import { useState, type ReactNode } from "react";
import { NavLink, Link } from "react-router";

import { THEME_LABELS, useTheme } from "../design/theme";
import { useServices } from "../services";
import "./shell.css";

export function AppShell({ children }: { children: ReactNode }) {
  const { theme, cycle } = useTheme();
  const [signedIn, setSignedIn] = useState<boolean | null>(null); // null = 로그인 확인 중
  const { mocked } = useServices();

  return (
    <div className="shell">
      <header className="shell__header">
        <Link to="/" className="shell__brand" aria-label="PROMETHEUS 홈">
          <svg width="28" height="32" viewBox="0 0 32 38" aria-hidden="true">
            {/* P의 안쪽을 불꽃 모양으로 비운다. */}
            <path fill="var(--color-accent)" fillRule="evenodd" d="M4 36V12C4 7 9 6 10 1c3 3 2 6 2 6 4-2 6-4 6-7 7 4 11 9 11 15 0 8-6 13-14 13h-3v3ZM12 22c-3-6 5-9 5-14 1 5 6 7 4 12-1 2-3 3-5 3 2-2 1-4 0-6 0 3-3 3-4 5Z" />
          </svg>
          <span>PROMETHEUS</span>
        </Link>
        <nav className="shell__nav" aria-label="주요 메뉴">
          {/* end: "/"는 다른 주소의 앞부분이기도 해서, 정확히 "/"일 때만 선택 표시 */}
          <NavLink to="/" end>
            홈
          </NavLink>
          <NavLink to="/learn">학습</NavLink>
          <NavLink to="/review">복습</NavLink>
          <NavLink to="/growth">성장</NavLink>
        </nav>
        <button type="button" className="ghost shell__theme" onClick={cycle} aria-label={`화면 테마: ${THEME_LABELS[theme]} (눌러서 바꾸기)`}>
          {theme === "dark" ? "◐" : theme === "light" ? "○" : "◑"}
          <span className="shell__theme-label">{THEME_LABELS[theme]}</span>
        </button>
        <Account onChange={setSignedIn} />
      </header>
      {mocked && (
        <p className="shell__mock" role="note">
          개발용 모의(mock) 응답을 쓰는 중입니다. 실행 결과와 AI 답은 실제가 아닙니다.
        </p>
      )}
      <main className="shell__main"><SignedIn.Provider value={signedIn}>{children}</SignedIn.Provider></main>
    </div>
  );
}
