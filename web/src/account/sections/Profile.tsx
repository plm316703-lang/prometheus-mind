// ③ 화면 조각 계층 — 프로필 구역: 받은 사용자의 닉네임과 이메일을 그리기만 한다 (AI 작성: Claude)
// 닉네임 수정은 개발자가 API를 만든 뒤에 붙인다 (0021 순서 3). 이메일 변경은 순서 7까지 읽기 전용이다
import type { AccountUser } from "../../auth/types";

export function Profile({ user }: { user: AccountUser }) {
  return (
    <section aria-labelledby="profile-title">
      <h2 id="profile-title">프로필</h2>
      <dl className="account-facts">
        <dt>닉네임</dt>
        <dd>{user.display_name ?? <span className="muted">아직 없음</span>}</dd>
        <dt>이메일</dt>
        <dd>
          {user.email} <EmailStatus verified={user.email_verified} />
        </dd>
      </dl>
    </section>
  );
}

// 인증 여부는 서버가 알려 줄 때만 표시한다. 값이 없으면(undefined) 인증됐다고도, 안 됐다고도 하지 않는다 (0021 5항)
function EmailStatus({ verified }: { verified?: boolean }) {
  if (verified === undefined) return null;
  return <span className={`badge ${verified ? "account-verified" : "prepared"}`}>{verified ? "인증됨" : "미인증"}</span>;
}
