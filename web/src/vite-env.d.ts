// Vite가 제공하는 타입(import.meta.env 등)을 TypeScript에 알려 준다
/// <reference types="vite/client" />

interface ImportMetaEnv {
  // "1"이면 개발용 모의 실행기·튜터를 켠다 (기본 꺼짐). services/index.tsx 참고
  readonly VITE_PROMETHEUS_MOCKS?: string;
}
