// ② 상태 관리 계층: 닉네임 수정이 지금 어떤 상태인지 기억하고 바꾼다 (AI 작성: Claude)
import { useState } from "react";
import { useAccount } from "../auth/AccountProvider";
import { changeNickname } from "./accountApi";
import { useRequestError } from "./useRequestError";

export function useNickname() {
  const { setUser } = useAccount();
  const { error, setError, handleError } = useRequestError();
  const [editing, setEditing] = useState(false); // 입력 칸을 열었다
  const [busy, setBusy] = useState(false); // 처리 중
  const [notice, setNotice] = useState(""); // 끝난 뒤 알리는 문장

  function toggle(open: boolean) {
    setEditing(open);
    setError("");
    setNotice("");
  }

  // 글자 수 같은 규칙은 서버의 답을 따른다. 실패하면 화면의 닉네임과 적은 내용을 그대로 둔다
  async function save(nickname: string): Promise<void> {
    setError("");
    setBusy(true);
    try {
      const user = await changeNickname(nickname);
      setUser(user); // 앱 전체가 함께 쓰는 값이라 머리말의 계정 버튼도 같이 바뀐다
      setEditing(false);
      setNotice(user.display_name ? "닉네임을 저장했습니다." : "닉네임을 지웠습니다.");
    } catch (err) {
      handleError(err);
    } finally {
      setBusy(false);
    }
  }

  return { editing, busy, error, notice, open: () => toggle(true), cancel: () => toggle(false), save };
}
