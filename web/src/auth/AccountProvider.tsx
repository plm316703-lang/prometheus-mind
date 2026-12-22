// 로그인 상태를 한곳에 모아 모든 화면이 함께 쓰게 하는 틀 (결정 0021 순서 1, AI 작성: Claude)
// 큰 흐름: 처음 열 때 /api/auth/me로 확인 → 안쪽 화면은 useAccount()로 읽는다
//          → 로그인 창·계정 메뉴가 setUser()로 바꾸면 모든 화면에 바로 반영된다
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { getJson } from "../api";
import type { AccountUser } from "./types";

interface AccountState {
  user: AccountUser | null; // 로그인한 사람. 로그인하지 않았거나 확인 중이면 null
  signedIn: boolean | null; // true = 로그인, false = 로그인 안 함, null = 확인 중 (첫 화면이 잠깐 잘못 보이지 않게)
  setUser: (user: AccountUser | null) => void; // 로그인하면 사용자, 로그아웃하면 null. 지난 로그아웃 이유도 지운다
  endedReason: string; // 원하지 않았는데 로그인이 끝난 이유 (서버가 401과 함께 보낸 문장). 없으면 빈 글자
  endSession: (reason: string) => void; // 서버가 401로 답했을 때: 로그인하지 않은 상태로 바꾸고 이유를 남긴다
}

// 틀(AccountProvider) 밖에서 읽으면 "로그인 안 함"으로 본다
const AccountContext = createContext<AccountState>({ user: null, signedIn: false, setUser: () => {}, endedReason: "", endSession: () => {} });

export function useAccount(): AccountState {
  return useContext(AccountContext);
}

export function AccountProvider({ children }: { children: ReactNode }) {
  const [user, saveUser] = useState<AccountUser | null>(null);
  const [endedReason, setEndedReason] = useState("");
  const [checking, setChecking] = useState(true);

  // useCallback: 다시 그려도 같은 함수를 써서, 이 함수를 지켜보는 화면이 괜히 다시 실행되지 않게 한다
  const setUser = useCallback((next: AccountUser | null) => {
    saveUser(next);
    setEndedReason("");
  }, []);
  const endSession = useCallback((reason: string) => {
    saveUser(null);
    setEndedReason(reason);
  }, []);

  useEffect(() => {
    let active = true; // 화면이 사라진(false 상태) 뒤에 온 답은 무시한다.
    getJson<AccountUser>("/api/auth/me")
      .then((profile) => {
        if (active && profile?.email) setUser(profile);
      })
      .catch(() => {}) // 401(로그인 안 함)이나 서버 꺼짐: 로그인하지 않은 화면을 보여 준다
      .finally(() => {
        if (active) setChecking(false);
      });
    return () => {
      active = false;
    };
  }, [setUser]);

  // useMemo: 값이 그대로면 같은 묶음을 돌려줘서 안쪽 화면이 괜히 다시 그려지지 않게 한다
  const value = useMemo(
    () => ({ user, signedIn: checking ? null : user !== null, setUser, endedReason, endSession }),
    [user, checking, setUser, endedReason, endSession],
  );
  return <AccountContext.Provider value={value}>{children}</AccountContext.Provider>;
}
