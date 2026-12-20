![PROMETHEUS](docs/assets/prometheus.svg)

<p align="center">
  <strong>AI와 함께 풀었던 문제, 며칠 뒤 혼자서도 다시 풀 수 있을까요?</strong><br>
  <a href="README.md">English</a> · 한국어
</p>

**PROMETHEUS는 코딩 학습 프로그램으로 시작합니다.** 장기적으로는 지식과 기술을 보존하고, 앞선 사람이 무엇을 시도했고 어디서 실패했는지 다음 사람이 살펴보며 새로운 방법을 찾을 수 있도록 돕는 것이 목표입니다.

## 첫 단계 · v0.1 개발 중

[첫 번째 파이썬 사례](cases/review-today.json)에서 이런 질문을 만납니다. 어제 놓친 복습도 오늘 목록에 보여 줘야 할까요? 판단한 이유를 자기 말로 설명하고, 막히면 필요한 힌트를 골라 엽니다. 그 기준을 파이썬으로 옮겨 직접 실행해 봅니다. **1·3·7일 뒤에는 AI 없이** 다시 풀어 보며 처음에 도움을 받았던 부분을 이제 혼자 할 수 있는지 확인합니다.

현재 파이썬 엔진은 어떤 힌트를 열었는지와 풀이 결과를 내 컴퓨터에 기록하고 복습 날짜를 계산합니다. 첫 사례에는 미리 작성한 힌트가 들어 있습니다. 지금은 테스트로 동작을 확인할 수 있고, 로컬 API와 웹 화면은 다음 개발 단계입니다.

## 앞으로의 방향

| 단계 | 목표 |
| --- | --- |
| 구현한 기능 | 첫 공개 코딩 사례, 개인 학습 기록 저장, 복습 일정 계산 |
| v0.1의 다음 작업 | FastAPI 로컬 서버로 파이썬 엔진과 React·TypeScript 화면을 연결하고 일주일 동안 직접 사용해 봅니다. |
| 이후 검토할 기능 | AI 피드백, 논문 검색, 다른 사람도 자기 컴퓨터에 설치해 로컬 AI를 선택할 수 있는 방법을 살펴봅니다. |
| 장기 목표 | 각자가 공개하기로 선택한 시도와 근거, 남은 질문을 모아 다른 사람이 그 과정을 재현하고 탐구를 이어 갈 수 있는 지식 공동체를 만듭니다. |

PROMETHEUS는 공공의 이익을 위한 오픈소스 프로젝트입니다. 개인 학습 기록은 각 사용자가 소유하며 자기 컴퓨터에 보관합니다. [프로젝트 헌장](CHARTER.md)과 [코딩 학습부터 시작하는 이유](docs/decisions/0006-web-ui-and-case-based-learning.md)에서 더 읽을 수 있습니다.

## 테스트 실행

[uv](https://docs.astral.sh/uv/)를 설치한 뒤 다음 명령을 실행합니다. API 키는 필요하지 않습니다.

```bash
git clone https://github.com/plm316703-lang/prometheus-mind.git
cd prometheus-mind
uv sync
uv run pytest
```

## 화면 실행

첫 화면(오늘의 복습 · 기록 목록 · 첫 사례)을 보려면 터미널 두 개가 필요합니다. [Node.js](https://nodejs.org/) 20.19 이상 또는 22.12 이상이 있어야 합니다.

```bash
# 터미널 1: 로컬 API (127.0.0.1:8000)
PROMETHEUS_DATA_DIR=/tmp/prometheus-demo uv run uvicorn prometheus_mind.api:app --host 127.0.0.1 --port 8000

# 터미널 2: 화면 (http://localhost:5173)
cd web && npm install && npm run dev
```

- 화면의 `/api` 요청은 Vite 개발 서버가 API로 넘겨 줍니다(프록시). 그래서 API에 CORS 설정이 없습니다.
- 시연이나 시험에는 `PROMETHEUS_DATA_DIR`로 **데모 전용 폴더**를 지정하세요. 폴더에 `records.json`이 없으면 빈 목록으로 시작합니다. `my_data/`(개인 기록)는 시연에 쓰지 않습니다.
- 화면 테스트: `cd web && npm test`, 타입 검사와 빌드: `npm run build`

## 함께하기

학습 사례 제안, 오류 제보, 번역 개선 모두 환영합니다. [기여 안내](CONTRIBUTING.md) · [v0.1 설계](docs/MVP.md) · [결정 기록](docs/decisions/)

코드는 [Apache 2.0](LICENSE), 문서와 학습 자료는 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)으로 공개합니다.
