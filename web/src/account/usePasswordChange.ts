// ② 상태 관리 계층: 비밀번호 변경이 지금 어떤 상태인지 기억하고 바꾼다 (AI 작성: Claude)
// 비밀번호 자체는 여기에 저장하지 않는다. 받아서 바로 보내기만 한다
import { useState } from "react";
import { changePassword } from "./accountApi";
import { useRequestError } from "./useRequestError";

export const PASSWORD_MISMATCH = "새 비밀번호 두 칸이 서로 다릅니다.";

export interface PasswordInput {
  current: string; // 현재 비밀번호
  next: string; // 새 비밀번호
  confirm: string; // 새 비밀번호 확인
}

export interface PasswordChangeState {
  busy: boolean; // 처리 중
  done: boolean; // 방금 바꾸는 데 성공했다
  error: string;
  change: (input: PasswordInput) => Promise<boolean>; // 성공하면 true
}

export function usePasswordChange(): PasswordChangeState {
  const { error, setError, handleError } = useRequestError();
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);

  async function change({ current, next, confirm }: PasswordInput): Promise<boolean> {
    setDone(false);
    setError("");
    // 확인 칸은 서버가 모르므로 여기서 비교한다. 길이 같은 규칙은 서버의 답을 따른다 (규칙이 두 곳에 있으면 어긋날 수 있다)
    if (next !== confirm) {
      setError(PASSWORD_MISMATCH);
      return false;
    }
    setBusy(true);
    try {
      await changePassword(current, next);
      setDone(true);
      return true;
    } catch (err) {
      handleError(err);
      return false;
    } finally {
      setBusy(false);
    }
  }

  return { busy, done, error, change };
}
