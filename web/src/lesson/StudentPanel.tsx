// 가르치기 단계의 AI 학생 패널: 학습자가 선생님이 되어 AI 학생에게 개념을 설명한다
// 큰 흐름: AI 학생의 첫 질문(사전 작성) → 학습자 설명 → AI 학생의 되묻기(로컬 AI · 제안) 또는 사전 작성 질문
// 학습자가 처음 보낸 설명은 "처음 설명"으로 부모에게 알린다 (설명 수정 단계에서 고친 설명과 나란히 보여 준다)
import type { ChatMessage, TutorClient } from "../services/tutorClient";
import type { TutorResponse } from "../types";
import { Composer, MessageList, ThinkingRow } from "./Chat";
import { useTutorChat } from "./useTutorChat";

interface Props {
  client: TutorClient | null;
  lessonId: string;
  studentQuestion: string; // 단원에 미리 써 둔 AI 학생의 질문
  onExplain: (text: string) => void; // 학습자가 설명을 보낼 때마다
  onResponse: (response: TutorResponse) => void;
}

export function StudentPanel({ client, lessonId, studentQuestion, onExplain, onResponse }: Props) {
  const initial: ChatMessage[] = [{ id: 0, speaker: "student", source: "prepared", text: studentQuestion, model: null }];
  const chat = useTutorChat({
    client,
    role: "student",
    lessonId,
    speaker: "student",
    fallback: () => studentQuestion, // 로컬 AI가 없으면 처음 질문을 다시 보여 준다 (서버의 hint와 같은 규칙)
    initial,
    onResponse,
  });
  return (
    <div className="student-panel">
      <MessageList messages={chat.messages} />
      {chat.thinking && <ThinkingRow thinking={chat.thinking} onCancel={chat.cancel} who="AI 학생" />}
      <Composer
        label="AI 학생에게 할 설명"
        placeholder="선생님이 되어 내 말로 설명해 보세요"
        submitLabel="설명 보내기"
        disabled={chat.thinking !== null}
        onSend={(text) => {
          onExplain(text.trim());
          chat.send(text);
        }}
      />
    </div>
  );
}
