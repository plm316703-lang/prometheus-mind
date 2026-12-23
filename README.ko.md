![PROMETHEUS](docs/assets/prometheus.svg)

<p align="center">
  <strong>AI와 함께 풀었던 문제, 며칠 뒤 혼자서도 다시 풀 수 있을까요?</strong><br>
  <a href="README.md">English</a> · 한국어
</p>

**PROMETHEUS는 코딩 학습 프로그램으로 시작합니다.** 장기적으로는 지식과 기술을 보존하고, 앞선 사람이 무엇을 시도했고 어디서 실패했는지 다음 사람이 살펴보며 새로운 방법을 찾을 수 있도록 돕는 것이 목표입니다.

## 첫 단계 · v0.1 개발 중

[첫 번째 파이썬 사례](cases/review-today.json)에서 이런 질문을 만납니다. 어제 놓친 복습도 오늘 목록에 보여 줘야 할까요? 판단한 이유를 자기 말로 설명하고, 막히면 필요한 힌트를 골라 엽니다. 그 기준을 파이썬으로 옮겨 직접 실행해 봅니다. **1·3·7일 뒤에는 AI 없이** 다시 풀어 보며 처음에 도움을 받았던 부분을 이제 혼자 할 수 있는지 확인합니다.

지금은 웹 화면에서 다음을 할 수 있습니다.

- **Python 기초 11단원:** 배우기, 예측, 직접 작성, 가르치기, 설명 수정, 독립 수행의 순서로 배웁니다. 코드는 브라우저 안의 진짜 Python으로 실행됩니다.
- **AI 튜터:** 내 컴퓨터의 AI가 단원 글을 찾아보고 답 대신 질문과 힌트로 돕습니다. AI가 없어도 미리 써 둔 힌트로 학습할 수 있습니다.
- **복습과 성장:** 오늘 복습할 것과, 처음 풀이와 독립 수행이 어떻게 달라졌는지, 어떤 도움을 받았는지를 보여 줍니다.
- **계정:** 이메일 인증으로 가입하고, 학습 기록은 계정별로 나뉩니다. 내 기록을 내려받거나 탈퇴할 수 있습니다.

## 앞으로의 방향

| 단계 | 목표 |
| --- | --- |
| 구현한 기능 | 공개 코딩 사례 1개, Python 기초 11단원, 로컬 AI 튜터, 1·3·7일 복습, 계정별 학습 기록 |
| v0.1의 다음 작업 | 일주일 동안 직접 사용해 보고, 여러 기기에서 쓸 수 있게 서버에 배포합니다. |
| 이후 검토할 기능 | 논문 검색, 두 번째 이후의 사례, 공개하기로 고른 시도와 실패를 나누는 방법을 살펴봅니다. |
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

## 한 줄 실행

[uv](https://docs.astral.sh/uv/)와 [Node.js](https://nodejs.org/) 22가 설치된 컴퓨터(Mac, Linux)에서 저장소 폴더로 이동한 뒤 한 줄만 입력합니다.

평소 실행에는 MySQL이 필요합니다. Docker Desktop을 켜고 `.env`를 만든 뒤(`.env.example` 참고) 먼저 실행합니다. 시연(`--demo`)에는 필요 없습니다.

```bash
docker compose up -d --wait db   # MySQL 켜기
uv run alembic upgrade head      # 표를 최신 모양으로 맞추기
```

```bash
./run.sh          # 로그인한 내 계정에 기록 저장 (MySQL)
./run.sh --demo         # 시연용 가짜 기록으로 실행 (demo_data/ 폴더)
./run.sh --demo-reset   # 시연용 기록을 처음 상태로 되돌리고 실행
```

1. 처음 실행하면 필요한 프로그램을 알아서 설치합니다. 몇 분 걸릴 수 있습니다.
2. **✅ 준비 완료**가 나오면 그 아래 주소 **http://localhost:5173** 을 브라우저에서 엽니다.
3. 다 쓰면 터미널에서 **Ctrl+C**를 누릅니다. API와 화면 서버가 함께 꺼집니다.

- 시연 기록과 시연용 DB는 `demo_data/`에 있고 Git에 올라가지 않습니다. 로그인할 시연 계정은 실행할 때 터미널에 나옵니다.
- `--demo`는 처음 한 번만 `demo/records.json`을 `demo_data/`로 복사하고, 그다음부터는 시연 중에 저장한 기록을 그대로 이어 씁니다. 처음 상태로 되돌리려면 `--demo-reset`을 씁니다. 데모 날짜는 2026-12-24 발표에 맞춰 두었습니다.
- 8000번이나 5173번 포트를 이미 다른 프로그램(예: 다른 창에서 켠 `run.sh`)이 쓰고 있으면, 아무것도 바꾸지 않고 안내 문구와 함께 멈춥니다. 그 창에서 먼저 Ctrl+C로 끄고 다시 실행하세요. `run.sh`는 자기가 켠 서버만 끕니다.
- 다른 폴더를 쓰려면 `PROMETHEUS_DATA_DIR=/원하는/폴더 ./run.sh` 처럼 실행합니다.

[LM Studio](https://lmstudio.ai/)가 설치되어 있으면 `./run.sh`가 AI 튜터에 쓰는 로컬 서버와 모델 두 개(`gemma-4-e4b-it-qat`, `text-embedding-qwen3-embedding-0.6b`)도 함께 켭니다. **Ctrl+C**를 누르면 스크립트가 켠 것만 끕니다. 모델을 자동으로 내려받지는 않으며, LM Studio가 없어도 미리 써 둔 힌트로 학습할 수 있습니다. 자동으로 켜지 않으려면 `.env`에 `PROMETHEUS_LOCAL_AI_START=0`을 적습니다.

### Windows: 더블클릭으로 실행

uv, Node.js, Docker Desktop을 설치하고 Docker Desktop을 켠 뒤, 저장소 폴더에서 파일을 더블클릭합니다. 준비되면 브라우저가 저절로 열립니다.

- `start.cmd`: 내 계정으로 실행 (MySQL. 처음과 업데이트 뒤에는 `uv run alembic upgrade head`가 필요합니다)
- `start-demo.cmd`: 시연용 가짜 기록으로 실행 (`demo_data/`). 처음 상태로 되돌릴지 물어봅니다. 되돌리면 이전 기록은 `demo_data/previous/`로 옮깁니다.
- 끄려면 검은 창에서 Ctrl+C를 누르거나 창을 닫습니다. MySQL은 켜진 채로 둡니다.

### Mac: 더블클릭으로 실행

uv, Node.js, Docker Desktop을 설치하고 Docker Desktop을 켠 뒤, Finder에서 파일을 더블클릭합니다.

- `start.command`: 내 계정으로 실행 (`./run.sh`와 같음)
- `start-demo.command`: 시연용 가짜 기록으로 실행 (`demo_data/`). 되돌릴지 물어보고, 되돌리면 이전 기록을 `demo_data/previous/`에 남깁니다.
- 끄려면 터미널 창에서 Ctrl+C를 누릅니다. MySQL은 켜진 채로 둡니다.

## Codespaces에서 열기

설치가 어려운 컴퓨터(예: 학원 컴퓨터)에서는 브라우저만으로 실행할 수 있습니다. GitHub 계정이 필요합니다.

1. 브라우저에서 이 저장소의 GitHub 페이지를 엽니다.
2. 초록색 **Code** 버튼을 누릅니다.
3. **Codespaces** 탭을 고릅니다.
4. **Create codespace on main** 을 누릅니다. 처음에는 준비에 몇 분 걸립니다.
5. 아래쪽 터미널에 `./run.sh` (시연은 `./run.sh --demo`)를 입력하고 **✅ 준비 완료**가 나올 때까지 기다립니다.
6. 화면이 자동으로 열리지 않으면 아래쪽 **포트(PORTS)** 탭에서 5173번의 지구본 아이콘을 누릅니다.

- Codespaces는 GitHub의 클라우드 컴퓨터라서 무료 사용 시간이 정해져 있습니다. 다 쓰면 Codespaces 목록에서 멈추거나 지웁니다.
- Codespaces에 남긴 기록은 그 클라우드 컴퓨터 안에만 있습니다. 개인 기록은 내 컴퓨터에서 관리하세요.

## 화면 실행

위의 `./run.sh` 대신 직접 켜려면 터미널 두 개가 필요합니다. [Node.js](https://nodejs.org/) 20.19 이상 또는 22.12 이상이 있어야 합니다.

```bash
# 터미널 1: 로컬 API (127.0.0.1:8000)
uv run uvicorn prometheus_mind.api:app --host 127.0.0.1 --port 8000

# 터미널 2: 화면 (http://localhost:5173)
cd web && npm install && npm run dev
```

- 화면의 `/api` 요청은 Vite 개발 서버가 API로 넘겨 줍니다(프록시). 그래서 API에 CORS 설정이 없습니다.
- 이렇게 켜면 `.env`의 MySQL을 씁니다. 시연에는 `./run.sh --demo`를 쓰세요.
- 화면 테스트: `cd web && npm test`, 타입 검사와 빌드: `npm run build`

## 함께하기

학습 사례 제안, 오류 제보, 번역 개선 모두 환영합니다. [기여 안내](CONTRIBUTING.md) · [v0.1 설계](docs/MVP.md) · [결정 기록](docs/decisions/)

코드는 [Apache 2.0](LICENSE), 문서와 학습 자료는 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)으로 공개합니다.
