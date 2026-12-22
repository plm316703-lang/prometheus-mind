// 보안 구역: 비밀번호 변경의 상태(usePasswordChange)와 화면 조각(PasswordForm)을 이어 준다 (AI 작성: Claude)
import { usePasswordChange } from "../usePasswordChange";
import { PasswordForm } from "./PasswordForm";

interface Props {
  email: string;
  onChanged: () => void; // 비밀번호를 바꾼 뒤 부른다 (다른 기기가 로그아웃됐으니 기기 목록을 새로 받게)
}

export function Security({ email, onChanged }: Props) {
  const { busy, done, error, change } = usePasswordChange();
  return (
    <section aria-labelledby="security-title">
      <h2 id="security-title">보안</h2>
      <p className="muted">비밀번호를 바꾸면 이 기기만 로그인이 유지되고, 다른 기기는 모두 로그아웃됩니다.</p>
      <PasswordForm
        email={email}
        busy={busy}
        onSubmit={async (input) => {
          const changed = await change(input);
          if (changed) onChanged();
          return changed;
        }}
      />
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <p className="account-notice" role="status">
        {done && "비밀번호를 바꿨습니다. 다른 기기는 모두 로그아웃됐습니다."}
      </p>
    </section>
  );
}
