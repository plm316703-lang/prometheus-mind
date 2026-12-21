// 진짜 브라우저 테스트(Playwright) 설정 — 실행기 격리 증명 (결정 0020, AI 작성: Claude)
//
// 실행: npm run test:e2e
//   처음 한 번은 브라우저를 받아야 한다: npx playwright install chromium
//   이미 설치된 Chrome을 쓰려면: PLAYWRIGHT_CHROMIUM_EXECUTABLE=크롬경로 npm run test:e2e
//
// 이 테스트는 Vite 개발 서버를 직접 켠다 (webServer). 개발 서버의 /api 프록시가 가리키는 곳은
// 진짜 API가 아니라 테스트가 켜는 "감시 서버"(e2e/canary.ts, 포트 5197)다 → 방 밖으로 새는 요청이 있으면 감시 서버가 센다
import { defineConfig } from "@playwright/test";
import { CANARY_PORT } from "./e2e/canary";

const WEB_PORT = 5189;
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;

export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,        // 처음 Python을 켜는 시간까지 넉넉히
  workers: 1,              // 감시 서버를 하나만 쓰므로 차례로 돈다
  retries: 0,              // 보안 테스트는 "가끔 통과"를 허용하지 않는다
  use: {
    baseURL: `http://127.0.0.1:${WEB_PORT}`,
    browserName: "chromium",
    launchOptions: executablePath ? { executablePath } : {},
  },
  webServer: {
    command: `npm run dev -- --port ${WEB_PORT} --strictPort --host 127.0.0.1`,
    url: `http://127.0.0.1:${WEB_PORT}/`,
    reuseExistingServer: false,
    timeout: 120_000,
    env: { PROMETHEUS_API_PORT: String(CANARY_PORT) }, // vite.config.ts의 /api 프록시 → 감시 서버
  },
});
