/// <reference types="vitest/config" />
// Vite 설정 파일: 개발 서버, 빌드, 테스트(vitest)를 한곳에서 정한다
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()], // .tsx 파일의 JSX를 브라우저가 읽을 수 있게 바꿔 주는 플러그인
  server: {
    // 프록시: 화면이 /api/...로 요청하면 Vite 개발 서버가 대신 FastAPI(127.0.0.1:8000)에 전달한다.
    // 브라우저 입장에서는 같은 주소라서 FastAPI에 CORS 설정이 필요 없다 (0013)
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
  test: {
    environment: "jsdom", // 테스트에서 브라우저 대신 쓰는 가짜 화면(DOM)
  },
});
