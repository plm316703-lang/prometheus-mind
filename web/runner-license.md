# 브라우저 실행기 범위와 라이선스

결정 문서: docs/decisions/0020-pyodide-runner-and-open-content.md (2026-12-21)

화면에 표시할 안내 문구 (`web/src/services/codeRunner.ts`의 `SUPPORTED_SYNTAX_NOTE`)

> 브라우저 안의 진짜 Python으로 실행해요. input()과 인터넷 연결은 쓸 수 없어요.

## 구조

- 실행기: Pyodide 314.0.8 (브라우저용 CPython 3.14, WebAssembly)
- 학습 화면 → **격리된 방**(`<iframe sandbox="allow-scripts" srcdoc=...>`, 출처 null) → Worker 안의 Pyodide
- 방의 규칙(CSP, `web/src/runner/sandbox.html`):
  `default-src 'none'; script-src 'unsafe-inline' blob: 'wasm-unsafe-eval'; worker-src blob:; connect-src blob:`
  → fetch·XHR·WebSocket·EventSource·importScripts 등 바깥 요청 금지, 문자열을 JS로 실행하는 eval 금지
- Pyodide 파일은 바깥(학습 화면)이 `/pyodide/`에서 받아 방에 넘긴다. 방 안의 Pyodide는 네트워크를 한 번도 쓰지 않는다
- 실행마다 새 변수 공간, `input()` 막음, 출력 10,000자, 실행 2초(준비 시간 제외). 시간 초과·멈춤이면 방을 버리고 새로 만든다

## 검토 기록

### 12/20: Worker만으로는 막을 수 없어 제외했던 이유
임시 서버에 npm pyodide 314.0.8 파일을 풀어 로컬에서만 로드했다.
Orca 브라우저의 모듈 Worker 안에서 Python으로 js.fetch가 보였고,
pyodide.http.pyfetch로 같은 출처의 가짜 텍스트 파일을 읽을 수 있었다.
같은 출처에 학습 API가 있는 구성에서 Worker만으로는 접근을 막을 수 없어 채택하지 않았다.

### 12/21: 격리된 방으로 다시 시험 (Chrome)
일부러 CORS를 열어 둔 가짜 API를 두고, 방 안의 Python에서 다음을 시도했다. 모두 실패했고 서버에 도착한 요청은 0건이었다.
pyfetch, urllib, 숨은 통로로 꺼낸 진짜 fetch(`WorkerGlobalScope.prototype.fetch`), XMLHttpRequest,
WebSocket, EventSource, importScripts, sendBeacon. eval을 막은 뒤로는 숨은 통로(`Function("return this")`)부터 막힌다.
이 시험을 저장소의 진짜 브라우저 테스트로 옮기는 것은 다음 단계다 (0020 4항).

## 라이선스

- 실행기 연결 코드(`web/src/runner/`, `web/src/runner.ts`)는 이 저장소의 [Apache License 2.0](../LICENSE)을 따른다.
- Pyodide는 [MPL-2.0](https://github.com/pyodide/pyodide/blob/314.0.8/LICENSE)이다. 고치지 않은 npm 패키지 파일을
  그대로 제공하며, 원본 소스는 https://github.com/pyodide/pyodide/tree/314.0.8 에 있다 (MPL-2.0 3.2항).
- Pyodide 안의 CPython과 표준 라이브러리는 PSF License를 따른다.
