# 나중에 공부할 내용: 기기 로그아웃, 비밀번호 5회 제한, 계정 복구

Claude가 작성한 세 기능에서 개발자가 직접 해 볼 내용이다 (0021, 0022 3항).
한 번에 하나씩 한다. 테스트는 돌리기 전에 예상 결과를 먼저 적는다.

## 1. 모든 기기 로그아웃

- [x] [auth_api.py](../../prometheus_mind/auth_api.py)의 `revoke_all()`은 왜 요청에서 회원 번호를 받지 않을까? (2026-12-22)
  - 개발자의 답: 다른 사람 번호를 넣어서 남의 기기를 로그아웃시킬 수 있다. 주석도 직접 썼다.
- [ ] 로그아웃된 휴대폰에 예전 쿠키가 남아 있다. 그 쿠키로 `DELETE /api/auth/sessions`를 보내면 몇 번으로 답할까?
  - `204`, `401`, `404` 중 하나를 고르고 이유를 적는다.
  - 답을 적은 뒤 [test_devices_export.py](../../tests/test_devices_export.py)의 `test_api_logged_out_device_cannot_revoke_all`과 비교한다.
- [ ] 거부 테스트를 하나 직접 쓴다. AI가 쓴 위 테스트는 0022의 검토 증거로 세지 않는다.
  - 상황: 요청 주소 끝에 `?user_id=2`를 붙여 보내면 다른 회원의 기기는 어떻게 될까?

## 2. 비밀번호 5회 제한

- [ ] [auth_sessions.py](../../prometheus_mind/auth_sessions.py)의 `lock_session()`은 왜 비밀번호를 비교하기 **전에** 줄을 잠글까?
  - 요청 두 개가 동시에 "지금 4번 틀림"을 읽으면 어떤 일이 생기는지 순서대로 적어 본다.
- [ ] `record_password_failure()`의 `>=`를 `>`로 바꾸면 몇 번째에 로그아웃될까? 예상을 적고 바꿔 돌려 본 뒤 되돌린다.
- [ ] 횟수를 회원이 아니라 기기마다 세는 이유를 자기 말로 설명한다.
- [ ] 두 함수의 주석을 자기 말로 고치고 거부 테스트를 하나 쓴다.

## 3. 계정 복구 화면

- [ ] [AccountRecovery.tsx](../../web/src/auth/AccountRecovery.tsx)에서 `confirm: true`가 서버로 가는 길을 버튼부터 따라가 본다.
- [ ] Esc로 창을 닫을 때 왜 `confirm: false`조차 보내지 않을까?
- [ ] 처리 중에 `disabled={busy}`가 없다면 버튼을 빠르게 두 번 눌렀을 때 어떤 일이 생길까?
- [ ] 주석을 자기 말로 고치고 거부 테스트를 하나 쓴다.

## 4. 닉네임 수정 API

0022에서는 개발자가 직접 쓰기로 했지만, 2026-12-22 개발자 요청으로 Codex가 쓰고 Claude가 이어받았다.

- [ ] `{}`와 `{"display_name": null}`은 어떻게 다르게 처리될까? 예상을 적고 [test_auth_api.py](../../tests/test_auth_api.py)의 `test_patch_me_`로 시작하는 테스트와 비교한다.
- [ ] `normalize_display_name()`에서 공백을 빼는 일과 길이를 재는 일의 순서를 바꾸면 어떤 입력의 결과가 달라질까?
- [ ] 며칠 뒤 [accounts.py](../../prometheus_mind/accounts.py)의 `normalize_display_name()`을 AI 없이 빈 파일에서 다시 써 본다.
- [ ] 주석을 자기 말로 고치고 거부 테스트를 하나 쓴다.

## 5. 내 데이터 내려받기와 탈퇴 화면

- [ ] [useDataExport.ts](../../web/src/account/useDataExport.ts)는 왜 서버 주소로 바로 이동하지 않고, 받아서 저장할까? 로그인이 끝난 상태에서 눌렀을 때를 비교해 본다.
- [ ] [useWithdrawal.ts](../../web/src/account/useWithdrawal.ts)에서 `setUser(null)`을 탈퇴 요청보다 먼저 부르면, 비밀번호가 틀렸을 때 어떤 일이 생길까?
- [ ] 주석을 자기 말로 고치고 거부 테스트를 하나 쓴다.

## 6. 로그아웃된 이유 보여 주기

- [ ] [AccountProvider.tsx](../../web/src/auth/AccountProvider.tsx)에서 `setUser(null)`과 `endSession(이유)`은 어떻게 다를까? 직접 로그아웃한 경우와 5번 틀린 경우에 각각 무엇이 불리는지 따라가 본다.
