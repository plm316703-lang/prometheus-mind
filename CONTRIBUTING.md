# 기여 안내 (Contributing)

PROMETHEUS에 관심을 가져 주셔서 감사합니다.
코드가 아니어도 괜찮습니다. 버그 제보, 학습 자료 추천, 번역, 문서 개선, 피드백 모두 기여입니다.

## 시작하기 전에

- [CHARTER.md](CHARTER.md)에서 프로젝트의 원칙을 확인해 주세요.
- 처음이라면 `good first issue` 라벨이 붙은 이슈부터 보는 것을 권합니다.

## 라이선스 동의

- 코드 기여는 [Apache License 2.0](LICENSE)으로 배포됩니다.
- 문서·학습 자료 기여는 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)으로 배포됩니다.

## DCO 서명 (Developer Certificate of Origin)

모든 커밋에는 "이 코드를 기여할 권리가 나에게 있다"는 서명 한 줄을 붙입니다.
커밋할 때 `-s` 옵션만 추가하면 됩니다.

```bash
git commit -s -m "학습 기록 저장 기능 추가"
```

커밋 메시지 끝에 아래 줄이 자동으로 붙습니다.

```text
Signed-off-by: 이름 <이메일>
```

서명의 의미는 [developercertificate.org](https://developercertificate.org/)에서 확인할 수 있습니다.

## 절대 커밋하지 말 것

- API 키, 비밀번호 등 비밀 정보 (`.env` 파일)
- 개인 학습 기록 (`my_data/` 폴더)
- 다른 사람의 개인정보

실수로 API 키를 커밋했다면, 파일을 지우는 것만으로는 부족합니다.
**해당 키를 즉시 폐기하고 새로 발급**해 주세요.

## AI 도구 사용

AI 도구로 작성한 코드도 기여할 수 있습니다.
단, 제출하는 코드는 **본인이 설명할 수 있어야** 합니다.
