// ② 상태 관리 계층: 로그인한 기기 목록이 지금 어떤 상태인지 기억하고 바꾼다 (AI 작성: Claude)
// 아래 계층(accountApi)에 요청을 맡기고, 결과를 위 계층(화면)이 그대로 그릴 수 있는 값으로 돌려준다
// 화면에 보일 안내 문장이나 모양은 여기서 정하지 않는다 (서버가 보낸 오류 문장만 그대로 전한다)
import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api";
import { useAccount } from "../auth/AccountProvider";
import { getDevices, logoutDevice } from "./accountApi";
import type { Device } from "./accountApi";

export interface DevicesState {
  devices: Device[] | null; // null = 아직 못 불러옴
  busyId: string | null; // 로그아웃 처리 중인 기기의 id
  loggedOut: Device | null; // 방금 로그아웃시킨 기기 (완료 안내용)
  error: string; // 실패했을 때 서버가 보낸 문장. 없으면 빈 글자
  logout: (device: Device) => Promise<void>;
}

export function useDevices(): DevicesState {
  const { setUser } = useAccount();
  const [devices, setDevices] = useState<Device[] | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [loggedOut, setLoggedOut] = useState<Device | null>(null);
  const [error, setError] = useState("");

  // 401 = 그 사이 로그인이 끝났다 (다른 기기에서 나를 로그아웃시킨 경우 등) → 앱 전체를 로그인 안 한 상태로 바꾼다
  const handleError = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) setUser(null);
      else setError(err instanceof ApiError ? err.detail : (err as Error).message);
    },
    [setUser],
  );

  // 화면이 처음 열릴 때 목록을 한 번 불러온다
  useEffect(() => {
    let active = true; // 응답이 오기 전에 화면을 떠나면 상태를 바꾸지 않는다
    getDevices()
      .then((list) => active && setDevices(list))
      .catch((err) => active && handleError(err));
    return () => {
      active = false;
    };
  }, [handleError]);

  // 성공했을 때만 목록에서 뺀다. 실패하면 기기를 남겨서 다시 누를 수 있게 한다
  async function logout(device: Device) {
    setBusyId(device.id);
    setError("");
    setLoggedOut(null);
    try {
      await logoutDevice(device.id);
      setDevices((list) => list && list.filter((item) => item.id !== device.id));
      setLoggedOut(device);
    } catch (err) {
      handleError(err);
    } finally {
      setBusyId(null);
    }
  }

  return { devices, busyId, loggedOut, error, logout };
}
