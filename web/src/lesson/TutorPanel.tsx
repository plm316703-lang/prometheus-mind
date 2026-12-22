// 튜터 패널 (열고 닫을 수 있는 옆 칸): 학습자가 막힌 점을 묻는다
// 로컬 AI 답은 "로컬 AI · 제안", 미리 써 둔 힌트는 "사전 작성" 배지를 단다
// 15초 안에 답이 없거나 로컬 AI가 연결되지 않았으면 다음 사전 작성 힌트를 보여 준다
// 이 패널은 독립 수행 단계에서는 아예 그리지 않는다 (LessonPage가 정한다). 사라질 때 요청도 끊긴다
import type { TutorClient } from "../services/tutorClient";
import type { TutorResponse } from "../types";
import { Composer, MessageList, ThinkingRow } from "./Chat";
import { useTutorChat } from "./useTutorChat";

interface Props {
  client: TutorClient | null;
  lessonId: string;
  code: string; // 튜터가 함께 볼 지금 코드
  nextHint: () => string; // 다음 사전 작성 힌트를 꺼내고, 연 힌트로 기록한다
  onClose: () => void;
  onResponse: (response: TutorResponse) => void; // 받은 답을 시도 기록(ai_sources)에 모은다
}

export function TutorPanel({ client, lessonId, code, nextHint, onClose, onResponse }: Props) {
  const chat = useTutorChat({ client, role: "tutor", lessonId, code, speaker: "tutor", fallback: nextHint, onResponse });
  return (
    <aside className="side-panel" aria-label="튜터">
      <header className="side-panel__head">
        <h3>튜터에게 묻기</h3>
        <button type="button" className="ghost small" onClick={onClose} aria-label="튜터 닫기">
          닫기
        </button>
      </header>
      <p className="muted side-panel__lead">
        {client
          ? "로컬 AI의 답은 제안입니다. 그대로 믿기보다 직접 실행해서 확인하세요."
          : "로컬 AI가 연결되지 않았습니다. 질문을 보내면 미리 써 둔 힌트를 하나씩 보여 드립니다."}
      </p>
      <MessageList messages={chat.messages} />
      {chat.thinking && <ThinkingRow thinking={chat.thinking} onCancel={chat.cancel} who="튜터" />}
      <Composer
        label="튜터에게 보낼 질문"
        placeholder="어디서 막혔는지 적어 보세요"
        submitLabel="보내기"
        disabled={chat.thinking !== null}
        onSend={chat.send}
      />
    </aside>
  );
}
