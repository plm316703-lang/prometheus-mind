// 화면이 쓰는 바깥 기능(코드 실행기, 튜터)을 한곳에서 골라 React context로 내려 준다.
//
// 앱 기본값(REAL): 실제 실행기(web/src/runner.ts) + 실제 API(api.ts의 getLesson·askTutor·saveAttempt)
// 개발용 모의(mock) 구현은 VITE_PROMETHEUS_MOCKS=1 일 때만 켠다 (기본 꺼짐).
//   켜지면 화면 위에 "개발용 모의 응답" 띠를 보여 주어, 모의 답이 실제 AI로 보이지 않게 한다.
// 테스트는 ServicesProvider에 원하는 구현을 직접 넣는다.
import { createContext, useContext } from "react";
import type { ReactNode } from "react";
import { createMockRunner } from "../mocks/runner";
import * as realRunner from "../runner"; // run·stop·onStatus를 이름으로 내보내는 모듈 = CodeRunner 모양
import { askTutor, findPassages, getLesson, saveAttempt } from "../api";
import { loadBundledLesson } from "../content/lesson";
import { mockTutor } from "../mocks/tutor";
import { mockSaveAttempt } from "../mocks/attempts";
import type { CodeRunner } from "./codeRunner";
import type { PassageFinder, TutorClient } from "./tutorClient";
import type { AttemptRequest, Lesson } from "../types";

// api.ts의 saveAttempt·getLesson과 같은 모양
export type AttemptSaver = (body: AttemptRequest) => Promise<unknown>;
export type LessonLoader = (id: string) => Promise<Lesson>;

export interface LessonServices {
  runner: CodeRunner | null; // null = 실행기가 연결되지 않음
  tutor: TutorClient | null; // null = 로컬 AI가 연결되지 않음 (사전 작성 힌트만 쓴다)
  findPassages: PassageFinder | null; // null = 단원 검색이 연결되지 않음 (「더 도움받기」를 숨긴다)
  saveAttempt: AttemptSaver | null; // null = 시도 저장 API가 연결되지 않음
  getLesson: LessonLoader; // 단원 내용 불러오기
  mocked: boolean; // 모의 구현을 쓰는 중인가 (화면에 경고 띠 표시)
}

// 개발용 모의 기능 스위치. 값이 정확히 "1"일 때만 켠다
export const MOCKS_ENABLED = import.meta.env.VITE_PROMETHEUS_MOCKS === "1";

export const DISCONNECTED: LessonServices = { runner: null, tutor: null, findPassages: null, saveAttempt: null, getLesson: loadBundledLesson, mocked: false };

// 실제로 연결된 기능 (앱 기본값)
export const REAL: LessonServices = { runner: realRunner, tutor: askTutor, findPassages, saveAttempt, getLesson, mocked: false };

export function defaultServices(): LessonServices {
  if (MOCKS_ENABLED) return { runner: createMockRunner(), tutor: mockTutor, findPassages: null, saveAttempt: mockSaveAttempt, getLesson: loadBundledLesson, mocked: true };
  return REAL;
}

const ServicesContext = createContext<LessonServices>(DISCONNECTED);

// 테스트는 value에 원하는 모의 구현을 직접 넣는다
export function ServicesProvider({ value, children }: { value: LessonServices; children: ReactNode }) {
  return <ServicesContext.Provider value={value}>{children}</ServicesContext.Provider>;
}

export function useServices(): LessonServices {
  return useContext(ServicesContext);
}
