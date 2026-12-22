// 내 계정 화면 (/account) — 결정 0021 순서 2 (AI 작성: Claude)
// ④ 전체 화면 계층: 로그인 상태를 확인하고, 로그인한 사람에게만 구역을 차례로 보여 준다
//   프로필 → 로그인한 기기  (다음: 비밀번호 변경, 내 데이터, 탈퇴)
import { useAccount } from "../auth/AccountProvider";
import { Devices } from "./sections/Devices";
import { Profile } from "./sections/Profile";
import "./account.css";

export function AccountPage() {
  const { user, signedIn } = useAccount();
  if (signedIn === null) return <p className="muted">불러오는 중…</p>;
  if (!user)
    return (
      <div className="reading">
        <h1 className="page-title">내 계정</h1>
        <p>로그인이 필요합니다. 오른쪽 위의 로그인 버튼을 눌러 주세요.</p>
      </div>
    );
  return (
    <div className="reading account-page">
      <h1 className="page-title">내 계정</h1>
      <Profile user={user} />
      <Devices />
    </div>
  );
}
