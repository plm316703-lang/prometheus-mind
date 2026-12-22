// ③ 화면 조각 계층: 비밀번호 변경 입력 칸을 그리기만 한다 (AI 작성: Claude)
// 적은 비밀번호는 React 상태에 두지 않고, 변경을 누를 때 입력 칸에서 바로 읽어 onSubmit으로 넘긴다
import { useState } from "react";
import type { PasswordInput } from "../usePasswordChange";

interface Props {
  email: string; // 비밀번호 관리자가 어느 계정인지 알게 하는 용도
  busy: boolean;
  onSubmit: (input: PasswordInput) => Promise<boolean>; // 성공하면 true → 적은 비밀번호를 지운다
}

export function PasswordForm({ email, busy, onSubmit }: Props) {
  const [visible, setVisible] = useState(false); // 비밀번호 보기
  const type = visible ? "text" : "password";

  async function submit(form: HTMLFormElement) {
    const values = new FormData(form);
    const read = (name: string) => String(values.get(name));
    const changed = await onSubmit({ current: read("current"), next: read("next"), confirm: read("confirm") });
    if (!changed) return; // 실패하면 적은 내용을 남겨서 틀린 칸만 고칠 수 있게 한다
    form.reset();
    setVisible(false);
  }

  return (
    <form
      className="account-form"
      onSubmit={(event) => {
        event.preventDefault();
        void submit(event.currentTarget);
      }}
    >
      {/* 화면에는 안 보인다. 브라우저가 새 비밀번호를 이 이메일의 것으로 저장하게 한다 */}
      <input name="username" value={email} autoComplete="username" readOnly hidden />
      <label>
        현재 비밀번호
        <input name="current" type={type} autoComplete="current-password" required />
      </label>
      <label>
        새 비밀번호
        <input name="next" type={type} autoComplete="new-password" required />
      </label>
      <label>
        새 비밀번호 확인
        <input name="confirm" type={type} autoComplete="new-password" required />
      </label>
      <div className="account-form__actions">
        <button className="primary" disabled={busy}>
          {busy ? "처리 중…" : "비밀번호 변경"}
        </button>
        <button type="button" className="ghost" onClick={() => setVisible(!visible)}>
          비밀번호 {visible ? "숨기기" : "보기"}
        </button>
      </div>
    </form>
  );
}
