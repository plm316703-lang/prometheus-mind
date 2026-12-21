// ============================================================
// Pyodide 파일을 node_modules에서 public/pyodide/로 복사한다 (결정 0020, AI 작성: Claude)
//
// 왜 복사하나: Pyodide를 외부 CDN이 아니라 "우리 서버"가 직접 제공하려고 (로컬 우선, 인터넷 끊겨도 동작)
//   public/ 안의 파일은 Vite가 /pyodide/... 주소로 그대로 내보낸다 (개발 서버·빌드 모두)
// 언제 실행되나: npm run dev / npm run build 바로 전에 자동으로 (package.json의 predev·prebuild)
// 복사한 파일은 Git에 올리지 않는다 (web/.gitignore). package-lock.json이 버전을 고정한다
// ============================================================
import { copyFileSync, mkdirSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const web = join(dirname(fileURLToPath(import.meta.url)), "..");
const from = join(web, "node_modules", "pyodide");
const to = join(web, "public", "pyodide");

// 실행기가 쓰는 파일 5개 (web/src/runner/assets.ts의 PYODIDE_FILES와 같아야 한다)
const FILES = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"];

mkdirSync(to, { recursive: true });
for (const name of FILES) {
  copyFileSync(join(from, name), join(to, name));
}
const total = FILES.reduce((sum, name) => sum + statSync(join(to, name)).size, 0);
console.log(`Pyodide 파일 ${FILES.length}개를 public/pyodide/에 복사했습니다 (${(total / 1e6).toFixed(1)} MB)`);
