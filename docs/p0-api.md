# 변수와 출력 시연 계약

단원 목차는 content/python/course.json 하나다(01~11, 0020). 열린 단원(lessonId가 있는 것)마다
content/python/units/{lessonId}.json이 있다. 서버와 화면이 같은 목차 파일을 읽는다.
물음표가 없는 필드는 필수이며 추가 키는 거부한다. version은 1 이상 정수다.
web/src/types.ts에서 다음 타입을, web/src/api.ts에서 다음 함수를 각각 이름으로 가져온다.

```ts
export interface Lesson {
  id: string;
  version: number;
  title: string;
  goal: string;
  explanation: string;
  example: string;
  task: string;
  starter_code: string;
  expected_output: string;
  hints: string[];
  student_question: string;
  independent_task: string;
  independent_expected_output: string;
}

export interface Diagram {
  nodes: { id: string; shape: "rectangle" | "circle"; label: string; x: number; y: number; size: number }[];
  edges: { source: string; target: string }[];
}

export interface TutorRequest {
  diagram?: Diagram;
  role: "tutor" | "student";
  lesson_id: string;
  input: string;
  independent: boolean;
}
export interface TutorResponse {
  source: "ollama" | "lmstudio" | "hint";
  text: string;
  model: string | null;
}
export interface AttemptRequest {
  diagram_before?: Diagram;
  diagram_after?: Diagram;
  id: string;
  lesson_id: string;
  lesson_version: number;
  first_code?: string; // 실패를 포함한 최초 실습 실행 코드
  code: string; // 최종 실습 코드
  failures: string[];
  output: string;
  explanation_before: string;
  explanation_after: string;
  helps: string[];
  ai_sources: TutorResponse[];
  independent_code: string;
  independent_output: string;
  independent_result: "pass" | "fail" | "untried";
  open_questions: string[];
}
export interface Attempt extends AttemptRequest {
  schema_version: number;
  created_at: string;
}
```

- getLesson(id: string) → Promise<Lesson> (GET /api/lessons/{id})
- askTutor(body: TutorRequest, signal?: AbortSignal) → Promise<TutorResponse | OutsideNotice> (POST /api/tutor)
- getAttempts() → Promise<Attempt[]> (GET /api/attempts, 저장 순서)
- saveAttempt(body: AttemptRequest) → Promise<Attempt> (POST /api/attempts)

도형은 최대 8개, 글은 1~24자, x·y는 각각 0~480, 0~320, 크기는 64~120 정수다.
도형 ID는 1~64자의 영문 소문자·숫자·하이픈이며 중복할 수 없다.
서로 다른 두 도형을 잇는 방향 있는 화살표를 중복 없이 최대 12개 둔다.
가르치기에서 처음 보낸 그림과 설명, 다시 보내거나 설명 수정에서 담은 그림과 설명을 각각 보존한다.
그림이 없으면 생략한다. 처음 그림을 모두 지운 경우 수정본에 빈 목록 둘을 남긴다.
그림과 설명 보내기를 누르면 student 요청에만 diagram을 넣고 모델에는 모양·글·연결과 설명만 보낸다.
input은 사용자가 전송을 선택한 현재 문자열만 최대 4000자. 독립 수행 중 호출 금지(403).
단원에 없는 질문이면 { source: "outside", text, model: null } 안내를 준다. 이 안내는 ai_sources에 저장하지 않는다.
로컬 응답이 15초 안에 없으면 hint와 model null로 첫 힌트 또는 학생 질문을 준다.
취소 버튼은 AbortController로 연결한다. 독립 수행 전 기존 요청도 취소한다.
도움 내역과 응답은 사용자가 저장할 때만 포함한다. 빈 문자열과 빈 목록으로 미수행을 표현한다.
id는 저장 직전 crypto.randomUUID()로 발급하고 동일 본문 재시도에 재사용한다.
최초 실습 실행이 없으면 first_code를 생략한다. 이전 기록에도 이 필드는 추가하지 않는다.
실패한 첫 실행도 그대로 보존하며 같은 ID로 first_code를 바꿀 수 없다.
목차에 없는 단원은 404, 목차에 있는데 단원 파일이 없거나 손상되면 500이다.
단원 JSON에는 기존 칸에 더해 `concepts`(다루는 개념, 1개 이상), `sources`(바탕 자료·라이선스, 빈 목록 가능),
`inputs`(input()이 차례로 받을 미리 정한 값, 빈 목록 가능)가 있다 (0020). 실행기 `run(code, options)`의 options에도
`inputs?: string[]`가 있다(최대 100개, 하나 1,000자).
같은 ID와 다른 본문 또는 새 저장의 단원 버전 불일치는 409다.

web/src/runner.ts는 run(code,{timeoutMs,maxOutput}), stop(), onStatus(listener)를 이름으로 내보낸다 (0020부터 preload()도 내보낸다: 미리 Python 켜기).
실행기는 격리된 방(sandbox iframe) 안의 Pyodide다 (결정 0020, web/runner-license.md).
onStatus는 구독 해제 함수를 반환하며 상태는 loading, ready, running, stopped 중 하나다.
run 결과는 Promise<{stdout:string,stderr:string,error:{type:string,message:string,line:number|null}|null,timedOut:boolean,truncated:boolean,stopped:boolean}>다.

## 실행과 저장

로컬 AI는 기본으로 LM Studio(127.0.0.1:1234, OpenAI 호환 /v1)를 쓴다 (2026-12-20 승인).
`./run.sh`가 LM Studio 서버와 모델 두 개를 자동으로 켜고, 끌 때는 자기가 켠 것만 끈다(`prometheus_mind/lmstudio_server.py`).
직접 켜도 된다(`lms server start`, `lms load 모델이름`). 모델은 자동으로 내려받지 않는다. 모델이 불러와 있지 않으면 묻지 않고 사전 작성 힌트를 쓴다.

| 환경 변수 | 기본값 | 뜻 |
|---|---|---|
| `PROMETHEUS_LOCAL_AI` | `lmstudio` | `ollama`로 바꾸면 아래 Ollama 설정을 쓴다. 다른 값이면 AI에 묻지 않는다 |
| `PROMETHEUS_LOCAL_AI_START` | `1` | `0`이면 `run.sh`가 LM Studio를 켜지 않는다 |
| `PROMETHEUS_LMSTUDIO_MODEL` | `gemma-4-e4b-it-qat` | 튜터·AI 학생이 쓸 모델 이름 |
| `PROMETHEUS_LMSTUDIO_EMBED_MODEL` | `text-embedding-qwen3-embedding-0.6b` | 단원 검색에 쓸 임베딩 모델 이름 |
| `PROMETHEUS_LMSTUDIO_PORT` | `1234` | LM Studio 서버 포트 (주소는 127.0.0.1 고정) |

생각(reasoning) 단계는 끄고(`reasoning_effort: "none"`) 요청한다. 길이 제한에 잘린 답은 쓰지 않는다.

기본 실행은 예열하지 않는다. `PROMETHEUS_WARMUP=1 ./run.sh --demo`는 고른 로컬 AI에
모델이 준비됐는지 확인한다(Ollama는 127.0.0.1:21567의 qwen3:8b 예열). 실패해도 학습을 계속한다.
모델을 자동 설치하지 않는다. 현재 입력은 로컬 모델 정보 확인 후 전송한다.
Ollama 자체의 구성과 로깅은 이 앱이 제어하지 않는다. 신뢰하는 로컬 서버를 사용한다.

일반 실행은 MySQL의 로그인한 계정에 저장한다 (0024). 켜기 전에 `docker compose up -d`와 `uv run alembic upgrade head`가 필요하다.
--demo는 demo_data/demo.db(SQLite)와 시연 계정을 쓴다. 계정은 실행할 때 터미널에 나온다.
--demo-reset은 시연 DB를 지우고 시연 원본으로 다시 만든다.
독립 수행 여부와 도움 내역은 화면이 전달한 자기보고이며 서버에서 따로 채점하지 않는다.

설치된 모델이 있다면 별도 터미널에서 아래처럼 실행한다. 두 경로는 설치 위치에 맞게 바꾼다.

```bash
OLLAMA_BIN=/path/to/bin/ollama OLLAMA_MODELS=/path/to/models ./serve-local.sh
```

임시 HOME과 OLLAMA_NO_CLOUD=1을 쓰며 전용 포트가 이미 사용 중이면 실행에 실패한다.
이 경우 기존 서버의 신원을 확인하기 전까지 도움 요청과 예열을 하지 않는다.
종료는 해당 터미널에서 Ctrl+C를 누른다. 질문 형식 검사에 실패하면 사전 작성 문구로 바꾼다.
형식 검사로 의미상 정답 노출이나 사실 오류를 완전히 걸러낼 수는 없다.

## 로그인이 필요한 API (0024, 화면이 맞춰야 할 것)

| 주소 | 로그인하지 않으면 |
|---|---|
| `GET·POST /api/records`, `POST /api/records/{id}/reviews`, `GET /api/reviews/today` | 401 |
| `GET·POST /api/attempts` | 401 |
| `POST /api/tutor`, `POST /api/tutor/passages` | 401 |
| `GET /api/lessons/{id}`, `GET /api/cases/{id}`, `GET /api/health` | 그대로 공개 |

- 401 본문은 다른 로그인 API와 같다: `{"detail": "로그인이 필요합니다.", "code": "NOT_AUTHENTICATED"}`
- 주소, 요청 본문, 성공 응답의 모양은 바뀌지 않는다. 화면은 `user_id`를 보내지 않는다.
- 없는 기록과 남의 기록은 똑같이 404다. 단원 시도의 id가 남의 것과 겹쳐도 내 기록으로 저장된다.
- 기록이 손상됐을 때의 500 문구가 "저장된 기록이 손상되어 읽을 수 없습니다. 원본은 바꾸지 않았습니다."로 바뀐다.
- 같은 id가 여러 건일 때의 409는 없어진다. DB가 중복을 막는다.
- 내 데이터 내려받기는 `format_version` 2다. `learning_records`와 `lesson_attempts`가 목록으로 들어간다.
- 학습 중에 401을 받아도 쓰던 내용을 지우지 않는다. 다시 로그인한 뒤 같은 id로 저장할 수 있다.
- 한 브라우저에서 계정을 바꾸면 앞 사람의 기록이나 쓰던 내용이 화면과 브라우저 저장소에 남지 않아야 한다.

## 화면이 알던 상태와 다를 때 (0025)

| 화면이 보내는 헤더 | 어디에 | 다르면 |
|---|---|---|
| `X-Prometheus-User: <로그인한 사람의 id>` | 기록·복습·시도·튜터의 모든 요청(GET 포함) | 409, `code`는 `ACCOUNT_CHANGED`. 아무것도 읽거나 저장하지 않는다 |
| `If-Match: "<기록의 revision>"` (없으면 `"0"`) | `POST /api/records/{id}/reviews` | 409. 다른 탭에서 먼저 바꾼 기록이다 |

- id는 `GET /api/auth/me`가 준 값이다. 이 헤더는 로그인을 대신하지 않는다. 로그인하지 않았으면 그대로 401이다.
- 헤더가 없으면 서버가 비교할 수 없어 예전처럼 처리한다. 그래서 화면은 늘 보내야 한다.

## 요청 제한 (0025)

| 상태 | code | 언제 | 화면이 할 일 |
|---|---|---|---|
| 413 | `REQUEST_TOO_LARGE` | 요청 하나가 512KB를 넘음 | 쓰던 내용을 지우지 않고 줄여 달라고 안내 |
| 429 | `RATE_LIMITED` | 계정마다 저장 1시간 60번, 튜터·단원 찾기 10분 60번 초과 | 쓰던 내용을 지우지 않고 잠시 뒤 다시 하도록 안내 |

## 가입할 때 나이 확인과 처리방침 동의 (0026)

`POST /api/auth/register`에 두 칸을 더한다. 나머지는 그대로다.

```json
{"email": "...", "password": "...", "age_14_or_older": true, "policy_agreed": true}
```

- 운영 환경에서는 둘 다 `true`여야 한다. 개발 환경에서는 생략할 수 있지만 `false`는 거부한다.
- 만 14세 미만이거나 답이 없으면 403 `GUARDIAN_CONSENT_REQUIRED`, 동의하지 않았으면 403 `POLICY_AGREEMENT_REQUIRED`.
- 이 두 오류는 이메일 인증을 쓰지 않으므로, 고쳐서 바로 다시 보낼 수 있다.
- 만 14세 미만의 이메일을 저장하지 않도록, 화면은 **인증 메일을 요청하기 전에** 나이를 먼저 묻는다.
