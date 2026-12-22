// ③ 화면 조각 계층: 닉네임 수정 버튼과 입력 칸 (AI 작성: Claude)
import { useNickname } from "../useNickname";

export function Nickname({ current }: { current: string | null }) {
  const { editing, busy, error, notice, open, cancel, save } = useNickname();
  if (!editing)
    return (
      <>
        <button type="button" className="ghost" onClick={open}>
          닉네임 수정
        </button>
        <p className="account-notice" role="status">
          {notice}
        </p>
      </>
    );
  return (
    <form
      className="account-form"
      onSubmit={(event) => {
        event.preventDefault();
        void save(String(new FormData(event.currentTarget).get("nickname")));
      }}
    >
      <label>
        닉네임
        <input name="nickname" defaultValue={current ?? ""} autoComplete="nickname" autoFocus disabled={busy} />
      </label>
      <p className="muted">50자까지 쓸 수 있습니다. 비워 두고 저장하면 닉네임을 지웁니다.</p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="account-form__actions">
        <button className="primary" disabled={busy}>
          {busy ? "처리 중…" : "저장"}
        </button>
        <button type="button" className="ghost" disabled={busy} onClick={cancel}>
          취소
        </button>
      </div>
    </form>
  );
}
