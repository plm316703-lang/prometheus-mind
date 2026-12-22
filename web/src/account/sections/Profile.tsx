// ③ 화면 조각 계층 — 프로필 구역: 받은 사용자의 닉네임과 이메일을 보여 주고, 닉네임 수정을 연다 (AI 작성: Claude)
// 이메일 변경은 머리말의 계정 메뉴에 있다
import type { AccountUser } from "../../auth/types";
import { Nickname } from "./Nickname";

export function Profile({ user }: { user: AccountUser }) {
  return (
    <section className="profile" aria-labelledby="profile-title">
      <h2 id="profile-title" className="visually-hidden">
        프로필
      </h2>
      {/* 머리말의 계정 버튼과 같은 글자. 장식이라 화면 읽기 프로그램에는 읽히지 않게 한다 */}
      <span className="profile__mark" aria-hidden="true">
        {(user.display_name || user.email).slice(0, 1).toUpperCase()}
      </span>
      <strong className="profile__name">{user.display_name ?? "닉네임 없음"}</strong>
      <p>
        {user.email} <EmailStatus verified={user.email_verified} />
      </p>
      <Nickname current={user.display_name} />
    </section>
  );
}

// 인증 여부는 서버가 알려 줄 때만 표시한다. 값이 없으면(undefined) 인증됐다고도, 안 됐다고도 하지 않는다 (0021 5항)
function EmailStatus({ verified }: { verified?: boolean }) {
  if (verified === undefined) return null;
  return <span className={`badge ${verified ? "account-verified" : "prepared"}`}>{verified ? "인증됨" : "미인증"}</span>;
}
