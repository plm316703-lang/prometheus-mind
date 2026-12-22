# 나중에 공부할 내용

## 이메일 인증과 임시 권한

- [ ] [verification.py](../../prometheus_mind/verification.py)의 `issue()`에서 왜 `token`과 `token_hash`를 따로 만들까?
  - `issue()`에서 발급한 값이 브라우저 쿠키와 DB에 각각 어떤 형태로 저장되는지 따라가 본다.
  - `find_grant()`가 다음 요청에서 임시 권한을 어떻게 찾는지 자기 말로 설명해 본다.
