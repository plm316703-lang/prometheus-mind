// 내 계정 화면 (/account) — 결정 0021 순서 2 (AI 작성: Claude)
// ④ 전체 화면 계층: 로그인 상태를 확인하고, 로그인한 사람에게만 구역을 차례로 보여 준다
//   프로필 → 보안(비밀번호 변경) → 로그인한 기기 → 내 데이터 → 탈퇴
import { useEffect, useState } from "react";
import { useAccount } from "../auth/AccountProvider";
import { DataExport } from "./sections/DataExport";
import { Devices } from "./sections/Devices";
import { Profile } from "./sections/Profile";
import { Security } from "./sections/Security";
import { Withdrawal } from "./sections/Withdrawal";
import "./account.css";

export function AccountPage() {
  const { user, signedIn } = useAccount();
  const [devicesVersion, setDevicesVersion] = useState(0); // 바뀔 때마다 기기 목록을 새로 받는다
  const [deleteAfter, setDeleteAfter] = useState(""); // 방금 탈퇴를 신청했다면 삭제 예정 시각
  // 다시 로그인하면 지난 신청 안내를 지운다 (복구한 뒤 로그아웃했을 때 옛 안내가 다시 나오지 않게)
  useEffect(() => {
    if (user) setDeleteAfter("");
  }, [user]);
  if (signedIn === null) return <p className="muted">불러오는 중…</p>;
  if (!user)
    return (
      <div className="reading">
        <h1 className="page-title">내 계정</h1>
        {deleteAfter && <WithdrawalNotice deleteAfter={deleteAfter} />}
        <p>로그인이 필요합니다. 오른쪽 위의 로그인 버튼을 눌러 주세요.</p>
      </div>
    );
  return (
    <div key={user.id} className="reading account-page">
      <h1 className="page-title">내 계정</h1>
      <Profile user={user} />
      <Security email={user.email} onChanged={() => setDevicesVersion((version) => version + 1)} />
      {/* key가 바뀌면 React가 이 구역을 새로 만들어서 목록을 처음부터 다시 받는다 */}
      <Devices key={devicesVersion} />
      <DataExport />
      <Withdrawal email={user.email} onRequested={setDeleteAfter} />
    </div>
  );
}

// 탈퇴 신청 직후의 안내. 서버의 UTC 시각을 이 컴퓨터의 시간대로 바꿔 보여 준다
function WithdrawalNotice({ deleteAfter }: { deleteAfter: string }) {
  return (
    <p role="status">
      탈퇴를 신청했습니다. 계정은{" "}
      <time dateTime={deleteAfter}>
        {new Date(deleteAfter).toLocaleString("ko-KR", { dateStyle: "long", timeStyle: "short" })}
      </time>
      에 삭제될 예정입니다. 그 전에 로그인하면 계정을 복구할 수 있습니다.
    </p>
  );
}
