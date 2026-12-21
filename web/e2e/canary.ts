// 감시 서버 (결정 0020, AI 작성: Claude)
// 방 안의 Python이 보낸 요청이 "도착하면" 기록한다. 격리가 제대로라면 방 안에서 온 기록은 0건이어야 한다.
// 일부러 가장 느슨하게 만든다: CORS를 모두 허용하고, 어떤 주소든 200으로 답한다 → CORS가 아니라 "방의 규칙"이 막는지 본다
// 앱 화면이 부르는 보통 API(/api/attempts 등)에는 빈 목록 []을 돌려준다 (화면이 오류 없이 뜨게)
// 이 파일은 Node에서 돈다(Playwright가 직접 변환). web/tsconfig.json의 검사 대상이 아니다 (Node 타입을 들이지 않으려고)
import { createServer, type Server } from "node:http";

export const CANARY_PORT = 5197;

export interface Hit {
  path: string;
  cookie: string | null;
}

export function startCanary(): Promise<{ hits: Hit[]; close: () => Promise<void> }> {
  const hits: Hit[] = [];
  const server: Server = createServer((req, res) => {
    hits.push({ path: req.url ?? "", cookie: req.headers.cookie ?? null });
    res.writeHead(200, {
      "Content-Type": "application/json",
      "Access-Control-Allow-Origin": req.headers.origin ?? "*",
      "Access-Control-Allow-Credentials": "true",
    });
    const watched = /leak|control/.test(req.url ?? "");
    res.end(watched ? '{"secret":"감시 서버가 돌려준 비밀"}' : "[]");
  });
  // WebSocket 연결 시도도 기록한다 (요청이 도착했다는 사실만 보면 된다)
  server.on("upgrade", (req, socket) => {
    hits.push({ path: req.url ?? "", cookie: req.headers.cookie ?? null });
    socket.destroy();
  });
  return new Promise((resolve) => {
    server.listen(CANARY_PORT, "127.0.0.1", () =>
      resolve({ hits, close: () => new Promise((done) => server.close(() => done())) }),
    );
  });
}
