/// <reference types="vitest/config" />
// Vite 설정 파일: 개발 서버, 빌드, 테스트(vitest)를 한곳에서 정한다
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// run.sh가 알려 준 API 포트 (없으면 8000). Node 타입(@types/node)을 새로 들이지 않으려고 globalThis로 읽는다
const nodeEnv = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env;
const apiPort = nodeEnv?.PROMETHEUS_API_PORT ?? "8000";

export default defineConfig({
  plugins: [react()], // .tsx 파일의 JSX를 브라우저가 읽을 수 있게 바꿔 주는 플러그인
  server: {
    // GitHub Codespaces는 화면을 https://<이름>-5173.app.github.dev 주소로 열어 준다.
    // Vite는 모르는 주소에서 온 요청을 막으므로(보안 기능), Codespaces 주소만 허용한다.
    allowedHosts: [".app.github.dev"],
    // 학습 내용(content/python/units/*.json)은 web/ 바깥 저장소 루트에 있다. 개발 서버가 그 폴더 파일을 읽을 수 있게 허용한다
    fs: { allow: [".."] },
    // 프록시: 화면이 /api/...로 요청하면 Vite 개발 서버가 대신 FastAPI(127.0.0.1:8000)에 전달한다.
    // 브라우저 입장에서는 같은 주소라서 FastAPI에 CORS 설정이 필요 없다 (0013)
    // API 포트는 보통 8000이다. run.sh가 다른 포트로 켤 때(테스트)는 PROMETHEUS_API_PORT로 알려 준다.
    proxy: {
      "/api": `http://127.0.0.1:${apiPort}`,
    },
  },
  test: {
    environment: "jsdom", // 테스트에서 브라우저 대신 쓰는 가짜 화면(DOM)
    include: ["src/**/*.test.{ts,tsx}"], // e2e/(진짜 브라우저 테스트, Playwright)는 vitest가 돌리지 않는다
    setupFiles: ["src/test/setup.ts"], // 테스트마다 화면 정리 (cleanup)
  },
});
