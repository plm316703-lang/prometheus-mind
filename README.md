# PROMETHEUS

> **Intelligence Beyond Boundaries.** — 경계를 넘어서는 지능

AI를 적극 활용하면서도, **AI 없이도 할 수 있게 되었는지**를 증거로 확인하는 학습 도구입니다.

> ⚠️ **현재 상태: v0.1 개발 중인 학습 프로젝트**
> 완성된 서비스가 아닙니다. 개발 과정 자체가 첫 번째 학습 실험입니다.
> 지금은 Python 학습 로직과 테스트까지 있고, 웹 화면은 아직 없습니다.

## 이 프로젝트의 목적

PROMETHEUS는 상업적 이익이 아니라 **공공의 이익**을 위해 만들어집니다.
인간과 AI가 함께 배우고 탐구하며, 그 결과가 인류의 발전에 기여하는 공동체를 지향합니다.
자세한 원칙은 [CHARTER.md](CHARTER.md)에 있습니다.

## 현재 범위

- 사용자: 개발자 본인 1명
- 학습 분야: 코딩 (작은 사례를 판단하고, 그 판단을 직접 코드로 옮기는 방식)
- 화면: React + TypeScript 웹 (개발 예정). 학습 규칙과 저장은 Python
- 저장 방식: 개인 학습 기록은 각자 컴퓨터의 로컬 JSON 파일 (나중에 SQLite).
  공개 학습 사례는 저장소의 `cases/`에 둘 예정

자세한 설계는 [docs/MVP.md](docs/MVP.md), 결정 기록은 [docs/decisions/](docs/decisions/)에 있습니다.

## 설치 방법

```bash
git clone https://github.com/plm316703-lang/prometheus-mind.git   # 1. 코드 받기
cd prometheus-mind
uv sync                     # 2. 환경 만들기 (Python 버전·라이브러리 자동 설치)
cp .env.example .env        # 3. 설정 파일 만들고, 필요한 키만 채우기
```

> 실행 방법은 첫 화면이 완성되면 추가합니다. 지금은 테스트로 동작을 확인할 수 있습니다: `uv run pytest`

## 로드맵

| 단계 | 내용 | 상태 |
|---|---|---|
| 0 | 학습 방법을 Markdown으로 직접 실천 | 완료 |
| 1 (v0.1) | 웹 화면에서 사례 기반 학습, 받은 도움·복습 기록, AI 없이 다시 확인하는 일정 | 진행 중 |
| 2 | LLM 하나 연동 (도움·피드백 생성) | |
| 3 | 논문 검색 API 하나 연동 | |
| 4 | 다른 사람이 각자 자기 컴퓨터에 설치해서 사용 | |
| 5 | 로컬 배포 (로컬 AI 모델 선택지) | |
| 6 | 공유 지식 공동체 | |

## 라이선스

- **코드**: [Apache License 2.0](LICENSE)
- **문서·학습 자료**: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **개인 학습 기록**: 저장소에 포함되지 않으며, 각 사용자가 소유합니다.

기여 방법은 [CONTRIBUTING.md](CONTRIBUTING.md)를 참고하세요.
