// 로그인 경계가 바뀌면 이전 요청이 늦게 도착해도 사용하지 않는다.
let controller = new AbortController();
let owner: string | undefined;

export function changeSession(id?: string) {
  controller.abort();
  controller = new AbortController();
  owner = id;
}

export function sessionSignal() {
  return controller.signal;
}

export function sessionRequest(path: string, init?: RequestInit) {
  const learning = /^\/api\/(records|attempts|reviews|tutor)([/?]|$)/.test(path);
  const signal = controller.signal;
  const headers = new Headers(init?.headers);
  // 서버가 현재 세션과 화면의 계정이 같은지 읽기와 저장 직전에 확인한다.
  if (learning && owner) headers.set("X-Prometheus-User", owner);
  return {
    learning,
    owner,
    signal,
    options: {
      ...init,
      cache: "no-store" as const,
      headers,
      signal: init?.signal ? AbortSignal.any([signal, init.signal]) : signal,
    },
  };
}
