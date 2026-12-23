// 머리말 오른쪽의 계정 버튼 (결정 0021 순서 1에서 shell/Account.tsx를 나눈 것, AI 작성: Claude)
//   로그인 전: "로그인" 버튼 → 로그인 창(auth/LoginDialog)
//   로그인 뒤: 이름 첫 글자 버튼 → 내 계정 창(이메일, 계정 설정으로 가기, 로그아웃)
import { useRef, useState } from "react";
import type { RefObject } from "react";
import { Link } from "react-router";
import { ApiError, postJson } from "../api";
import { useAccount } from "../auth/AccountProvider";
import { EmailChange } from "../auth/EmailChange";
import { LoginDialog } from "../auth/LoginDialog";
import type { AccountUser } from "../auth/types";

export function AccountMenu() {
  const { user, signedIn, endedReason, clearReason } = useAccount();
  // 두 창 중 하나만 그리므로 ref 하나를 같이 쓴다. 버튼은 그대로 남아서, 창이 닫히면 초점이 버튼으로 돌아온다
  const dialog = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button
        className="account"
        disabled={signedIn === null} // 로그인 확인 중에는 누를 수 없다
        aria-label={user ? "내 계정" : "로그인"}
        onClick={() => {
          clearReason();
          dialog.current?.showModal();
        }}
      >
        {user ? (user.display_name || user.email).slice(0, 1).toUpperCase() : "로그인"}
      </button>
      {user ? <MyAccountDialog dialogRef={dialog} user={user} /> : <LoginDialog dialogRef={dialog} />}
      {endedReason && (
        <span role="status" className="restored">
          {endedReason}
        </span>
      )}
      {user?.deletion_cancelled && (
        <span role="status" className="restored">
          탈퇴가 취소되었습니다.
        </span>
      )}
    </>
  );
}

function MyAccountDialog({ dialogRef, user }: { dialogRef: RefObject<HTMLDialogElement | null>; user: AccountUser }) {
  const { setUser } = useAccount();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [changing, setChanging] = useState(false);
  const [changed, setChanged] = useState(false);

  async function logout() {
    if (document.querySelector("[data-dirty]") && !window.confirm("로그아웃하면 저장하지 않은 학습 내용이 사라집니다. 계속할까요?")) return;
    setBusy(true);
    setError("");
    try {
      await postJson<void>("/api/auth/logout", {});
      setUser(null);
      dialogRef.current?.close();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : (err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="access"
      aria-labelledby="my-account-title"
      onCancel={(event) => {
        if (busy) event.preventDefault();
      }}
      onClose={() => { setError(""); setChanging(false); setChanged(false); }}
    >
      <button className="ghost close" disabled={busy} aria-label="닫기" onClick={() => dialogRef.current?.close()}>
        ×
      </button>
      <img width="68" src="/hero-flame.png" alt="" />
      <h2 id="my-account-title">{changing ? "이메일 변경" : "내 계정"}</h2>
      {changing ? (
        <EmailChange busy={busy} setBusy={setBusy} onDone={(done) => {
          setChanging(false);
          setChanged(done);
        }} />
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void logout();
          }}
        >
          <p>{user.email}</p>
          <Link to="/account" onClick={() => dialogRef.current?.close()}>
            계정 설정
          </Link>
          {changed && <p role="status">로그인 이메일이 변경되었습니다.</p>}
          {user.email_verified === true && (
            <button className="ghost" type="button" disabled={busy}
              onClick={() => { setChanging(true); setError(""); }}>이메일 변경</button>
          )}
          <p className="muted">학습 기록은 내 계정에만 저장됩니다.</p>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <button className="primary" disabled={busy}>
            {busy ? "처리 중…" : "로그아웃"}
          </button>
        </form>
      )}
    </dialog>
  );
}
