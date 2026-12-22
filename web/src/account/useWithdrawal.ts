// ② 상태 관리 계층: 탈퇴 신청이 지금 어떤 상태인지 기억하고 보낸다 (AI 작성: Claude)
// 비밀번호 자체는 여기에 저장하지 않는다. 받아서 바로 보내기만 한다
import { useState } from "react";
import { useAccount } from "../auth/AccountProvider";
import { requestDeletion } from "./accountApi";
import { useRequestError } from "./useRequestError";

export function useWithdrawal(onRequested: (deleteAfter: string) => void) {
  const { setUser } = useAccount();
  const { error, setError, handleError } = useRequestError();
  const [confirming, setConfirming] = useState(false); // 비밀번호 확인 칸을 열었다
  const [busy, setBusy] = useState(false);

  function toggle(open: boolean) {
    setConfirming(open);
    setError("");
  }

  async function submit(password: string) {
    setError("");
    setBusy(true);
    try {
      const deleteAfter = await requestDeletion(password);
      onRequested(deleteAfter); // 로그아웃된 화면에서도 삭제 예정 시각을 볼 수 있게 먼저 넘긴다
      setUser(null); // 서버가 이 기기까지 로그아웃시켰다
    } catch (err) {
      handleError(err);
    } finally {
      setBusy(false);
    }
  }

  return { confirming, busy, error, open: () => toggle(true), cancel: () => toggle(false), submit };
}
