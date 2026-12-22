// ① 서버 요청 계층: 내 계정 화면이 서버에 보내는 요청을 모아 둔다 (AI 작성: Claude)
// 이 파일은 화면을 모른다. 주소와 응답 모양만 알고, 실패하면 ApiError를 그대로 던진다 (보여 주는 일은 위 계층이 한다)
import { ApiError, deleteJson, getFile, getJson, patchJson, postJson } from "../api";
import type { AccountUser } from "../auth/types";

// 로그인한 기기 하나 (GET /api/auth/sessions 응답의 한 줄)
export interface Device {
  id: string; // 로그아웃시킬 때 쓰는 번호
  user_agent: string | null; // 브라우저가 스스로 밝히는 이름표
  created_at: string; // 로그인한 시각 (ISO 8601, UTC)
  last_seen_at: string | null; // 마지막으로 쓴 시각. 서버가 5분에 한 번만 고친다
  current: boolean; // 지금 이 화면을 연 기기인지
}

// 로그인한 기기 목록을 받는다
export function getDevices(): Promise<Device[]> {
  return getJson<Device[]>("/api/auth/sessions");
}

// 기기 하나를 로그아웃시킨다
export async function logoutDevice(id: string): Promise<void> {
  try {
    await deleteJson(`/api/auth/sessions/${encodeURIComponent(id)}`);
  } catch (error) {
    // 404 = 이미 로그아웃된 기기. 바라던 결과와 같으므로 성공으로 본다. 다른 실패는 위 계층에 알린다
    if (!(error instanceof ApiError && error.status === 404)) throw error;
  }
}

// 지금 쓰는 기기까지 모두 로그아웃시킨다. 서버가 모든 세션과 이 기기의 쿠키를 지운다
export function logoutAllDevices(): Promise<void> {
  return deleteJson("/api/auth/sessions");
}

// 닉네임을 바꾸고, 서버가 정리해 저장한 사용자 정보를 받는다 (앞뒤 공백은 서버가 뺀다. 빈 글자는 닉네임 지우기)
// 실패: 422 = 50자를 넘음, 401 = 로그인이 끝남
export function changeNickname(nickname: string): Promise<AccountUser> {
  return patchJson<AccountUser>("/api/auth/me", { display_name: nickname });
}

// 탈퇴를 신청한다. 성공하면 서버가 모든 기기를 로그아웃시키고 삭제 예정 시각(ISO 8601)을 돌려준다
// 실패: 403 = 비밀번호가 틀림, 401 = 로그인이 끝남 (비밀번호를 5번 틀린 경우 포함)
export async function requestDeletion(password: string): Promise<string> {
  const { delete_after } = await postJson<{ delete_after: string }>("/api/auth/delete-account", { password });
  return delete_after;
}

// 내 데이터를 JSON 파일로 받는다. 실패: 401 = 로그인이 끝남
export function exportMyData(): Promise<{ blob: Blob; name: string }> {
  return getFile("/api/auth/export", "prometheus-export.json");
}

// 비밀번호를 바꾼다. 성공하면 서버가 다른 기기를 모두 로그아웃시키고, 이 기기는 새 쿠키로 로그인을 유지한다
// 실패: 403 = 현재 비밀번호가 틀림, 422 = 새 비밀번호가 규칙에 맞지 않음, 401 = 로그인이 끝남
export function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  return postJson<void>("/api/auth/password", { current_password: currentPassword, new_password: newPassword });
}
