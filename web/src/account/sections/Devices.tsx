// 로그인한 기기 구역: 상태(useDevices)와 화면 조각(DeviceList)을 이어 준다 (AI 작성: Claude)
// 안내 문장은 여기서 정한다: 불러오는 중, 실패, 로그아웃 완료
import { deviceName } from "../device";
import { ALL_DEVICES, useDevices } from "../useDevices";
import { DeviceList } from "./DeviceList";

export function Devices() {
  const { devices, busyId, loggedOut, error, logout, logoutAll } = useDevices();
  return (
    <section aria-labelledby="devices-title">
      <h2 id="devices-title">로그인한 기기</h2>
      <p className="muted">모르는 기기가 있으면 로그아웃시키고 비밀번호를 바꾸세요.</p>
      {devices === null && !error && <p className="muted">불러오는 중…</p>}
      {devices && <DeviceList devices={devices} busyId={busyId} onLogout={(device) => void logout(device)} />}
      {devices && (
        <>
          <p className="muted">모든 기기에서 로그아웃하면 지금 쓰는 이 기기도 함께 로그아웃됩니다.</p>
          <button type="button" disabled={busyId !== null} onClick={() => void logoutAll()}>
            {busyId === ALL_DEVICES ? "처리 중…" : "모든 기기에서 로그아웃"}
          </button>
        </>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {/* 늘 그려 두어야 글자가 바뀔 때 화면 읽기 프로그램이 읽어 준다 */}
      <p className="account-notice" role="status">
        {loggedOut && `${deviceName(loggedOut.user_agent)} 기기를 로그아웃했습니다.`}
      </p>
    </section>
  );
}
