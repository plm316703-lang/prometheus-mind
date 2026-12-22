// 로그인·회원가입 창 (결정 0021 순서 1에서 shell/Account.tsx를 나눈 것, AI 작성: Claude)
// 여는 버튼은 account/AccountMenu.tsx에 있고, dialogRef로 이 창을 연다
// 이메일 인증 단계는 이 파일에 더한다 (0021 순서 4, 담당: Codex)
import { useState } from "react";
import type { RefObject } from "react";
import { ApiError, postJson } from "../api";
import { useAccount } from "./AccountProvider";
import type { AccountUser } from "./types";

export function LoginDialog({ dialogRef }: { dialogRef: RefObject<HTMLDialogElement | null> }) {
  const { setUser } = useAccount();
  const [register, setRegister] = useState(false); // true = 회원가입, false = 로그인
  const [visible, setVisible] = useState(false); // 비밀번호 보기
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(form: HTMLFormElement) {
    setBusy(true);
    setError("");
    try {
      const path = register ? "/api/auth/register" : "/api/auth/login";
      setUser(await postJson<AccountUser>(path, Object.fromEntries(new FormData(form))));
      dialogRef.current?.close();
    } catch (err) {
      // 로그인 창에는 "(HTTP 401)" 같은 번호 없이 문장만 보여 준다
      setError(err instanceof ApiError ? err.detail : (err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const title = register ? "회원가입" : "로그인";
  return (
    <dialog
      ref={dialogRef}
      className="access"
      aria-labelledby="access-title"
      onCancel={(event) => {
        if (busy) event.preventDefault(); // 처리 중에는 Esc로 닫지 않는다
      }}
      onClose={() => {
        dialogRef.current?.querySelector("form")?.reset(); // 닫으면 적던 비밀번호를 남기지 않는다
        setError("");
        setVisible(false);
        setRegister(false);
      }}
    >
      <button className="ghost close" disabled={busy} aria-label="닫기" onClick={() => dialogRef.current?.close()}>
        ×
      </button>
      <img width="68" src="/hero-flame.png" alt="" />
      <h2 id="access-title">{title}</h2>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void submit(event.currentTarget);
        }}
      >
        <label>
          이메일
          <input name="email" type="email" autoComplete="username" required />
        </label>
        <label>
          비밀번호
          <input
            name="password"
            type={visible ? "text" : "password"}
            required
            autoComplete={register ? "new-password" : "current-password"}
          />
        </label>
        <button type="button" className="ghost" onClick={() => setVisible(!visible)}>
          비밀번호 {visible ? "숨기기" : "보기"}
        </button>
        <p className="muted">이 서버의 학습 기록은 계정과 관계없이 공유됩니다.</p>
        {!register && <p className="muted">탈퇴 신청 후 7일 안에 로그인하면 탈퇴가 취소됩니다.</p>}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button className="primary" disabled={busy}>
          {busy ? "처리 중…" : title}
        </button>
        <button
          type="button"
          className="ghost"
          disabled={busy}
          onClick={() => {
            setRegister(!register);
            setVisible(false);
            setError("");
          }}
        >
          {register ? "로그인으로 돌아가기" : "회원가입"}
        </button>
      </form>
    </dialog>
  );
}
