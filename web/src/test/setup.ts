// 모든 테스트 파일에 공통으로 붙는 준비 (vite.config.ts의 test.setupFiles)
// 테스트가 끝날 때마다 그린 화면을 지운다.
// vitest는 전역(globals) 모드가 아니라서 Testing Library가 스스로 지우지 못한다.
// 파일마다 afterEach(cleanup)을 적던 것을 한 곳으로 모았다 (빠뜨린 파일이 있어도 화면이 남지 않게)
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => {
  cleanup();
});
