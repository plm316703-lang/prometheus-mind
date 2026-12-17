from datetime import date
from contextlib import asynccontextmanager  # "열고 → 멈춤 → 닫기" 모양의 함수를 만들어 주는 도구
from pathlib import Path  # 파일 위치를 다루는 도구
from dotenv import load_dotenv  # .env 파일을 읽어 환경 변수(os.environ)에 넣어 주는 도구
from fastapi import FastAPI, HTTPException, Path as ApiPath  # API를 만드는 도구
from prometheus_mind.store import load_records, RecordFileError
from prometheus_mind.learn import due_reviews
from prometheus_mind.cases import load_case, CaseNotFoundError, CaseFileError

ENV_PATH = Path(__file__).parent.parent / ".env"  # 저장소 폴더의 .env 위치 (실행 위치와 관계없이 같은 파일)
DAMAGED_DETAIL = "기록 파일이 손상되어 읽을 수 없습니다. 원본 파일은 바꾸지 않았습니다."
CASE_DAMAGED_DETAIL = "사례 파일을 읽을 수 없습니다."  # 사례 파일이 깨졌을 때 보내는 정해 둔 문구. 경로·내부 오류는 내보내지 않는다 (#44)

# 서버 컴퓨터의 오늘 날짜를 돌려준다
# 변수가 아니라 함수인 이유: 부를 때마다 다시 계산해서 서버를 켠 채 자정이 지나도 맞는 날짜가 나온다
# 테스트는 이 함수를 고정 날짜로 바꿔치기한다 (monkeypatch)
def _today():
    return date.today()

# .env 파일을 읽어 환경 변수에 넣는다. 이미 있는 환경 변수는 덮어쓰지 않는다 (0013)
def load_env(path):
    load_dotenv(path)  # 받은 경로의 .env를 읽는다 (override=True로 바꾸면 테스트가 막는다)


@asynccontextmanager  # 아래 함수를 "열고 → 멈춤 → 닫기" 모양으로 만든다
async def lifespan(app):  # FastAPI가 서버를 켤 때 부르는 함수 (FastAPI 규칙상 async def)
    load_env(ENV_PATH)  # 문 열 때: 저장소 폴더의 .env를 읽어 환경 변수에 넣는다
    yield  # 영업 중: 서버가 꺼질 때까지 여기서 멈춰 있는다
    # 문 닫을 때: 지금은 할 일 없음


app = FastAPI(lifespan=lifespan)  # lifespan을 이 가게의 문 열기·닫기 담당으로 등록한다


@app.get("/api/health")  # GET /api/health 요청이 오면 아래 함수를 부른다
def health():  # 서버가 살아 있는지 확인하는 주소
    return {"status": "ok"}  # 딕셔너리를 돌려주면 FastAPI가 JSON으로 바꿔 준다

@app.get("/api/records")        # GET /api/records 요청이 오면 아래 함수를 부른다
def list_records():     # 테스트가 prometheus_mind.api.list_records라는 이름으로 찾는다
    try:
        return load_records()       #load_records를 그대로 호출한다.
    except RecordFileError:
        raise HTTPException(status_code=500, detail=DAMAGED_DETAIL)

@app.get("/api/reviews/today")   # GET /api/reviews/today 요청이 오면 아래 함수를 부른다
def today_reviews():    # 오늘의 복습(밀린 복습 포함). store.py가 파일을 기다리는 함수라서 async 없이 def (0013)
    try:
        # 기록 전체와 남은 차수를 묶어 [{"record": ..., "days": [...]}]로 돌려준다
        # 지난 설명·피드백 숨기기는 화면(M5)의 일이라 여기서는 그대로 보낸다 (2026-12-16 결정)
        return due_reviews(load_records(), _today())
    except RecordFileError:      # 기록 파일이 손상되어 읽을 수 없을 때 (0014)
        raise HTTPException(status_code=500, detail=DAMAGED_DETAIL)  # list_records와 같은 500, 경로·내용은 내보내지 않는다

@app.get("/api/cases/{case_id}")   # GET /api/cases/review-today처럼 요청이 오면 아래 함수를 부른다. {case_id} 자리의 글자가 case_id로 들어간다
def get_case(case_id : str = ApiPath(pattern=r"^[a-z0-9-]+$")):    # 공개 사례 하나를 돌려준다. load_case가 파일을 기다리는 함수라서 async 없이 def (0013)
    try:
        return load_case(case_id)   # 사례 파일을 읽고 모델 검사까지 통과한 내용을 그대로 돌려준다 (숨기기는 화면 M5의 일)
    except CaseNotFoundError:   # 형식은 맞는데 그 이름의 사례 파일이 없을 때
        raise HTTPException(status_code=404, detail="요청한 사례가 없습니다.")  # 404 = 찾는 것이 없음
    except CaseFileError:   # 파일은 있는데 JSON이 깨졌거나 모델 검사에 실패했을 때
        raise HTTPException(status_code=500, detail=CASE_DAMAGED_DETAIL)  # 500 = 서버 쪽 문제. 정해 둔 문구만 보낸다