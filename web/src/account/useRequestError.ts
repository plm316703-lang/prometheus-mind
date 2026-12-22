// ② 상태 관리 계층의 공통 조각: 요청이 실패했을 때 할 일 (AI 작성: Claude)
// 기기 목록과 비밀번호 변경이 같은 규칙을 쓰도록 한곳에 둔다
import { useCallback, useState } from "react";
import { ApiError } from "../api";
import { useAccount } from "../auth/AccountProvider";

export function useRequestError() {
  const { endSession } = useAccount();
  const [error, setError] = useState(""); // 화면에 보여 줄 문장. 없으면 빈 글자

  // 401 = 그 사이 로그인이 끝났다 (다른 기기에서 나를 로그아웃시킨 경우 등) → 앱 전체를 로그인 안 한 상태로 바꾸고
  //       서버가 보낸 이유를 머리말에 보여 준다 (예: 비밀번호를 5번 틀려 로그아웃됨)
  // 그 밖의 실패 = 서버가 보낸 문장을 보여 준다
  const handleError = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) endSession(err.detail);
      else setError(err instanceof ApiError ? err.detail : (err as Error).message);
    },
    [endSession],
  );
  return { error, setError, handleError };
}
