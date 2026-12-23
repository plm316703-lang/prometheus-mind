import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { ApiError, getJson } from "../api";
import { resetRunner } from "../runner";
import { changeSession } from "./session";
import type { AccountUser } from "./types";

interface AccountState {
  user: AccountUser | null;
  signedIn: boolean | null;
  setUser: (user: AccountUser | null) => void;
  endedReason: string;
  endSession: (reason: string) => void;
  draftOwner?: string;
  unavailable?: boolean;
  clearReason: () => void;
  retry: () => void;
}

const AccountContext = createContext<AccountState>({ user: null, signedIn: false, setUser: () => {}, endedReason: "", endSession: () => {}, clearReason: () => {}, retry: () => {} });

export function useAccount(): AccountState {
  return useContext(AccountContext);
}

export function AccountProvider({ children }: { children: ReactNode }) {
  const [user, saveUser] = useState<AccountUser | null>(null);
  const [endedReason, setEndedReason] = useState("");
  const [checking, setChecking] = useState(true);
  const [unavailable, setUnavailable] = useState(false);
  const [draftOwner, keepDraft] = useState<string>();
  const active = useRef<AccountUser | null>(null);
  const generation = useRef(0);
  const channel = useRef<BroadcastChannel | null>(null);

  // 계정이 바뀐 뒤 돌아온 이전 응답이 새 화면을 덮지 않도록 번호를 올린다.
  const apply = useCallback((next: AccountUser | null, reason = "") => {
    generation.current++;
    const previous = active.current;
    if (!next || previous?.id !== next.id) {
      changeSession(next?.id);
      resetRunner();
    }
    // 명시적 로그아웃과 달리 세션 만료 때만 현재 탭의 학습 화면을 잠근다.
    keepDraft(reason && document.querySelector("[data-draft]") ? previous?.id : undefined);
    active.current = next;
    saveUser(next);
    setEndedReason(reason);
    setChecking(false);
    setUnavailable(false);
  }, []);

  const setUser = useCallback((next: AccountUser | null) => {
    apply(next);
    channel.current?.postMessage(next ? "login" : "logout");
  }, [apply]);
  const endSession = useCallback((reason: string) => apply(null, reason), [apply]);

  const check = useCallback(async () => {
    const ticket = ++generation.current;
    try {
      const profile = await getJson<AccountUser>("/api/auth/me");
      if (ticket !== generation.current) return;
      if (!profile?.email) throw new Error();
      apply(profile);
    } catch (error) {
      if (ticket !== generation.current) return;
      if (error instanceof ApiError && error.status === 401) {
        if (active.current) endSession("로그인이 만료되었습니다.");
        else {
          setChecking(false);
          setUnavailable(false);
        }
      } else {
        setUnavailable(true);
      }
    }
  }, [apply, endSession]);

  useEffect(() => {
    const expire = () => endSession("로그인이 만료되었습니다.");
    const refresh = () => {
      setChecking(true);
      void check();
    };
    const changed = () => {
      apply(null);
      refresh();
    };
    // 뒤로 가기로 보존된 문서가 다시 나타날 때도 계정을 확인한다.
    const restored = (event: PageTransitionEvent) => { if (event.persisted) refresh(); };
    const visibility = () => {
      if (document.hidden) setChecking(true);
      else refresh();
    };
    if (typeof BroadcastChannel !== "undefined") {
      channel.current = new BroadcastChannel("prometheus-account");
      channel.current.onmessage = ({ data }) => data === "logout" ? apply(null) : refresh();
    }
    window.addEventListener("pm-expired", expire);
    window.addEventListener("pm-account-changed", changed);
    window.addEventListener("pageshow", restored);
    document.addEventListener("visibilitychange", visibility);
    void check();
    return () => {
      generation.current++;
      channel.current?.close();
      window.removeEventListener("pm-expired", expire);
      window.removeEventListener("pm-account-changed", changed);
      window.removeEventListener("pageshow", restored);
      document.removeEventListener("visibilitychange", visibility);
      changeSession();
    };
  }, [apply, check, endSession]);

  return (
    <AccountContext.Provider value={{ user, signedIn: checking ? null : !!user, setUser, endedReason,
      endSession, draftOwner, unavailable, retry: check, clearReason: () => setEndedReason("") }}>
      {children}
    </AccountContext.Provider>
  );
}
