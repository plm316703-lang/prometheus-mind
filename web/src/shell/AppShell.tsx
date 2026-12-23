// 모든 화면을 감싸는 틀: 위쪽 머리말(로고·메뉴·테마 버튼)과 본문 자리
// AccountProvider로 감싸서 머리말과 본문이 같은 로그인 상태를 본다
// 모의(mock) 기능이 켜져 있으면 머리말 아래에 경고 띠를 보여 준다 (모의 답이 실제 AI로 보이지 않게)
import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { NavLink, Link, useLocation, useMatch } from "react-router";

import { AccountMenu } from "../account/AccountMenu";
import { AccountProvider, useAccount } from "../auth/AccountProvider";
import { THEME_LABELS, useTheme } from "../design/theme";
import { useServices } from "../services";
import "./shell.css";

export function AppShell({ children }: { children: ReactNode }) {
  return <AccountProvider><Shell>{children}</Shell></AccountProvider>;
}

function Shell({ children }: { children: ReactNode }) {
  const { user, signedIn, draftOwner, setUser, retry, unavailable } = useAccount();
  const { pathname } = useLocation();
  const path = pathname.toLowerCase().replace(/\/+$/, "") || "/";
  // 라우터와 같은 방식으로 주소를 해석한다. 인코딩된 주소도 보호한다.
  const lesson = useMatch("/learn/:unitId");
  const catalog = useMatch("/learn/python");
  const study = useMatch("/study");
  const review = useMatch("/review/:recordId/:day");
  const desk = useMatch("/review");
  const growth = useMatch("/growth");
  const draft = !!(study || review || (lesson && !catalog));
  const learning = draft || !!desk || !!growth;
  const [dirty, markDirty] = useState(false);
  const owner = user?.id ?? draftOwner;
  const locked = !!draftOwner && draft;
  const pending = signedIn === null || !!unavailable;
  const hideMain = locked || !!unavailable || (pending && !!user);
  useEffect(() => { markDirty(false); }, [owner, path]);
  useEffect(() => {
    if (!dirty && !locked) return;
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = true;
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty, locked]);
  const { theme, cycle } = useTheme();
  const { mocked } = useServices();

  return (
    <div className="shell">
      <header className="shell__header" inert={locked || !!unavailable}>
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
        {!locked && !unavailable && !(pending && user) && <AccountMenu key={owner} />}
      </header>
      {mocked && (
        <p className="shell__mock" role="note">
          개발용 모의(mock) 응답을 쓰는 중입니다. 실행 결과와 AI 답은 실제가 아닙니다.
        </p>
      )}
      {unavailable ? (
        <section className="reading" role="alert">
          <p>서버에 연결할 수 없어 계정을 확인하지 못했습니다.</p>
          <button onClick={retry}>다시 시도</button>
        </section>
      ) : locked ? (
        <section className="reading">
          <h1 className="page-title">다시 로그인해 주세요</h1>
          <p>같은 계정으로 로그인하면 이 탭에서 이어갈 수 있습니다.</p>
          <p>다른 계정으로 로그인하거나 새로고침하면 작성 중인 내용이 사라집니다.</p>
          <AccountMenu />
          <button className="ghost" onClick={() => setUser(null)}>작성 내용 삭제</button>
        </section>
      ) : null}
      <main key={path === "/account" ? "account" : owner} className="shell__main" hidden={hideMain}
        inert={hideMain}
        data-draft={draft && user ? "" : undefined} data-dirty={dirty ? "" : undefined}
        onInputCapture={() => { if (draft) markDirty(true); }}>
        {learning && !user && !locked
          ? pending ? <p>계정 확인 중…</p> : <p className="reading">로그인이 필요합니다. 오른쪽 위의 로그인 버튼을 눌러 주세요.</p>
          : children}
      </main>
      <footer className="shell__footer"><Link to="/privacy">개인정보처리방침</Link></footer>
    </div>
  );
}
