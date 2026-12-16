from contextlib import asynccontextmanager  # "열고 → 멈춤 → 닫기" 모양의 함수를 만들어 주는 도구
from pathlib import Path  # 파일 위치를 다루는 도구

from dotenv import load_dotenv  # .env 파일을 읽어 환경 변수(os.environ)에 넣어 주는 도구
from fastapi import FastAPI, HTTPException  # API를 만드는 도구
from prometheus_mind.store import load_records, RecordFileError

ENV_PATH = Path(__file__).parent.parent / ".env"  # 저장소 폴더의 .env 위치 (실행 위치와 관계없이 같은 파일)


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
        raise HTTPException(status_code=500, detail="기록 파일이 손상되어 읽을 수 없습니다. 원본 파일은 바꾸지 않았습니다." )
