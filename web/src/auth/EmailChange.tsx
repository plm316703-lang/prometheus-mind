// 인증된 주소의 변경만 담당한다. 최종 응답을 받기 전에는 계정 정보를 바꾸지 않는다.
import { useEffect, useState } from "react";
import { ApiError, postJson } from "../api";
import { useAccount } from "./AccountProvider";

type Props = {
  busy: boolean;
  setBusy: (value: boolean) => void;
  onDone: (changed: boolean) => void;
};

export function EmailChange({ busy, setBusy, onDone }: Props) {
  const { user, setUser, endSession } = useAccount();
  const [email, setEmail] = useState("");
  const [checking, setChecking] = useState(false);
  const [needsCode, setNeedsCode] = useState(false);
  const [retryAt, setRetryAt] = useState(0);
  const [now, setNow] = useState(Date.now);
  const [error, setError] = useState("");
  const remaining = Math.max(0, Math.ceil((retryAt - now) / 1000));

  useEffect(() => {
    if (!retryAt) return;
    const timer = window.setInterval(() => {
      const time = Date.now();
      setNow(time);
      if (time >= retryAt) setRetryAt(0);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [retryAt]);

  async function submit(form: HTMLFormElement, resend = false) {
    if (busy || user?.email_verified !== true) return;
    const address = email.trim().toLowerCase();
    setError("");
    setBusy(true);
    try {
      if (!checking || resend) {
        const result = await postJson<{ retry_after: number }>("/api/auth/email-change/send", { email: address });
        const time = Date.now();
        setNow(time);
        setRetryAt(time + result.retry_after * 1000);
        setEmail(address);
        setChecking(true);
        setNeedsCode(false);
        if (resend) form.reset();
        return;
      }
      const fields = new FormData(form);
      const result = await postJson<{ email: string; email_verified: boolean }>("/api/auth/email-change/verify", {
        email: address, code: fields.get("code"), current_password: fields.get("current_password"),
      });
      if (result?.email !== address || result.email_verified !== true) throw new Error("변경된 주소를 확인할 수 없습니다.");
      setUser({ ...user, email: address, email_verified: true });
      onDone(true);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          endSession(err.detail);
          return;
        }
        if (["NEW_VERIFICATION_CODE_REQUIRED", "WRONG_PASSWORD", "CHALLENGE_EXPIRED"].includes(err.code ?? "")) {
          form.reset();
          setNeedsCode(true);
        }
        setError(err.detail);
      } else {
        setError((err as Error).message);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <form key={checking ? "verify" : "send"} onSubmit={(event) => {
      event.preventDefault();
      void submit(event.currentTarget);
    }}>
      {checking ? (
        <>
          <p style={{ overflowWrap: "anywhere" }}>{email}</p>
          <p className="muted">사용할 수 있는 주소로만 번호를 보냅니다. 5분 안에 입력해 주세요.</p>
          <label>인증번호 6자리
            <input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}"
              maxLength={6} required disabled={busy || needsCode} />
          </label>
          <label>현재 비밀번호
            <input name="current_password" type="password" autoComplete="current-password"
              maxLength={128} required disabled={busy || needsCode} />
          </label>
          <p className="muted">변경이 끝나면 기존 주소로 알림을 보냅니다.</p>
        </>
      ) : (
        <>
          <p className="muted">인증을 마칠 때까지 현재 로그인 주소가 유지됩니다.</p>
          <label>새 이메일
            <input type="email" name="email" value={email} autoComplete="email" required disabled={busy}
              onChange={(event) => setEmail(event.target.value)} />
          </label>
        </>
      )}
      {error && <p role="alert" className="error">{error}</p>}
      <button className="primary" disabled={busy || (checking && needsCode)}>
        {busy ? "처리 중…" : checking ? "이메일 변경 확정" : "인증번호 보내기"}
      </button>
      {checking && <>
        <button className="ghost" type="button" disabled={busy || remaining > 0}
          onClick={(event) => void submit(event.currentTarget.form!, true)}>
          {remaining ? "재전송까지 " + remaining + "초" : "인증번호 재전송"}
        </button>
        <button className="ghost" type="button" disabled={busy}
          onClick={() => { setChecking(false); setError(""); }}>주소 수정</button>
      </>}
      <button className="ghost" type="button" disabled={busy} onClick={() => onDone(false)}>취소</button>
    </form>
  );
}
