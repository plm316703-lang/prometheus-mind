// 복구 확인 화면 (결정 0021 3항, AI 작성: Claude)
// 탈퇴 신청 중인 회원이 로그인하면 "계정 복구"와 "탈퇴 유지" 중 하나를 직접 고르게 한다
//   버튼을 눌렀을 때만 서버에 알린다. 창을 닫거나 Esc를 누르면 아무 요청도 보내지 않아 탈퇴 신청이 그대로 남는다
//   고른 뒤 어디로 갈지(로그인 완료, 이메일 인증 등)는 이 화면을 여는 로그인 창이 정한다
import { useState } from "react";
import { ApiError, postJson } from "../api";
import type { AccountUser } from "./types";

interface Props {
  email: string;
  deleteAfter: string; // 삭제 예정 시각 (ISO 8601). 읽을 수 있는 값인지는 로그인 창이 먼저 확인한다
  busy: boolean; // 처리 중에는 로그인 창도 닫히지 않아야 하므로 로그인 창이 기억한다
  onBusyChange: (busy: boolean) => void;
  onRecovered: (user: AccountUser) => void; // 복구와 로그인이 모두 끝났다
  onKept: () => void; // 탈퇴를 유지했다. 로그인하지 않는다
  onVerificationRequired: (detail: string) => void; // 복구는 끝났고 이메일 인증만 남았다
  onRestart: (detail: string) => void; // 10분이 지났거나 더는 복구할 수 없다. 비밀번호부터 다시 확인한다
}

export function AccountRecovery({ email, deleteAfter, busy, onBusyChange, ...next }: Props) {
  const [error, setError] = useState("");

  async function choose(confirm: boolean) {
    onBusyChange(true);
    setError("");
    try {
      // 탈퇴 유지는 204(내용 없음), 복구는 200(사용자 정보)으로 답한다
      const user = await postJson<AccountUser | undefined>("/api/auth/recovery", { email, confirm });
      if (!confirm) next.onKept();
      else if (user?.email) next.onRecovered(user);
      else next.onRestart("로그인 정보를 확인하지 못했습니다. 다시 로그인해 주세요.");
    } catch (err) {
      if (err instanceof ApiError && err.code === "EMAIL_VERIFICATION_REQUIRED") next.onVerificationRequired(err.detail);
      else if (err instanceof ApiError && err.code === "CHALLENGE_EXPIRED") next.onRestart(err.detail);
      else setError(err instanceof ApiError ? err.detail : (err as Error).message); // 서버 꺼짐 등: 다시 고를 수 있게 남는다
    } finally {
      onBusyChange(false);
    }
  }

  return (
    <div>
      <p style={{ overflowWrap: "anywhere" }}>{email}</p>
      <p>
        {/* 서버의 UTC 시각을 이 컴퓨터의 시간대로 바꿔 보여 준다 */}
        <time dateTime={deleteAfter}>
          {new Date(deleteAfter).toLocaleString("ko-KR", { dateStyle: "long", timeStyle: "short" })}
        </time>
        에 삭제될 예정입니다.
      </p>
      <p className="muted">계정을 복구하면 탈퇴 신청이 취소됩니다. 고르지 않고 창을 닫으면 탈퇴 신청이 유지됩니다.</p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <button type="button" className="primary" disabled={busy} onClick={() => void choose(true)}>
        {busy ? "처리 중…" : "계정 복구"}
      </button>
      <button type="button" className="ghost" disabled={busy} onClick={() => void choose(false)}>
        탈퇴 유지
      </button>
    </div>
  );
}
