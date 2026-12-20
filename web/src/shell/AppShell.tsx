// 모든 화면을 감싸는 틀: 위쪽 머리말(로고·메뉴·테마 버튼)과 본문 자리
// 모의(mock) 기능이 켜져 있으면 머리말 아래에 경고 띠를 보여 준다 (모의 답이 실제 AI로 보이지 않게)
import type { ReactNode } from "react";
import { NavLink, Link } from "react-router";
import { Flame } from "../design/Flame";
import { THEME_LABELS, useTheme } from "../design/theme";
import { useServices } from "../services";
import "./shell.css";

export function AppShell({ children }: { children: ReactNode }) {
  const { theme, cycle } = useTheme();
  const { mocked } = useServices();

  return (
    <div className="shell">
      <header className="shell__header">
        <Link to="/" className="shell__brand" aria-label="PROMETHEUS 홈">
          <Flame size={22} />
          <span>PROMETHEUS</span>
        </Link>
        <nav className="shell__nav" aria-label="주요 메뉴">
          {/* end: "/"는 다른 주소의 앞부분이기도 해서, 정확히 "/"일 때만 선택 표시 */}
          <NavLink to="/" end>
            홈
          </NavLink>
          <NavLink to="/learn">배우기</NavLink>
          <NavLink to="/growth">성장</NavLink>
        </nav>
        <button type="button" className="ghost shell__theme" onClick={cycle} aria-label={`화면 테마: ${THEME_LABELS[theme]} (눌러서 바꾸기)`}>
          {theme === "dark" ? "◐" : theme === "light" ? "○" : "◑"}
          <span className="shell__theme-label">{THEME_LABELS[theme]}</span>
        </button>
      </header>
      {mocked && (
        <p className="shell__mock" role="note">
          개발용 모의(mock) 응답을 쓰는 중입니다. 실행 결과와 AI 답은 실제가 아닙니다.
        </p>
      )}
      <main className="shell__main">{children}</main>
    </div>
  );
}
