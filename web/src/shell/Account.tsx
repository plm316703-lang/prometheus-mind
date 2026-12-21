import { createContext, useEffect, useRef, useState } from "react";
import { ApiError, getJson, postJson } from "../api";

// 로그인 상태: true = 로그인, false = 로그인 안 함, null = 아직 확인 중 (첫 화면이 잠깐 잘못 보이지 않게)
export const SignedIn = createContext<boolean | null>(false);
type User = {email: string; display_name: string | null; deletion_cancelled?: boolean};

export function Account({onChange}: {onChange: (value: boolean | null) => void}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [user, setUser] = useState<User | null>(null);
  const [register, setRegister] = useState(false);
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    let active = true;
    getJson<User>("/api/auth/me").then(profile => {
      if (active && profile?.email) {
        setUser(profile);
        onChange(true);
      } else if (active) onChange(false);
    }).catch(() => { if (active) onChange(false); }).finally(() => { if (active) setChecking(false); });
    return () => { active = false; };
  }, [onChange]);

  async function submit(form: HTMLFormElement) {
    setBusy(true);
    setError("");
    try {
      const next = user
        ? await postJson<void>("/api/auth/logout", {}).then(() => null)
        : await postJson<User>(register ? "/api/auth/register" : "/api/auth/login", Object.fromEntries(new FormData(form)));
      setUser(next);
      onChange(Boolean(next));
      dialog.current?.close();
    } catch (err) {
      // 로그인 창에는 "(HTTP 401)" 같은 번호 없이 문장만 보여 준다
      setError(err instanceof ApiError ? err.detail : (err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const title = user ? "내 계정" : register ? "회원가입" : "로그인";
  return <>
    <button className="account" disabled={checking} aria-label={user ? "내 계정" : "로그인"}
      onClick={() => dialog.current?.showModal()}>
      {user ? (user.display_name || user.email).slice(0, 1).toUpperCase() : "로그인"}
    </button>
    <dialog ref={dialog} className="access" aria-labelledby="access-title"
      onCancel={event => { if (busy) event.preventDefault(); }}
      onClose={() => {
        dialog.current?.querySelector("form")?.reset();
        setError(""); setVisible(false); setRegister(false);
      }}>
      <button className="ghost close" disabled={busy} aria-label="닫기" onClick={() => dialog.current?.close()}>×</button>
      <img width="68" src="/hero-flame.png" alt="" />
      <h2 id="access-title">{title}</h2>
      <form onSubmit={event => { event.preventDefault(); void submit(event.currentTarget); }}>
        {user ? <p>{user.email}</p> : <>
          <label>이메일<input name="email" type="email" autoComplete="username" required /></label>
          <label>비밀번호
            <input name="password" type={visible ? "text" : "password"} required autoComplete={register ? "new-password" : "current-password"} />
          </label>
          <button type="button" className="ghost" onClick={() => setVisible(!visible)}>비밀번호 {visible ? "숨기기" : "보기"}</button>
        </>}
        <p className="muted">이 서버의 학습 기록은 계정과 관계없이 공유됩니다.</p>
        {!register && !user && <p className="muted">탈퇴 신청 후 7일 안에 로그인하면 탈퇴가 취소됩니다.</p>}
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "처리 중…" : user ? "로그아웃" : title}</button>
        {!user && <button type="button" className="ghost" disabled={busy}
          onClick={() => { setRegister(!register); setVisible(false); setError(""); }}>
          {register ? "로그인으로 돌아가기" : "회원가입"}</button>}
      </form>
    </dialog>
    {user?.deletion_cancelled && <span role="status" className="restored">탈퇴가 취소되었습니다.</span>}
  </>;
}
