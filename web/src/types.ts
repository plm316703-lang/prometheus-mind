// API 응답 모양을 TypeScript 타입으로 손으로 옮겨 적은 파일 (0013: 처음 몇 개는 손으로 쓴다)
// Python 쪽 원본: prometheus_mind/learn.py(개인 기록 딕셔너리), prometheus_mind/models.py(공개 사례 모델)

// ---- 작성자 (0010) ----------------------------------------------------------
export interface HumanWriter {
  type: "human";
  name: string; // GitHub 아이디 같은 이름
  did: string; // 이 사람이 한 일
}

export interface AiWriter {
  type: "ai";
  service: string; // 서비스 이름 (예: Claude)
  model: string | null; // 확인되지 않은 모델은 null
  did: string;
}

export type Writer = HumanWriter | AiWriter;

// ---- 개인 학습 기록 (learn.new_record, schema_version 4) ----------------------
export interface RecordQuestion {
  written_by?: Writer[] | null; // 버전 1·2 기록에는 칸이 없다. null = 작성자 미상
  question: string;
  answer: string; // 지난 설명 — 복습 전에는 화면에 보이면 안 된다
  feedback: string; // 받은 피드백 — 복습 전에는 화면에 보이면 안 된다
}

export interface Exercise {
  task: string;
  expected: string;
  result: "pass" | "fail";
  note: string; // 풀이 메모 — 복습 전에는 화면에 보이면 안 된다
}

export interface Review {
  day: number; // 1·3·7일 차
  done_at: string; // ISO 8601
  result: "pass" | "fail" | "skip";
}

export interface LearningRecord {
  id: string;
  schema_version: number;
  revision?: number; // 옛 기록에는 없다 (0011)
  created_at: string; // 시간대 포함 ISO 8601
  topic: string;
  source_note: string;
  questions: RecordQuestion[];
  exercise: Exercise | null;
  reviews: Review[];
  open_questions: string[];
  opened_helps?: string[]; // schema 1 기록에는 칸이 없다
  case?: { id: string; version: number } | null;
}

// GET /api/reviews/today 한 칸 (learn.due_reviews)
export interface DueReview {
  record: LearningRecord;
  days: number[]; // 오늘 해야 할(밀린 것 포함) 복습 차수
}

// ---- 공개 사례 (models.Case) --------------------------------------------------
export interface CaseRecord {
  name: string;
  studied_on: string; // YYYY-MM-DD
  done_days: number[];
}

export interface CaseQuestion {
  question: string;
  written_by: Writer[];
}

export interface CaseProblem {
  today: string; // YYYY-MM-DD
  rule: string;
  records: CaseRecord[];
  questions: CaseQuestion[];
}

export interface CaseAnswer {
  record: string;
  days: number[];
}

export interface CaseHelp {
  id: string;
  kind: "criterion" | "syntax";
  text: string;
  back_to_case: string;
  example: string | null;
  written_by: Writer[];
  source: { title: string; url: string };
}

export interface Case {
  id: string;
  version: number;
  title: string;
  authors: Writer[];
  problem: CaseProblem;
  answer: CaseAnswer[]; // 정답 — 사례 보기 단계에서는 화면에 그리지 않는다
  helps: CaseHelp[];
}

// ---- 쓰기 요청 (0017) ---------------------------------------------------------
// POST /api/records 본문 (models.NewRecordRequest). id·created_at·revision은 서버가 만들므로 칸이 없다
export interface NewRecordRequest {
  topic: string; // 빈 글자는 422
  source_note: string;
  case: { id: string; version: number } | null;
  questions: { question: string; answer: string; feedback: string; written_by: Writer[] | null }[];
  opened_helps: string[]; // 연 순서대로
  exercise: { task: string; expected: string; result: "pass" | "fail"; note: string };
  open_questions: string[];
}

// POST /api/records/{id}/reviews 본문 (models.NewReviewRequest). done_at은 서버가 정한다
export interface NewReviewRequest {
  day: number; // 1·3·7 중 하나. 다른 값이면 서버가 거부한다
  result: "pass" | "fail" | "skip";
}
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
  concepts: string[]; // 이 단원이 쓰는 개념 (결정 0020)
  sources: LessonSource[]; // 바탕 자료. 빈 목록 = 직접 쓴 단원
  inputs: string[]; // input()이 차례로 받을 미리 정한 값. 빈 목록 = 입력 없는 단원
}

// 단원의 바탕 자료와 라이선스 표시 (결정 0020 6항)
export interface LessonSource {
  name: string;
  url: string;
  license: string;
  copyright: string;
  used_for: string;
}

export interface DiagramNode {
  id: string;
  shape: "rectangle" | "circle";
  label: string;
  x: number;
  y: number;
  size: number;
}

export interface Diagram {
  nodes: DiagramNode[];
  edges: { source: string; target: string }[];
}

export interface TutorRequest {
  diagram?: Diagram;
  role: "tutor" | "student";
  lesson_id: string;
  input: string;
  code?: string; // 튜터가 볼 학습자의 지금 코드
  error?: string; // 방금 실행에서 난 오류. 예: "TypeError (2번째 줄): …"
  independent: boolean;
}
export interface TutorResponse {
  source: "ollama" | "lmstudio" | "hint";
  text: string;
  model: string | null;
}
// 단원에 없는 질문에 서버가 주는 안내. TutorResponse가 아니므로 학습 기록(ai_sources)에 넣지 않는다
export interface OutsideNotice {
  source: "outside";
  text: string;
  model: null;
}
// 「더 도움받기」: 질문과 관련 있는 단원 원문이나 오류 설명
export interface PassageRequest {
  lesson_id: string;
  input: string;
  error?: string;
  independent: boolean;
}
export interface Passage {
  kind: "lesson" | "error";
  lesson_id: string | null; // 오류 설명이면 null
  title: string; // 출처로 보여 줄 단원 이름이나 오류 이름
  text: string;
  current: boolean; // 지금 배우는 단원인가
}
export interface PassageResponse {
  passages: Passage[];
  method: "embedding" | "keyword";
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
