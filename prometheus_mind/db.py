# ============================================================
# DB 연결 (DB 2단계, AI 작성: Claude)
#
# 큰 흐름:
#   환경 변수(.env) → database_url()이 접속 주소를 만든다
#   → make_engine()이 그 주소로 "엔진"(DB와 통하는 창구)을 만든다
#   → check_connection()이 창구로 SELECT 1을 보내서 대답이 오는지 확인한다
#
# 이번 단계는 "연결만" 한다. 표(users 등)는 3단계 Alembic에서 만든다.
# 기존 JSON 저장(store.py)과 API는 아직 이 파일을 쓰지 않는다.
# ============================================================

import asyncio
import os  # 환경 변수(os.environ)를 읽는 도구
from functools import lru_cache  # 함수 결과를 기억해 두는 도구 (엔진을 한 번만 만들려고)
from weakref import WeakKeyDictionary
from starlette.concurrency import run_in_threadpool
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session  # create_engine: 엔진 만들기 / text: SQL 문장을 그대로 보내기
from sqlalchemy.engine import URL  # 접속 주소를 안전하게 조립하는 도구

DEFAULT_HOST = "127.0.0.1"  # docker-compose.yml이 내 컴퓨터(127.0.0.1)에만 포트를 열어 둔다
DEFAULT_PORT = 3307         # docker-compose.yml의 기본 포트와 같다 (수업용 MySQL 3306과 겹치지 않게)
DEFAULT_NAME = "prometheus"
DEFAULT_USER = "prometheus"


class DatabaseConfigError(Exception):
    """DB 접속 설정이 빠졌거나 잘못됐을 때. 메시지에 비밀번호를 넣지 않는다."""


# 환경 변수를 읽어 DB 접속 주소를 돌려준다
# 우선순위:
#   1) PROMETHEUS_DATABASE_URL이 있으면 그대로 쓴다 (테스트의 SQLite, 나중에 AWS RDS 주소 등)
#   2) 없으면 docker-compose.yml과 같은 PROMETHEUS_DB_* 값으로 MySQL 주소를 조립한다
def database_url():
    full_url = os.environ.get("PROMETHEUS_DATABASE_URL")
    if full_url:  # 빈 문자열("")은 "없음"으로 본다
        return full_url

    password = os.environ.get("PROMETHEUS_DB_PASSWORD")
    if not password:  # 비밀번호 없이 접속을 시도하면 MySQL 오류가 알아보기 어려워서, 여기서 먼저 이유를 알려 준다
        raise DatabaseConfigError(".env에 PROMETHEUS_DB_PASSWORD가 없습니다 (.env.example 참고)")

    port_text = os.environ.get("PROMETHEUS_DB_PORT", str(DEFAULT_PORT))
    if not port_text.isdigit():  # "33o7"처럼 숫자가 아닌 글자가 섞이면 멈춘다
        raise DatabaseConfigError(f"PROMETHEUS_DB_PORT는 숫자여야 합니다: {port_text!r}")

    # 글자를 이어 붙여 "mysql+pymysql://..."를 직접 만들지 않고 URL.create를 쓰는 이유:
    # 비밀번호에 @ : / 같은 글자가 있으면 이어 붙인 주소는 어디까지가 비밀번호인지 헷갈려 깨진다.
    # URL.create는 각 칸을 따로 받아서 알아서 안전하게 바꿔 준다.
    return URL.create(
        drivername="mysql+pymysql",  # "MySQL을, pymysql 드라이버로" 접속한다는 뜻
        username=os.environ.get("PROMETHEUS_DB_USER", DEFAULT_USER),
        password=password,
        host=os.environ.get("PROMETHEUS_DB_HOST", DEFAULT_HOST),
        port=int(port_text),
        database=os.environ.get("PROMETHEUS_DB_NAME", DEFAULT_NAME),
        query={"charset": "utf8mb4"},  # 한글·이모지를 깨지지 않게 주고받는 문자 방식
    )


# 접속 주소로 엔진을 만든다. 엔진은 만들기만 해서는 접속하지 않는다 (처음 쓸 때 접속한다)
def make_engine(url=None):
    if url is None:
        url = database_url()
    # pool_pre_ping=True: 오래 쉬던 연결을 쓰기 전에 "살아 있니?"를 먼저 물어본다
    # (MySQL은 오래 안 쓴 연결을 스스로 끊기 때문에, 이게 없으면 가끔 첫 요청이 실패한다)
    # hide_parameters=True: DB 오류가 로그에 남을 때 학습 기록·이메일 같은 저장 값을 빼고 적는다 (0025)
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


# DB에 SELECT 1을 보내서 1이 돌아오면 True. 접속이 안 되면 SQLAlchemy 오류가 그대로 올라간다
def check_connection(engine):
    with engine.connect() as conn:  # with: 블록이 끝나면 연결을 자동으로 돌려준다 (안 닫는 실수 방지)
        return conn.execute(text("SELECT 1")).scalar() == 1  # scalar(): 결과 표의 첫 칸 값 하나만 꺼낸다


# API 서버가 쓰는 엔진. 처음 부를 때 한 번만 만들고 그 뒤로는 같은 엔진을 돌려준다 (6단계)
# 파일을 불러올 때가 아니라 "처음 쓸 때" 만드는 이유: 서버 시작(lifespan) 때 .env를 읽은 뒤에 주소를 만들어야 해서
@lru_cache(maxsize=1)
def get_engine():
    return make_engine()


# FastAPI 의존성: 요청 하나마다 DB 대화 창구(Session)를 빌려주고, 응답이 끝나면 닫는다 (6단계)
# 테스트는 app.dependency_overrides로 이 함수를 임시 SQLite 창구로 바꿔치기한다
#
# 입구에서 줄을 세우는 이유 (0025, 30명이 한꺼번에 들어오자 서버가 완전히 멈췄던 문제):
#   연결은 최대 15개인데 요청이 더 많으면, 연결을 쥔 요청은 일할 자리(스레드)를 기다리고
#   자리를 차지한 요청은 연결을 기다려서 서로 영원히 양보하지 않는다.
#   그래서 DB를 쓰는 요청을 연결 수보다 적게 들여보낸다. 기다리는 요청은 스레드도 연결도 쥐지 않는다.
DB_REQUESTS = 10  # 연결 15개(SQLAlchemy 기본 5 + 추가 10) 가운데 5개는 메일 발송 같은 뒷일에 남겨 둔다
_gates = WeakKeyDictionary()  # 서버(이벤트 루프)마다 줄 하나


async def get_db():
    loop = asyncio.get_running_loop()
    gate = _gates.setdefault(loop, asyncio.Semaphore(DB_REQUESTS))
    await gate.acquire()
    waiting = [gate]  # 자리를 두 번 돌려주지 않게, 돌려줄 때 꺼낸다

    def leave():
        if waiting:
            waiting.pop().release()
    try:  # 자리를 받은 직후부터 감싼다. 설정 오류로 창구를 못 만들어도 자리는 돌려줘야 한다
        session = Session(get_engine())
        session.info["leave"] = lambda: loop.call_soon_threadsafe(leave)
        try:
            yield session  # yield 앞: 요청 시작 / yield 뒤: 응답이 끝난 다음
        finally:
            await run_in_threadpool(session.close)  # DB를 기다리는 일이라 스레드에서 한다
    finally:
        leave()


# DB를 다 쓴 요청이 응답 전에 자리를 비운다. AI의 답을 기다리는 튜터와 메일을 보내는 요청이 쓴다
def leave_db(session):
    session.close()
    if leave := session.info.pop("leave", None):  # 테스트가 바꿔치기한 창구에는 없다
        leave()


# 터미널에서 직접 확인하는 용도: uv run python -m prometheus_mind.db
# 테스트가 진짜 .env를 읽지 않도록 .env 읽기는 여기(직접 실행할 때)에서만 한다 (0013과 같은 원칙)
if __name__ == "__main__":
    from pathlib import Path
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).parent.parent / ".env")  # 저장소 폴더의 .env
    engine = make_engine()
    print("접속 주소:", engine.url.render_as_string(hide_password=True))  # 비밀번호는 ***로 가려서 보여 준다
    if check_connection(engine):
        # 한 번 접속한 뒤에는 엔진이 DB 종류와 버전을 알고 있다 (예: mysql 8.4.x)
        version = ".".join(str(part) for part in engine.dialect.server_version_info)
        print(f"DB 연결 성공: {engine.dialect.name} {version}")
