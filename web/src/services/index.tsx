// 화면이 쓰는 바깥 기능(코드 실행기, 튜터)을 한곳에서 골라 React context로 내려 준다.
//
// 지금 상태
//   - 실제 실행기(web/src/runner.ts)와 튜터 API(api.ts의 askTutor)는 Codex가 만드는 중이라 아직 없다.
//     → 기본값은 둘 다 null(연결 안 됨). 화면은 "아직 연결되지 않았습니다"를 보여 주고, 힌트는 사전 작성본만 쓴다.
//   - 개발용 모의(mock) 구현은 VITE_PROMETHEUS_MOCKS=1 일 때만 켠다 (기본 꺼짐).
//     켜지면 화면 위에 "개발용 모의 응답" 띠를 보여 주어, 모의 답이 실제 AI로 보이지 않게 한다.
//
// 실제 연결 방법 (runner.ts·askTutor가 main에 들어온 뒤 이 파일만 고친다)
//   import * as realRunner from "../runner";
//   import { askTutor } from "../api";
//   const REAL: LessonServices = { runner: realRunner, tutor: askTutor, mocked: false };
import { createContext, useContext } from "react";
import type { ReactNode } from "react";
import { createMockRunner } from "../mocks/runner";
import { mockTutor } from "../mocks/tutor";
import type { CodeRunner } from "./codeRunner";
import type { TutorClient } from "./tutorClient";

export interface LessonServices {
  runner: CodeRunner | null; // null = 실행기가 연결되지 않음
  tutor: TutorClient | null; // null = 로컬 AI가 연결되지 않음 (사전 작성 힌트만 쓴다)
  mocked: boolean; // 모의 구현을 쓰는 중인가 (화면에 경고 띠 표시)
}

// 개발용 모의 기능 스위치. 값이 정확히 "1"일 때만 켠다
export const MOCKS_ENABLED = import.meta.env.VITE_PROMETHEUS_MOCKS === "1";

export const DISCONNECTED: LessonServices = { runner: null, tutor: null, mocked: false };

export function defaultServices(): LessonServices {
  if (MOCKS_ENABLED) return { runner: createMockRunner(), tutor: mockTutor, mocked: true };
  return DISCONNECTED;
}

const ServicesContext = createContext<LessonServices>(DISCONNECTED);

// 테스트는 value에 원하는 모의 구현을 직접 넣는다
export function ServicesProvider({ value, children }: { value: LessonServices; children: ReactNode }) {
  return <ServicesContext.Provider value={value}>{children}</ServicesContext.Provider>;
}

export function useServices(): LessonServices {
  return useContext(ServicesContext);
}
