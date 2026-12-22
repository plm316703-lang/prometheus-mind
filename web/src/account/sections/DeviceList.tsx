// ③ 화면 조각 계층: 기기 목록과 로그아웃 버튼을 그리기만 한다 (AI 작성: Claude)
// 서버도 상태도 모른다. 필요한 값은 모두 props로 받고, 버튼을 누르면 onLogout으로 알리기만 한다
// 지금 쓰는 기기에는 버튼을 두지 않는다. 여기서 지우면 쿠키가 남으므로, 머리말의 로그아웃을 쓰게 한다
import type { Device } from "../accountApi";
import { deviceName } from "../device";

// "2026-12-22T01:30:00+00:00" → 이 컴퓨터의 시간대로 "2026. 12. 22. 오전 10:30"
const when = (iso: string) => new Date(iso).toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" });

interface Props {
  devices: Device[];
  busyId: string | null; // 로그아웃 처리 중인 기기. 하나라도 처리 중이면 모든 버튼을 막는다
  onLogout: (device: Device) => void;
}

export function DeviceList({ devices, busyId, onLogout }: Props) {
  if (devices.length === 0) return <p className="muted">표시할 기기가 없습니다.</p>;
  return (
    <ul className="devices">
      {devices.map((device) => (
        <li key={device.id}>
          <div>
            <strong>{deviceName(device.user_agent)}</strong>
            {device.current && <span className="badge ai">이 기기</span>}
            <small className="muted">
              <span>마지막 사용 {when(device.last_seen_at ?? device.created_at)}</span> <span>로그인 {when(device.created_at)}</span>
            </small>
          </div>
          {!device.current && (
            <button
              type="button"
              disabled={busyId !== null}
              aria-label={`${deviceName(device.user_agent)} 로그아웃`}
              onClick={() => onLogout(device)}
            >
              {busyId === device.id ? "처리 중…" : "로그아웃"}
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}
