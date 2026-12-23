// 가르치기 단계의 AI 학생 패널: 학습자가 선생님이 되어 AI 학생에게 개념을 설명한다
// 큰 흐름: AI 학생의 첫 질문(사전 작성) → 학습자 설명 → AI 학생의 되묻기(로컬 AI · 제안) 또는 사전 작성 질문
// 학습자가 처음 보낸 설명은 "처음 설명"으로 부모에게 알린다 (설명 수정 단계에서 고친 설명과 나란히 보여 준다)
import type { ChatMessage, TutorClient } from "../services/tutorClient";
import { relation } from "./Diagram";
import type { Diagram, TutorResponse } from "../types";
import { Composer, MessageList, ThinkingRow } from "./Chat";
import { useTutorChat } from "./useTutorChat";

interface Props {
  graph: Diagram;
  client: TutorClient | null;
  lessonId: string;
  studentQuestion: string; // 단원에 미리 써 둔 AI 학생의 질문
  onExplain: (text: string) => void; // 학습자가 설명을 보낼 때마다
  onResponse: (response: TutorResponse) => void;
}

export function StudentPanel({ graph, client, lessonId, studentQuestion, onExplain, onResponse }: Props) {
  const initial: ChatMessage[] = [{ id: 0, speaker: "student", source: "prepared", text: studentQuestion, model: null }];
  const chat = useTutorChat({
    client: client && graph.nodes.length ? (body, signal) => client({ ...body, diagram: graph }, signal) : client,
    role: "student",
    lessonId,
    speaker: "student",
    fallback: () => graph.nodes.length ? relation(graph) : studentQuestion,
    initial,
    onResponse,
  });
  return (
    <div className="student-panel">
      <MessageList messages={chat.messages} />
      {chat.thinking && <ThinkingRow thinking={chat.thinking} onCancel={chat.cancel} who="AI 학생" />}
      {graph.nodes.length > 0 && <p className="muted">설명을 보내면 로컬 AI 학생이 그림의 도형과 연결도 함께 읽어요.</p>}
      {chat.rejected && <p role="alert">{chat.rejected.reason}</p>}
      <Composer
        rejected={chat.rejected}
        label="AI 학생에게 할 설명"
        placeholder="선생님이 되어 내 말로 설명해 보세요"
        submitLabel={graph.nodes.length ? "그림과 설명 보내기" : "설명 보내기"}
        disabled={chat.thinking !== null}
        onSend={(text) => {
          onExplain(text.trim());
          chat.send(text);
        }}
      />
    </div>
  );
}
