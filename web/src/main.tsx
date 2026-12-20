// 시작점: index.html의 <div id="root"> 안에 App 컴포넌트를 그린다
// CSS 불러오는 순서: 글꼴 → 디자인 토큰(변수) → 기본 모양 → 기존 화면 클래스
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css"; // 한글 글꼴 Pretendard (SIL OFL 1.1). 필요한 글자 조각만 내려받는다
import "./design/tokens.css";
import "./design/base.css";
import "./App.css";
import { App } from "./App";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
