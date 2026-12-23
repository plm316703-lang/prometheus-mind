// 탈퇴 구역: 무엇이 일어나는지 먼저 알리고, 비밀번호를 다시 확인한 뒤 신청한다 (0019 3항, 0021 3항, AI 작성: Claude)
import { useWithdrawal } from "../useWithdrawal";

interface Props {
  email: string; // 비밀번호 관리자가 어느 계정인지 알게 하는 용도
  onRequested: (deleteAfter: string) => void; // 신청이 끝나면 삭제 예정 시각을 넘긴다
}

export function Withdrawal({ email, onRequested }: Props) {
  const { confirming, busy, error, open, cancel, submit } = useWithdrawal(onRequested);
  return (
    <section aria-labelledby="withdrawal-title">
      <h2 id="withdrawal-title">탈퇴</h2>
      <p className="muted">신청하면 모든 기기에서 바로 로그아웃되고, 계정은 7일 뒤 삭제될 예정이 됩니다.</p>
      <p className="muted">7일 안에 다시 로그인하면 계정을 복구할지 고를 수 있습니다.</p>
      <p className="muted">복구하지 않으면 내 학습 기록과 실습 기록도 계정과 함께 삭제됩니다.</p>
      {!confirming && (
        <button type="button" onClick={open}>
          탈퇴하기
        </button>
      )}
      {confirming && (
        <form
          className="account-form"
          onSubmit={(event) => {
            event.preventDefault();
            void submit(String(new FormData(event.currentTarget).get("password")));
          }}
        >
          {/* 화면에는 안 보인다. 비밀번호 관리자가 이 이메일의 비밀번호를 찾게 한다 */}
          <input name="username" value={email} autoComplete="username" readOnly hidden />
          <label>
            탈퇴 확인용 비밀번호
            <input name="password" type="password" autoComplete="current-password" autoFocus required />
          </label>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <div className="account-form__actions">
            <button className="primary" disabled={busy}>
              {busy ? "처리 중…" : "탈퇴 신청"}
            </button>
            <button type="button" className="ghost" disabled={busy} onClick={cancel}>
              취소
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
