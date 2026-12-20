// 로컬 API를 부르는 곳. 화면 컴포넌트는 fetch를 직접 쓰지 않고 이 파일의 함수만 쓴다
import { useEffect, useState } from "react";

// 서버가 오류 detail을 주지 않았을 때(예: API 서버가 꺼져 있어 Vite 프록시가 502를 돌려줄 때) 보여 줄 문구
export const NO_SERVER_DETAIL =
  "서버에서 응답을 받지 못했습니다. API 서버(uv run uvicorn ...)가 켜져 있는지 확인하세요.";

// GET 요청을 보내고 JSON을 돌려준다. 실패하면 화면에 그대로 보여 줄 문장을 담은 Error를 던진다
export async function getJson<T>(path: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path); // /api/... → Vite 프록시 → FastAPI
  } catch {
    throw new Error(NO_SERVER_DETAIL); // 네트워크 자체가 실패한 경우
  }
  if (!response.ok) {
    // FastAPI의 HTTPException은 {"detail": "..."} 모양으로 온다. 서버가 정해 둔 문구를 그대로 보여 준다
    const body = await response.json().catch(() => null); // 본문이 JSON이 아니면 null
    const detail = typeof body?.detail === "string" ? body.detail : NO_SERVER_DETAIL;
    throw new Error(`${detail} (HTTP ${response.status})`);
  }
  return (await response.json()) as T;
}

// 요청 하나의 상태: 불러오는 중 / 실패 / 성공
export type Loadable<T> =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ok"; data: T };

// 화면이 처음 그려질 때 path를 한 번 불러오는 React 훅
export function useApi<T>(path: string): Loadable<T> {
  const [state, setState] = useState<Loadable<T>>({ status: "loading" });

  useEffect(() => {
    let cancelled = false; // 응답이 오기 전에 화면이 사라지면 상태를 바꾸지 않는다
    setState({ status: "loading" });
    getJson<T>(path)
      .then((data) => !cancelled && setState({ status: "ok", data }))
      .catch((error: Error) => !cancelled && setState({ status: "error", message: error.message }));
    return () => {
      cancelled = true;
    };
  }, [path]); // path가 바뀔 때만 다시 부른다

  return state;
}
