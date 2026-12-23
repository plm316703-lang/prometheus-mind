// 대화 화면 조각들: 출처 배지, 메시지 목록, 생각 중 표시, 입력칸
// 모든 AI·사전 작성 메시지에는 출처 배지를 붙인다 ("로컬 AI · 제안" 또는 "사전 작성")
import { useEffect, useState } from "react";
import { SOURCE_LABELS, TUTOR_INPUT_MAX } from "../services/tutorClient";
import type { ChatMessage, MessageSource } from "../services/tutorClient";
import { InlineCode } from "./InlineCode";
import type { Thinking } from "./useTutorChat";

export function SourceBadge({ source }: { source: Exclude<MessageSource, "learner"> }) {
  return <span className={`badge ${source === "local-ai" ? "ai" : "prepared"}`}>{SOURCE_LABELS[source]}</span>;
}

const SPEAKER_LABELS: Record<ChatMessage["speaker"], string> = {
  learner: "나",
  tutor: "튜터",
  student: "AI 학생",
};

export function MessageList({ messages }: { messages: ChatMessage[] }) {
  return (
    <ol className="chat__list" aria-label="대화">
      {messages.map((message) => (
        <li key={message.id} className={`chat__message chat__message--${message.speaker}`}>
          <div className="chat__meta">
            <span className="chat__speaker">{SPEAKER_LABELS[message.speaker]}</span>
            {message.source !== "learner" && <SourceBadge source={message.source} />}
          </div>
          {message.note && <p className="chat__note">{message.note}</p>}
          {/* 튜터가 쓴 `이름`은 코드 글자로 보여 준다. 학습자가 쓴 글은 그대로 둔다 */}
          <p className="chat__text">{message.source === "learner" ? message.text : <InlineCode text={message.text} />}</p>
        </li>
      ))}
    </ol>
  );
}

export function ThinkingRow({ thinking, onCancel, who }: { thinking: Thinking; onCancel: () => void; who: string }) {
  return (
    <div className="chat__thinking" role="status">
      <span className="chat__dots" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <span>
        {who}가 생각하는 중… {thinking.elapsed}초
      </span>
      <button type="button" className="small" onClick={onCancel}>
        취소
      </button>
    </div>
  );
}

interface ComposerProps {
  rejected?: { input: string };
  label: string;
  placeholder: string;
  submitLabel: string;
  disabled?: boolean;
  onSend: (text: string) => void;
}

// 입력칸 + 보내기. 보내면 칸을 비운다. 최대 4000자 (계약)
export function Composer({ rejected, label, placeholder, submitLabel, disabled, onSend }: ComposerProps) {
  const [text, setText] = useState("");
  useEffect(() => {
    if (rejected) setText(current => current || rejected.input);
  }, [rejected]);
  return (
    <form
      className="chat__composer"
      onSubmit={(event) => {
        event.preventDefault();
        if (!text.trim()) return;
        onSend(text);
        setText("");
      }}
    >
      <label className="visually-hidden" htmlFor={`composer-${label}`}>
        {label}
      </label>
      <textarea
        id={`composer-${label}`}
        value={text}
        maxLength={TUTOR_INPUT_MAX}
        placeholder={placeholder}
        onChange={(event) => setText(event.target.value)}
      />
      <button type="submit" className="primary" disabled={disabled || !text.trim()}>
        {submitLabel}
      </button>
    </form>
  );
}
