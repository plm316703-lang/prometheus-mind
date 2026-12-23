// 로그인한 사용자 정보의 모양 (GET /api/auth/me, 로그인·가입 응답). 로그인 창과 계정 화면이 함께 쓴다
export interface AccountUser {
  id?: string; // 서버의 고정 계정 ID. 없으면 초안을 복원하지 않는다.
  email: string;
  display_name: string | null;
  deletion_cancelled?: boolean; // 로그인 응답에만 있다. true면 탈퇴 신청이 취소됐다는 뜻
  // 이메일 인증 여부 (결정 0021). 서버가 아직 보내지 않으므로 없을 수 있다
  // 값이 없으면 "모름"이다. 인증된 것으로 다루지 않는다
  email_verified?: boolean;
}
