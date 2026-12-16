# 0013. 로컬 API는 FastAPI로 만든다

2026-12-14 개발자가 Claude와 후보(FastAPI, Flask, Django, 표준 http.server)를 비교한 뒤 FastAPI로 확정했다. Codex 검토(오류 구분, 엄격한 자료형, 실행 주소)를 반영했다.
관련 결정은 0006(FastAPI는 후보였다), 0010, 0011, 0012이다.

## 결정

- 로컬 API는 FastAPI로 만들고 uvicorn으로 실행한다.
- 화면에서 들어오는 값과 공개 사례 파일(`cases/`)의 형식은 Pydantic 모델로 검사한다. 엔진(`learn.py`, `store.py`) 안의 데이터는 딕셔너리 그대로 둔다.
- `.env`는 앱이 시작할 때 `python-dotenv`의 `load_dotenv()`로 한 번 읽는다. 이미 설정된 환경 변수가 우선한다.
  `store.py`는 지금처럼 `os.environ`을 읽으므로 바꾸지 않는다.
- React(Vite) 개발 서버는 `/api` 요청을 Vite proxy로 FastAPI에 넘긴다. FastAPI에는 CORS 설정을 두지 않는다.
- TypeScript 타입은 처음 한두 개를 손으로 쓰고, 화면이 늘어나면 `openapi.json`에서 자동 생성한다. 생성 도구는 그때 정한다.

## 이유

- 0010과 0012에서 외부 입력 검사를 Pydantic으로 미뤘다. FastAPI는 Pydantic을 기본으로 쓴다.
- `/docs` 시험 화면이 자동으로 생겨서, React 없이도 API를 확인할 수 있다.
- Flask는 Pydantic을 직접 연결해야 한다. Django는 DB, 로그인, 관리자 화면까지 들어 있어 v0.1에 비해 크다.
  표준 `http.server`는 주소 나누기, 검사, 오류 처리를 모두 직접 만들어야 한다.
- `load_dotenv()`는 값을 `os.environ`에 넣으므로 `store.default_path()`를 그대로 쓸 수 있다.
- 손으로 타입을 먼저 써 봐야 자동 생성된 코드를 읽을 수 있다.

## 지켜야 할 제약

- 엔드포인트는 `async def`가 아니라 `def`로 쓴다. `store.py` 함수는 파일을 기다리는 블로킹 함수다.
- 워커는 1개로 실행한다. 0011의 잠금은 한 프로세스 안에서만 동작한다.
- 기록 전체를 바꾸는 API를 만들지 않는다. "복습 결과 추가", "도움 열기"처럼 동작 단위로 만든다.
  `update_record`는 수정 번호만 맞으면 기록 전체를 바꿀 수 있어서, 화면이 복습 이력을 지우거나 바꿀 수 있다.
- 화면은 읽었던 `revision`을 그대로 제출한다. 409는 원인에 따라 다르게 처리한다.
  - `RecordConflictError`: 최신 기록을 다시 읽고 바뀐 내용을 보여 준다.
  - `DuplicateRecordError`: 중복 사실을 알리고 그 작업을 멈춘다. 다시 읽어도 해결되지 않는다.
  화면이 두 원인을 구분할 수 있게 409 응답 본문에 원인을 담는다. 형식은 첫 엔드포인트를 만들 때 정한다.
- 첫 학습을 저장할 때 `exercise.result`가 있는지 API에서 확인한다. `save_record`는 과제 없이도 저장한다.
- API는 `127.0.0.1`에서만 실행한다. 로그인이 없으므로 외부 네트워크 공개는 범위에서 제외한다.
- `revision`과 복습 차수 `day`는 Pydantic의 엄격한 검사(`strict=True`)를 쓴다.
  문자열, 실수, 불리언을 정수로 바꿔 주지 않는다. `store.py`와 `learn.py`의 자료형 검사가 그대로 의미를 갖게 하기 위해서다.
- 오류 응답

  | 오류 | 응답 |
  |---|---|
  | 요청한 기록이 없음 (API가 먼저 찾아서 판단) | 404 |
  | `RecordConflictError` | 409 |
  | 중복 ID (`DuplicateRecordError`) | 409 |
  | 기록 파일 손상 (`RecordFileError`, 0014) | 500 |
  | 그 밖의 `ValueError` (학습 규칙 위반) | 400 |
  | Pydantic 검사 실패 | 422 (FastAPI 기본) |

  중복 ID는 `store.py`에 `ValueError`의 자식인 `DuplicateRecordError`를 추가해 구분한다.
  새 기록 저장(`save_record`)과 기존 기록 갱신(`update_record`) 모두 이 오류를 쓴다.
  `RecordConflictError`, `DuplicateRecordError`는 `ValueError`의 자식이므로 `ValueError`보다 먼저 잡는다.
  2026-12-15 보완(0014): 파일 손상은 `store.py`가 `RecordFileError`로 알린다. 이 오류는 `ValueError`의 자식이 아니므로
  잡는 순서와 관계없이 400(사용자 입력 오류)으로 빠지지 않는다. 처음 표의 `json.JSONDecodeError`만으로는
  `UnicodeDecodeError`(400으로 빠짐)와 최상위가 목록이 아닌 파일(200으로 빠짐)을 놓쳤다.

## 이번에 하지 않는 것

로그인, 배포, 학원과 집 사이 기록 동기화(0006 열린 질문), TypeScript 자동 생성 도구 선택.