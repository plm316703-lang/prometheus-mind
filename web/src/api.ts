// 로컬 API를 부르는 곳. 화면 컴포넌트는 fetch를 직접 쓰지 않고 이 파일의 함수만 쓴다
import type { Attempt, AttemptRequest, Lesson, OutsideNotice, PassageRequest, PassageResponse, TutorRequest, TutorResponse } from "./types";
import { sessionRequest, sessionSignal } from "./auth/session";
import { useEffect, useState } from "react";

// 서버가 오류 detail을 주지 않았을 때(예: API 서버가 꺼져 있어 Vite 프록시가 502를 돌려줄 때) 보여 줄 문구
export const NO_SERVER_DETAIL =
  "서버에서 응답을 받지 못했습니다. API 서버(uv run uvicorn ...)가 켜져 있는지 확인하세요.";

// 서버가 보낸 오류 본문에서 화면에 보여 줄 문장을 꺼낸다
// - HTTPException(400·404·409·500): {"detail": "정해 둔 문장"} → 문장 그대로
// - 요청 모양 오류(422, Pydantic): {"detail": [{"loc": [...], "msg": "..."}, ...]} → 칸 이름과 메시지를 이어 붙인다
function errorDetail(body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const lines = detail.map((item: { loc?: unknown[]; msg?: string }) => {
      const where = (item.loc ?? []).filter((part) => part !== "body").join(".");
      return where ? `${where}: ${item.msg}` : String(item.msg);
    });
    return `입력 모양이 맞지 않습니다 — ${lines.join(" / ")}`;
  }
  return NO_SERVER_DETAIL;
}

// 서버가 보낸 오류 이름을 꺼낸다 (결정 0021 5항, 예: "EMAIL_VERIFICATION_REQUIRED"). 없거나 글자가 아니면 undefined
function errorCode(body: unknown): string | undefined {
  const code = (body as { code?: unknown } | null)?.code;
  return typeof code === "string" ? code : undefined;
}

// 서버가 실패로 답했을 때 던지는 오류
// - message: "문장 (HTTP 500)" — 개발 중 원인을 찾기 쉽게 상태 번호를 붙인다 (기존 화면은 그대로 이것을 보여 준다)
// - detail: 문장만 — 로그인 창처럼 사용자에게 보여 줄 곳은 번호 없이 이것을 쓴다
// - code: 오류 이름 — 화면을 나눌 때는 문장이 아니라 이것으로 구분한다 (문장은 바뀔 수 있어서)
export class ApiError extends Error {
  constructor(
    readonly detail: string,
    readonly status: number,
    readonly code?: string,
    readonly deleteAfter?: string,
  ) {
    super(`${detail} (HTTP ${status})`);
  }
}

// 튜터가 거절한 질문을 사전 작성 힌트로 대체하지 않는다.
export function learningNotice(error: unknown) {
  if (!(error instanceof ApiError)) return;
  if (error.status === 401) return "로그인을 확인한 뒤 다시 보내 주세요.";
  if (error.status === 413 || error.status === 429) return error.detail;
}

// 요청을 보내고 성공한 응답을 돌려준다. 실패하면 화면에 그대로 보여 줄 문장을 담은 Error를 던진다
async function request(path: string, init?: RequestInit): Promise<Response> {
  const session = sessionRequest(path, init);
  // 다른 탭에서 쿠키가 바뀌었으면 이전 탭의 초안을 전송하지 않는다.
  // 확인 직후의 변경까지 막으려면 서버에서도 세션 전환을 감지해야 한다.
  if (session.learning && session.owner && init?.method === "POST") {
    let current;
    try {
      current = await getJson<{ id: string }>("/api/auth/me");
    } catch (error) {
      if (error instanceof ApiError && error.status === 401 && !session.signal.aborted)
        window.dispatchEvent(new Event("pm-expired"));
      throw error;
    }
    session.signal.throwIfAborted();
    if (current.id !== session.owner) {
      window.dispatchEvent(new Event("pm-account-changed"));
      throw new Error("계정이 바뀌어 요청을 취소했습니다.");
    }
  }
  let response: Response;
  try {
    response = await fetch(path, session.options);
    session.signal.throwIfAborted();
  } catch (error) {
    if (session.options.signal.aborted) throw error;
    throw new Error(NO_SERVER_DETAIL); // 네트워크 자체가 실패한 경우
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null); // 본문이 JSON이 아니면 null
    session.signal.throwIfAborted();
    if (session.learning && response.status === 401) window.dispatchEvent(new Event("pm-expired"));
    if (session.learning && errorCode(body) === "ACCOUNT_CHANGED") window.dispatchEvent(new Event("pm-account-changed"));
    const deadline = typeof body?.delete_after === "string" ? body.delete_after : undefined;
    const detail = session.learning && response.status === 413
      ? "요청 크기가 512KB를 넘었습니다. 내용을 줄여 다시 시도해 주세요."
      : session.learning && response.status === 429
        ? "요청 횟수 제한에 도달했습니다. 잠시 뒤 다시 시도해 주세요."
        : errorDetail(body);
    throw new ApiError(detail, response.status, errorCode(body), deadline);
  }
  return response;
}

// 요청을 보내고 JSON을 돌려준다
async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const signal = sessionSignal();
  const response = await request(path, init);
  if (response.status === 204) return undefined as T;
  const data = await response.json();
  signal.throwIfAborted();
  return data as T;
}

// GET 요청 (읽기)
export function getJson<T>(path: string): Promise<T> {
  return requestJson<T>(path);
}

// GET 요청 (파일 내려받기): 파일 내용과, 서버가 Content-Disposition에 정해 준 파일 이름을 돌려준다
export async function getFile(path: string, fallbackName: string): Promise<{ blob: Blob; name: string }> {
  const signal = sessionSignal();
  const response = await request(path);
  const name = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "")?.[1];
  const blob = await response.blob();
  signal.throwIfAborted();
  return { blob, name: name ?? fallbackName };
}

// POST 요청 (새로 만들기): body를 JSON 글자로 바꿔 보낸다
export function postJson<T>(path: string, body: unknown, revision?: number): Promise<T> {
  return requestJson<T>(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(revision !== undefined ? { "If-Match": `"${revision}"` } : {}),
    },
    body: JSON.stringify(body),
  });
}

// PATCH 요청 (일부만 고치기): 바꿀 칸만 보낸다
export function patchJson<T>(path: string, body: unknown): Promise<T> {
  return requestJson<T>(path, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

// DELETE 요청 (지우기). 성공하면 돌려줄 내용이 없다 (204)
export function deleteJson(path: string): Promise<void> {
  return requestJson<void>(path, { method: "DELETE" });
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

export function getLesson(id: string): Promise<Lesson> {
  return getJson(`/api/lessons/${encodeURIComponent(id)}`);
}

export function askTutor(body: TutorRequest, signal?: AbortSignal): Promise<TutorResponse | OutsideNotice> {
  return requestJson("/api/tutor", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

export function findPassages(body: PassageRequest, signal?: AbortSignal): Promise<PassageResponse> {
  return requestJson("/api/tutor/passages", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

export function getAttempts(): Promise<Attempt[]> {
  return getJson("/api/attempts");
}

export function saveAttempt(body: AttemptRequest): Promise<Attempt> {
  return postJson("/api/attempts", body);
}
