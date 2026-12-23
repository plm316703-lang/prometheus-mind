// 화면 주소(라우트) 정하기
//   /                        홈 (첫 방문: 소개 / 돌아온 학습자: 이어서 학습·오늘의 복습·최근 기록·미해결 질문·별자리)
//   /learn                   과정 목록 (01~11, 열린 단원만 누를 수 있다)
//   /learn/:unitId           단원 학습 (배우기 → 예측 → 작성·실행 → 가르치기 → 설명 수정 → 독립 수행)
//   /review/:recordId/:day   복습하기 (기존 ReviewView)
//   /study                   사례 학습 (기존 StudyView)
//   /growth                  성장 (기록 목록 + 준비 중인 비교·지도 자리)
//   /privacy                 개인정보처리방침 (로그인하지 않아도 볼 수 있다)
//   /account                 내 계정 (프로필, 비밀번호 변경, 로그인한 기기)
// 라우터(BrowserRouter / 테스트의 MemoryRouter)는 바깥(main.tsx, 테스트)에서 감싼다
// 단원 화면은 코드 편집기(CodeMirror)가 커서 필요할 때만 내려받는다 (lazy)
import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router";
import { AccountPage } from "./account/AccountPage";
import { HomePage } from "./home/HomePage";
import "./design/studio.css";
import "./design/pm.css"; // 통합 시안 화면 구조 (홈·복습·성장)
import { CoursePage, PythonPage } from "./pages/CoursePage";
import { GrowthPage } from "./pages/GrowthPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { PrivacyPage } from "./pages/PrivacyPage";
import { ReviewPage, ReviewHome } from "./pages/ReviewPage";
import { StudyPage } from "./pages/StudyPage";
import { AppShell } from "./shell/AppShell";

const LessonPage = lazy(() => import("./lesson/LessonPage").then((module) => ({ default: module.LessonPage })));

export function App() {
  return (
    <AppShell>
      <Suspense fallback={<p className="muted">불러오는 중…</p>}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/learn" element={<CoursePage />} />
          <Route path="/learn/python" element={<PythonPage />} />
          <Route path="/review" element={<ReviewHome />} />
          <Route path="/learn/:unitId" element={<LessonPage />} />
          <Route path="/review/:recordId/:day" element={<ReviewPage />} />
          <Route path="/study" element={<StudyPage />} />
          <Route path="/growth" element={<GrowthPage />} />
          <Route path="/account" element={<AccountPage />} />
          <Route path="/privacy" element={<PrivacyPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
    </AppShell>
  );
}
