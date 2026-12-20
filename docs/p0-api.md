# 변수와 출력 시연 계약

공개 단원은 content/python/units/variables.json 한 파일이며 id는 variables다.
모든 필드는 필수이며 추가 키는 거부한다. version은 1 이상 정수다.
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

export interface TutorRequest {
  role: "tutor" | "student";
  lesson_id: string;
  input: string;
  independent: boolean;
}
export interface TutorResponse {
  source: "ollama" | "hint";
  text: string;
  model: string | null;
}
export interface AttemptRequest {
  id: string;
  lesson_id: string;
  lesson_version: number;
  code: string;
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
- askTutor(body: TutorRequest, signal?: AbortSignal) → Promise<TutorResponse> (POST /api/tutor)
- getAttempts() → Promise<Attempt[]> (GET /api/attempts, 저장 순서)
- saveAttempt(body: AttemptRequest) → Promise<Attempt> (POST /api/attempts)

input은 사용자가 전송을 선택한 현재 문자열만 최대 4000자. 독립 수행 중 호출 금지(403).
로컬 응답이 15초 안에 없으면 hint와 model null로 첫 힌트 또는 학생 질문을 준다.
취소 버튼은 AbortController로 연결한다. 독립 수행 전 기존 요청도 취소한다.
도움 내역과 응답은 사용자가 저장할 때만 포함한다. 빈 문자열과 빈 목록으로 미수행을 표현한다.
id는 저장 직전 crypto.randomUUID()로 발급하고 동일 본문 재시도에 재사용한다.
같은 ID와 다른 본문 또는 새 저장의 단원 버전 불일치는 409다.

web/src/runner.ts는 run(code,{timeoutMs,maxOutput}), stop(), onStatus(listener)를 이름으로 내보낸다.
onStatus는 구독 해제 함수를 반환하며 상태는 loading, ready, running, stopped 중 하나다.
run 결과는 Promise<{stdout:string,stderr:string,error:{type:string,message:string,line:number|null}|null,timedOut:boolean,truncated:boolean,stopped:boolean}>다.
