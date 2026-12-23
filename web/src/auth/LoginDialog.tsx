// 이메일 인증이 끝나기 전에는 임시 쿠키만 사용한다. 로그인 상태는 완료 응답에서만 바꾼다.
import { useEffect, useState } from "react";
import type { RefObject } from "react";
import { ApiError, postJson } from "../api";
import { useAccount } from "./AccountProvider";
import { Link } from "react-router";
import { AccountRecovery } from "./AccountRecovery";
import type { AccountUser } from "./types";

type Step = "login" | "recovery" | "email" | "code" | "password";
type Purpose = "register" | "login" | "reset";

export function LoginDialog({ dialogRef }: { dialogRef: RefObject<HTMLDialogElement | null> }) {
  const { setUser } = useAccount();
  const [step, setStep] = useState<Step>("login");
  const [purpose, setPurpose] = useState<Purpose>("login");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [deleteAfter, setDeleteAfter] = useState(""); // 복구 화면에 보여 줄 삭제 예정 시각
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [sentTo, setSentTo] = useState("");
  const [retryAt, setRetryAt] = useState(0);
  const [now, setNow] = useState(Date.now);
  const [needsNewCode, setNeedsNewCode] = useState(false);
  // 가입할 때만 묻는다. 만 14세 미만의 이메일을 서버로 보내지 않도록 인증 메일보다 먼저 확인한다 (0026)
  const [age, setAge] = useState<"" | "over" | "under">("");
  const [agreed, setAgreed] = useState(false);
  const signingUp = purpose === "register" && step === "email";
  const remaining = Math.max(0, Math.ceil((retryAt - now) / 1000));

  const waiting = remaining > 0 && sentTo === email.trim().toLowerCase();

  useEffect(() => {
    if (!retryAt) return;
    const timer = window.setInterval(() => {
      const time = Date.now();
      setNow(time);
      if (time >= retryAt) setRetryAt(0);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [retryAt]);

  function move(next: Step) {
    setStep(next);
    setVisible(false);
    setCode("");
    setNeedsNewCode(false);
    setError("");
    setNotice("");
  }

  function start(next: Purpose) {
    setPurpose(next);
    setAge("");
    setAgreed(false);
    if (next !== "reset") setEmail("");
    setRetryAt(0);
    move(next === "login" ? "login" : "email");
  }

  function finish(user: AccountUser | undefined) {
    if (!user?.email) throw new Error("로그인 정보를 확인하지 못했습니다. 다시 시도해 주세요.");
    setUser(user);
    dialogRef.current?.close();
  }

  async function login(form: HTMLFormElement) {
    const password = new FormData(form).get("password");
    try {
      finish(await postJson<AccountUser>("/api/auth/login", { email, password }));
    } catch (err) {
      if (!(err instanceof ApiError) || err.code !== "ACCOUNT_RECOVERY_REQUIRED") throw err;
      form.reset();
      setVisible(false);
      if (!err.deleteAfter || !Number.isFinite(Date.parse(err.deleteAfter))) throw err;
      // 기한을 아는 경우에만 복구 화면을 연다. 복구 요청은 그 화면(AccountRecovery)에서만 보낸다
      setDeleteAfter(err.deleteAfter);
      move("recovery");
    }
  }

  async function submit(form: HTMLFormElement, resend = false) {
    if (busy || ((resend || step === "email") && waiting)) return;
    if (signingUp && (age !== "over" || !agreed)) return; // 버튼을 거치지 않은 제출도 막는다
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (step === "email" || resend) {
        const result = await postJson<{ retry_after?: number } | undefined>(
          "/api/auth/verification/send", { email, purpose },
        );
        const time = Date.now();
        setSentTo(email.trim().toLowerCase());
        setNow(time);
        setRetryAt(time + (result?.retry_after ?? 60) * 1000);
        move("code");
        if (purpose === "reset") {
          setNotice("인증된 계정이 있으면 해당 주소로 재설정 번호를 보냅니다.");
        } else setNotice(resend ? "새 번호를 요청했습니다. 가장 최근에 받은 번호를 입력하세요." : "메일함을 확인해 주세요.");
      } else if (step === "code") {
        if (needsNewCode) return;
        const path = "/api/auth/verification/verify";
        const body = { email, purpose, code };
        if (purpose === "login") {
          finish(await postJson<AccountUser>(path, body));
        } else {
          const result = await postJson<{ verified: boolean }>(path, body);
          if (result?.verified !== true) throw new Error("인증 결과를 확인하지 못했습니다. 새 번호를 요청해 주세요.");
          move("password");
        }
      } else if (step === "password" && purpose === "reset") {
        const new_password = new FormData(form).get("password");
        await postJson<void>("/api/auth/password/reset", { email, new_password });
        setPurpose("login");
        setRetryAt(0);
        move("login");
        setNotice("비밀번호를 재설정했습니다. 새 비밀번호로 다시 로그인해 주세요.");
      } else if (step === "login") {
        await login(form);
      } else {
        const password = new FormData(form).get("password");
        finish(await postJson<AccountUser>("/api/auth/register", {
          email, password, age_14_or_older: age === "over", policy_agreed: agreed,
        }));
      }
    } catch (err) {
      if (err instanceof ApiError && step === "login" && err.code === "EMAIL_VERIFICATION_REQUIRED") {
        requireVerification(err.detail);
      } else if (err instanceof ApiError && err.code === "CHALLENGE_EXPIRED") {
        setRetryAt(0);
        move(purpose === "login" ? "login" : "email");
        setError(err.detail);
      } else if (err instanceof ApiError && err.code === "NEW_VERIFICATION_CODE_REQUIRED") {
        setCode("");
        setNeedsNewCode(true);
        setError("이 번호는 더 이상 사용할 수 없습니다. 새 번호를 요청하세요.");
      } else if (err instanceof ApiError && err.code === "INVALID_VERIFICATION_CODE") {
        setCode("");
        setError("인증번호가 다릅니다. 다시 확인해 주세요.");
      } else {
        setError(err instanceof ApiError ? err.detail : (err as Error).message);
      }
    } finally {
      setBusy(false);
    }
  }

  // 복구 화면이 끝난 뒤 갈 곳
  function requireVerification(detail: string) {
    setPurpose("login");
    move("email");
    setNotice(detail);
  }

  const resetting = purpose === "reset";
  const title = {
    login: "로그인", recovery: "탈퇴 신청 중인 계정", email: resetting ? "비밀번호 재설정" : "이메일 인증",
    code: "인증번호 입력", password: resetting ? "새 비밀번호 설정" : "비밀번호 설정",
  }[step];
  const action = { login: "로그인", recovery: "", email: "인증번호 보내기", code: "인증번호 확인", password: resetting ? "비밀번호 재설정" : "가입 완료" }[step];
  const showPassword = step === "login" || step === "password";

  return (
    <dialog
      ref={dialogRef}
      className="access"
      aria-labelledby="access-title"
      onCancel={(event) => { if (busy) event.preventDefault(); }}
      onClose={() => {
        dialogRef.current?.querySelector("form")?.reset();
        start("login");
      }}
    >
      <button type="button" className="ghost close" disabled={busy} aria-label="닫기" onClick={() => dialogRef.current?.close()}>
        ×
      </button>
      <img width="68" src="/hero-flame.png" alt="" />
      <h2 id="access-title">{title}</h2>
      {step === "recovery" ? (
        <AccountRecovery
          email={email}
          deleteAfter={deleteAfter}
          busy={busy}
          onBusyChange={setBusy}
          onRecovered={finish}
          onKept={() => { move("login"); setNotice("탈퇴 신청을 유지합니다. 로그인하지 않았습니다."); }}
          onVerificationRequired={requireVerification}
          onRestart={(detail) => { move("login"); setError(detail); }}
        />
      ) : (
        <form key={step} onSubmit={(event) => {
          event.preventDefault();
          void submit(event.currentTarget);
        }}>
          {notice && <p className="muted" role="status">{notice}</p>}
          {step === "code" || step === "password" ? (
            <p style={{ overflowWrap: "anywhere" }}>{email}</p>
          ) : (
            <label>
              이메일
              <input name="email" type="email" autoComplete="username" required disabled={busy}
                value={email} onChange={(event) => setEmail(event.target.value)} />
            </label>
          )}
          {signingUp && (
            <>
              <fieldset className="access__age" disabled={busy}>
                <legend>나이</legend>
                <label><input type="radio" name="age" required checked={age === "over"} onChange={() => setAge("over")} /> 만 14세 이상</label>
                <label><input type="radio" name="age" required checked={age === "under"} onChange={() => setAge("under")} /> 만 14세 미만</label>
              </fieldset>
              {age === "under" ? (
                <p role="status">만 14세 미만은 보호자의 동의가 필요해요. 지금 보호자 동의 기능을 준비하고 있어서 아직 가입할 수 없어요. 입력한 이메일은 보내지 않았어요.</p>
              ) : (
                <label className="access__check">
                  <input type="checkbox" name="policy" required disabled={busy} checked={agreed} onChange={(event) => setAgreed(event.target.checked)} />
                  {/* 새 탭으로 열어 쓰던 내용을 지킨다 */}
                  <span><Link to="/privacy" target="_blank" rel="noopener">개인정보처리방침</Link>에 동의합니다</span>
                </label>
              )}
            </>
          )}
          {step === "email" && age !== "under" && <p className="muted">인증번호를 받을 주소를 확인해 주세요. 주소가 틀렸다면 수정할 수 있어요.</p>}
          {step === "code" && (
            <>
              <label>
                인증번호 6자리
                <input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}"
                  maxLength={6} required disabled={busy || needsNewCode} value={code}
                  onChange={(event) => setCode(event.target.value.replace(/[^0-9]/g, ""))} />
              </label>
              <p className="muted">발급 후 5분 안에 입력하세요. 메일이 없다면 스팸함도 확인해 주세요.</p>
            </>
          )}
          {showPassword && (
            <>
              <label>
                {resetting ? "새 비밀번호" : "비밀번호"}
                <input name="password" type={visible ? "text" : "password"} required disabled={busy}
                  autoComplete={step === "login" ? "current-password" : "new-password"} />
              </label>
              <button type="button" className="ghost" disabled={busy} onClick={() => setVisible(!visible)}>
                비밀번호 {visible ? "숨기기" : "보기"}
              </button>
              {resetting
                ? <p className="muted">8~128자로 입력하세요. 재설정하면 모든 기기에서 로그아웃됩니다.</p>
                : <p className="muted">학습 기록은 내 계정에만 저장됩니다.</p>}
            </>
          )}
          {step === "login" && <p className="muted">탈퇴 신청 후 7일 안에 계정을 복구할 수 있습니다.</p>}
          {error && <p className="error" role="alert">{error}</p>}
          <button type="submit" className="primary" disabled={busy || (step === "code" && needsNewCode) || (step === "email" && waiting) || (signingUp && age === "under")}>
            {busy ? "처리 중…" : step === "email" && waiting ? remaining + "초 뒤 재전송" : action}
          </button>
          {step === "login" && (
            <button type="button" className="ghost" disabled={busy} onClick={() => start("reset")}>
              비밀번호를 잊으셨나요?
            </button>
          )}
          {step === "email" && waiting && (
            <button type="button" className="ghost" disabled={busy} onClick={() => move("code")}>인증번호 입력으로 돌아가기</button>
          )}
          {step === "code" && (
            <div>
              <button type="button" className="ghost" disabled={busy || remaining > 0}
                onClick={(event) => void submit(event.currentTarget.form!, true)}>
                {remaining ? "재전송까지 " + remaining + "초" : "인증번호 재전송"}
              </button>
              <button type="button" className="ghost" disabled={busy} onClick={() => move("email")}>이메일 수정</button>
            </div>
          )}
          <button type="button" className="ghost" disabled={busy} onClick={() => start(step === "login" ? "register" : "login")}>
            {step === "login" ? "회원가입" : "로그인으로 돌아가기"}
          </button>
        </form>
      )}
    </dialog>
  );
}
