// Pyodide 파일 내려받기 (결정 0020, AI 작성: Claude)
// 바깥(우리 사이트)이 /pyodide/... 에서 파일을 받아 격리된 방에 넘긴다. 방 안은 네트워크를 쓰지 않는다.
// 한 번 받은 파일은 이 페이지가 열려 있는 동안 메모리에 두고 재사용한다 (방을 다시 만들 때 또 받지 않게).
// 브라우저 캐시 덕분에 다음 방문 때도 대개 다시 내려받지 않는다.

// scripts/copy-pyodide.mjs의 FILES와 같아야 한다
export const PYODIDE_FILES = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"] as const;

export type PyodideFiles = Record<(typeof PYODIDE_FILES)[number], ArrayBuffer>;

let cached: Promise<PyodideFiles> | null = null;

export function loadPyodideFiles(base = "/pyodide/"): Promise<PyodideFiles> {
  if (!cached) {
    cached = (async () => {
      const entries = await Promise.all(
        PYODIDE_FILES.map(async (name) => {
          const response = await fetch(base + name);
          if (!response.ok) throw new Error(`실행기 파일을 받지 못했습니다: ${name} (${response.status})`);
          return [name, await response.arrayBuffer()] as const;
        }),
      );
      return Object.fromEntries(entries) as PyodideFiles;
    })();
    cached.catch(() => { cached = null; }); // 실패하면 다음에 다시 시도할 수 있게
  }
  return cached;
}
