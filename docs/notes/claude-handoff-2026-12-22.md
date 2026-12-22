# Claude에게 전달할 프롬프트

PROMETHEUS 로그인 강화 작업을 이어서 진행해 줘. 먼저 AGENTS.md와 결정 0015, 0021, 0022를 읽어 줘. 개발자가 학습 중이니 단계마다 진행 결과와 중요한 개념 하나를 한국어로 짧게 설명해 줘.

## 1. 작업 위치와 현재 상태

네 작업 폴더는 `~/Developer/prometheus-mind-claude`, 브랜치는 `feature/account-recovery-screen`이야. 확인 당시 기준 커밋은 `15e0e28`이야. 원본 폴더와 Codex 워크트리는 수정하지 마. **main에는 아직 병합하지 마.**

먼저 `git status -sb`와 `git diff`로 현재 상태를 확인해 줘. 아래 7개 파일이 미커밋 상태였어. 새 파일도 빠뜨리지 말고 보존해 줘.

- 새 파일 2개는 `web/src/auth/AccountRecovery.tsx`와 `AccountRecovery.test.tsx`야.
- 수정 파일 5개는 `web/src/account/` 아래의 `AccountPage.test.tsx`, `accountApi.ts`, `sections/Devices.tsx`, `useDevices.ts`, `useDevices.test.tsx`야.

Codex는 아래 4개를 DCO 서명으로 커밋하고 GitHub의 `origin/feature/email-verification`에 푸시했어. main은 그대로야.

| 커밋 | 완료한 기능 |
|---|---|
| `a368c39` | 가입·로그인 이메일 인증, 단계별 임시 권한, 발송·실패 제한 |
| `85148a6` | 계정 복구 판정과 명시적 복구 API, 로그인 창의 임시 확인창 |
| `45079ed` | 비밀번호 재설정, 해당 계정의 세션·임시 권한 무효화 |
| `93c85a3` | 이메일 변경, 새 주소 인증과 현재 비밀번호 확인, 기존 주소 알림 |

Codex에서 Python 588개, 웹 114개, TypeScript 검사가 통과했어. Claude가 이전에 보고한 웹 137개는 별도 브랜치 결과야. 합산하지 말고 통합 후 다시 검증해 줘. 기본 검사는 SQLite와 모의 메일로 진행했어.

### 로컬 실환경 검증 추가 결과

- 커밋 `93c85a3`에서 임시 Docker MySQL 8.4.13에 Alembic 0007까지 적용했어. 기존 DB는 사용하지 않았어. 저장소의 동시성 테스트 7개가 MySQL에서 통과했어. GitHub Actions 실행 결과와는 별개야.
- 계정 관련 5개 테스트 파일을 임시 사본에서 MySQL로 바꿔 실행했어. 첫 실행은 168개 통과, 4개 실패였어. MySQL의 REPEATABLE READ에 맞춰 다른 요청이 변경한 값을 새 트랜잭션에서 조회하고, 탈퇴 기한은 DB에 저장된 초 단위 시각을 기준으로 비교하니 172개 모두 통과했어. 앱 코드와 저장소 테스트 원본은 수정하지 않았어.
- users.deletion_requested_at은 초 단위라서 실제 요청 시각과 저장 시각 사이에 소수점 이하 차이가 생겨. 경계 검증 시 참고해 줘.
- Gmail SMTP 로그인·발송·수신 검증까지 완료했어. 2026-12-22 17:03:30 한국 시각에 임시 MySQL 8.4.13에서 실제 회원가입 인증번호 발송 API를 호출했어. HTTP 200, 발송 기록 gmail / sent, 오류 없음, 본인 Gmail 받은편지함 도착 1건을 확인했어. 테스트 프로세스에만 Gmail 발송을 적용했고 기존 DB와 실행 설정은 바꾸지 않았어. 인증번호 입력 검증은 실메일로 진행하지 않았고 임시 컨테이너는 종료했어.

## 2. 작업 순서

### 첫 단계 — 변경분 보존과 브랜치 통합

미커밋 변경과 새 파일을 안전하게 백업한 뒤 `git fetch origin`으로 원격 상태를 확인해 줘. `93c85a3`이 포함된 것을 확인하고, 네 작업 브랜치에 Codex 변경을 통합해 줘. 추가 커밋이 있으면 먼저 범위를 확인해 줘. 한쪽 파일 전체를 덮어쓰지 마. 양쪽에서 수정한 파일은 다음 세 개야.

- `web/src/account/AccountMenu.tsx`에서 Claude의 `/account` 링크와 Codex의 `EmailChange` 진입점을 모두 보존해 줘. 이메일 변경은 `email_verified === true`인 경우에만 열고, 로그아웃 폼과 중첩하지 마.
- `web/src/account/AccountMenu.test.tsx`에서 계정 페이지 이동과 가입 시 인증번호 요청 검사를 모두 유지해 줘.
- `web/src/api.ts`에서 Claude의 `deleteJson`, Codex의 `ApiError.code`와 `deleteAfter`, 204 빈 응답 처리를 모두 보존해 줘.

### 두 번째 — 복구 확인 화면 연결

`web/src/auth/LoginDialog.tsx`의 임시 `window.confirm`을 네가 만든 `AccountRecovery`로 교체해 줘. 이 컴포넌트가 이미 POST /api/auth/recovery를 호출하므로 부모에서 중복 요청하지 마.

- 로그인 403 `ACCOUNT_RECOVERY_REQUIRED`일 때 이메일과 유효한 `delete_after`를 전달하고 삭제 예정 시각을 현지 시각으로 보여 줘. 값이 없거나 잘못되면 복구 요청을 막아 줘.
- ‘계정 복구’만 `confirm: true`를 보내. ‘탈퇴 유지’는 `false`를 보내고 204 뒤 로그인하지 않아. 닫기·Esc는 요청 없이 종료해. 처리 중에는 중복 클릭과 닫기를 막아 줘.
- 200이면 사용자 정보를 반영해. 403 `EMAIL_VERIFICATION_REQUIRED`이면 복구는 끝났으므로 이메일 인증만 이어가고, `CHALLENGE_EXPIRED`이면 로그인부터 다시 시작해.
- 기존 `window.confirm` 기반 테스트를 실제 버튼 클릭 방식으로 바꿔 줘. 가입과 재설정에서는 `verified === true`일 때만 비밀번호 입력으로 넘어가는 검사를 유지해 줘.

### 세 번째 — 모든 기기 로그아웃 API

화면의 `logoutAllDevices()`는 이미 DELETE /api/auth/sessions를 호출해. `prometheus_mind/auth_api.py`에 이 경로를 추가해 줘.

- 서버의 `current_user`로 대상 계정을 결정하고 `delete_all_sessions(db, user.id)`를 재사용해. 현재 기기까지 로그아웃하고 로그인 쿠키를 발급 때와 같은 경로 `/`에서 삭제해. 응답은 본문 없는 204야.
- 두 기기에서 같은 계정으로 로그인해 모두 401이 되는지, 다른 계정은 로그인 상태를 유지하는지, 미로그인 요청은 401인지 검사해 줘. 기존 GET /api/auth/sessions와 DELETE /api/auth/sessions/{public_id}도 유지해 줘.

### 네 번째 — 비밀번호 재확인 제한

0007이 네 작업 브랜치에 통합됐는지와 Alembic head를 확인한 뒤 결정 0021에 따라 0008을 진행해 줘. 비밀번호 변경·탈퇴에서 현재 비밀번호를 5회 틀리면 해당 기기만 로그아웃해. 네 번째와 다섯 번째 실패, 다른 기기 유지 여부를 테스트해 줘. 이메일 변경은 현재 비밀번호 오류 시 번호를 소진하고 `WRONG_PASSWORD`를 반환해. 이 흐름에 실패 횟수 제한을 적용할 범위는 개발자와 맞춰 줘.

## 3. 검증과 보고

저장소 루트에서 `uv run python -m pytest tests -q`, web에서 `npm run typecheck`와 `npm test`를 실행해 줘. 마지막으로 `git diff --check`와 `git status -sb`를 확인해 줘. 단계별로 변경 파일, 실제 실패 사례와 수정 결과, 남은 작업을 보고해 줘.

## 닉네임 수정 API 추가 안내

개발자 요청으로 Codex가 닉네임 수정 API와 테스트를 작성했어. 아직 로컬 미커밋 상태라 위의 네 커밋에는 포함되지 않아. 서버 코드는 중복 작성하지 말고 계정 화면을 연결할 때 아래 규칙을 따라 줘.

- PATCH /api/auth/me에 {"display_name":"민혁"}처럼 display_name만 보내. 수정할 계정은 로그인 세션으로 정해. 앞뒤 공백을 제거한 뒤 최대 50자이며 null, 빈 문자열, 공백만 입력한 경우 닉네임을 지워.
- 200이면 GET /api/auth/me와 같은 형태의 사용자 정보로 계정 상태를 갱신해. 401은 로그인 필요, 422는 잘못된 입력이야. 입력값 오류가 나면 화면의 기존 닉네임은 유지해.
- 실제 MySQL 8.4.13에서 닉네임 관련 검사 23개가 통과했어. 통합할 때 auth_api.py와 tests/test_auth_api.py에서 각자 수정한 부분을 보존해 줘.

학습 기록 저장은 건드리지 마. 개인 기록이나 비밀값은 공유하지 마. 개발자 검토 전에는 새 기능 커밋이나 푸시를 하지 마. 첫 보고에는 네 작업 보존 상태와 통합 시 주의할 파일을 알려 주고, 이어서 작업해 줘.
