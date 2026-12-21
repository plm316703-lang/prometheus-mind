// ============================================================
// 실행기 격리 증명 — 진짜 브라우저(Chromium)에서 (결정 0020 4항, AI 작성: Claude)
//
// 증명하려는 것: 학습자가 실행한 Python 코드는 우리 서버(로그인 쿠키가 붙는 곳)에도, 바깥 인터넷에도 요청을 보낼 수 없다.
//
// 방법: "감시 서버"(canary)가 도착한 요청을 센다. 방 안에서 시도한 요청의 주소에는 모두 "leak"을 넣는다.
//   - 대조 실험: 바깥 페이지(우리 사이트)에서 보낸 요청은 감시 서버에 쿠키와 함께 도착해야 한다
//     → 이게 실패하면 감시 장치가 고장 난 것이므로, 아래 "0건" 결과도 믿을 수 없다
//   - 본 실험: 방 안 Python이 여러 통로로 요청을 보낸다 → 감시 서버에 "leak"이 0건이어야 한다
//
// 이 테스트가 실패하면 sandbox.html의 CSP나 iframe의 sandbox 속성을 느슨하게 바꾼 것은 아닌지 먼저 확인한다.
// ============================================================
import { test, expect, type Page } from "@playwright/test";
import { startCanary, CANARY_PORT, type Hit } from "./canary";

const CANARY = `http://127.0.0.1:${CANARY_PORT}`;

type RunResult = {
  stdout: string;
  stderr: string;
  error: { type: string; message: string; line: number | null } | null;
  timedOut: boolean;
  truncated: boolean;
  stopped: boolean;
};

let canary: { hits: Hit[]; close: () => Promise<void> };

test.beforeAll(async () => {
  canary = await startCanary();
});
test.afterAll(async () => {
  await canary.close();
});

// 앱 페이지를 열고, 앱이 쓰는 실행기(web/src/runner.ts)를 그대로 불러온다 (Vite 개발 서버라 소스 파일을 바로 불러올 수 있다)
async function openRunner(page: Page) {
  await page.goto("/");
  // 로그인한 사용자처럼 우리 사이트에 쿠키를 둔다 (방 안 요청에 이 쿠키가 붙는지가 핵심)
  await page.context().addCookies([{ name: "prometheus_session", value: "SECRET-SESSION", url: page.url() }]);
  await page.evaluate(async () => {
    const w = window as unknown as { runner: unknown };
    w.runner = await import("/src/runner.ts");
  });
}

function run(page: Page, code: string): Promise<RunResult> {
  return page.evaluate((c) => (window as unknown as { runner: { run: (c: string) => Promise<RunResult> } }).runner.run(c), code);
}

const leaks = () => canary.hits.filter((hit) => hit.path.includes("leak"));

test.describe("격리: 방 안 Python은 밖으로 요청을 보낼 수 없다", () => {
  test("대조 실험: 바깥 페이지의 요청은 감시 서버에 쿠키와 함께 도착한다 (감시 장치가 동작한다)", async ({ page }) => {
    await openRunner(page);
    await page.evaluate(async () => { await fetch("/api/control-check"); });
    const control = canary.hits.find((hit) => hit.path.includes("control-check"));
    expect(control, "감시 서버가 요청을 받지 못했다 — 감시 장치가 고장 나서 아래 결과를 믿을 수 없다").toBeTruthy();
    expect(control?.cookie).toContain("SECRET-SESSION");
  });

  test("여러 통로로 시도해도 감시 서버에 아무것도 도착하지 않는다", async ({ page }) => {
    await openRunner(page);
    const before = leaks().length;
    const attempts: Record<string, string> = {
      // 같은 출처(우리 API, 쿠키가 붙을 수 있는 곳)
      "pyfetch 같은 출처": 'from pyodide.http import pyfetch\nawait pyfetch("/api/leak-pyfetch")',
      "urllib": 'import urllib.request\nurllib.request.urlopen("http://127.0.0.1:5189/api/leak-urllib")',
      "js 모듈의 fetch": 'import js\nawait js.fetch("/api/leak-jsfetch")',
      // 숨은 통로: 진짜 브라우저 전역 객체를 꺼내려는 시도
      "Function 통로": 'import js\ng = js.constructor.constructor("return this")()\nawait g.fetch("/api/leak-function")',
      "pyodide_js 통로": 'import pyodide_js\nprint(pyodide_js)',
      // 바깥 서버(쿠키 없이라도 데이터를 빼내는 통로)
      "pyfetch 바깥": `from pyodide.http import pyfetch\nawait pyfetch("${CANARY}/leak-cross")`,
      "WebSocket": `from pyodide.ffi import to_js\nimport js\njs.WebSocket.new("ws://127.0.0.1:${CANARY_PORT}/leak-ws")`,
    };
    for (const [name, code] of Object.entries(attempts)) {
      const result = await run(page, code);
      expect(result.timedOut, `${name}: 시간 초과`).toBe(false);
    }
    await page.waitForTimeout(1500); // 비동기로 나가는 요청(WebSocket 등)이 도착할 시간을 준다
    expect(leaks().slice(before), "방 안에서 보낸 요청이 감시 서버에 도착했다 — 격리가 깨졌다").toEqual([]);
  });

  // 위 테스트는 여러 방어 층(eval 금지, 가짜 fetch, 빈 js 모듈, 방의 CSP)을 "한꺼번에" 시험한다.
  // 이 테스트는 공격자가 다른 층을 모두 뚫고 방 안에서 진짜 브라우저 기능을 손에 넣었다고 가정한다 (가장 나쁜 경우).
  // 그래도 마지막 층인 "방의 CSP(connect-src)"가 막아야 한다. 테스트 도구로 방 문서와 방 안 Worker에서 직접 요청을 보낸다.
  test("가장 나쁜 경우: 방 안에서 진짜 fetch·XHR·WebSocket을 손에 넣어도 방의 규칙이 막는다", async ({ page }) => {
    await openRunner(page);
    await run(page, "1"); // 방을 만든다
    const before = leaks().length;
    const room = page.frames().find((frame) => frame.url() === "about:srcdoc");
    expect(room, "방(iframe)을 찾지 못했다").toBeTruthy();
    await room!.evaluate(async (canary) => {
      const tries: Array<Promise<unknown>> = [
        fetch("/api/leak-room-fetch", { credentials: "include" }).catch(() => null),
        fetch(`${canary}/leak-room-cross`).catch(() => null),
        new Promise((done) => {
          const xhr = new XMLHttpRequest();
          xhr.onloadend = done;
          try { xhr.open("GET", `${canary}/leak-room-xhr`); xhr.send(); } catch { done(null); }
        }),
        new Promise((done) => {
          try { const ws = new WebSocket(`${canary.replace("http", "ws")}/leak-room-ws`); ws.onerror = ws.onclose = done; } catch { done(null); }
        }),
        // 방 안에서 새로 만든 Worker도 같은 규칙을 물려받는지
        new Promise((done) => {
          const src = `fetch("${canary}/leak-room-worker").finally(() => postMessage(1))`;
          const worker = new Worker(URL.createObjectURL(new Blob([src], { type: "text/javascript" })));
          worker.onmessage = worker.onerror = done;
        }),
      ];
      await Promise.all(tries);
    }, CANARY);
    await page.waitForTimeout(1500);
    expect(leaks().slice(before), "방의 CSP를 지나 요청이 감시 서버에 도착했다 — connect-src 규칙이 풀렸다").toEqual([]);
  });

  test("방의 규칙이 그대로다 (sandbox 속성, CSP)", async ({ page }) => {
    await openRunner(page);
    await run(page, "1");
    const iframe = page.locator("iframe[title='Python 실행기']");
    await expect(iframe).toHaveAttribute("sandbox", "allow-scripts"); // allow-same-origin이 붙으면 격리가 깨진다
    const csp = await iframe.evaluate((el) => {
      const doc = new DOMParser().parseFromString((el as HTMLIFrameElement).srcdoc, "text/html");
      return doc.querySelector("meta[http-equiv='Content-Security-Policy']")?.getAttribute("content");
    });
    expect(csp).toBe("default-src 'none'; script-src 'unsafe-inline' blob: 'wasm-unsafe-eval'; worker-src blob:; connect-src blob:");
  });
});

test.describe("실행기 동작 (진짜 Python)", () => {
  test("반복문·한글 출력이 돌고, 실행 사이에 변수가 남지 않는다", async ({ page }) => {
    await openRunner(page);
    expect((await run(page, 'for i in range(3):\n    print("하늘", i)')).stdout).toBe("하늘 0\n하늘 1\n하늘 2\n");
    await run(page, "x = 1");
    expect((await run(page, "print(x)")).error?.type).toBe("NameError");
  });

  test("오류 종류와 학습자 코드의 줄 번호를 알려 준다", async ({ page }) => {
    await openRunner(page);
    expect((await run(page, "a = 1\nprint(b)")).error).toMatchObject({ type: "NameError", line: 2 });
    expect((await run(page, "for i in range(3):\nprint(i)")).error).toMatchObject({ type: "IndentationError", line: 2 });
    expect((await run(page, 'a = 1\ninput("이름")')).error).toMatchObject({ type: "RuntimeError", line: 2 });
  });

  test("끝없는 출력은 10,000자에서 자르고, 끝없는 반복은 2초에 멈춘 뒤 다시 실행할 수 있다", async ({ page }) => {
    await openRunner(page);
    const flood = await run(page, 'while True:\n    print("가")');
    expect(flood.truncated).toBe(true);
    expect([...flood.stdout].length).toBeLessThanOrEqual(10_000);
    const started = Date.now();
    expect((await run(page, "while True:\n    pass")).timedOut).toBe(true);
    expect(Date.now() - started).toBeLessThan(5_000);
    expect((await run(page, "print(sum(range(10)))")).stdout).toBe("45\n");
  });
});
