# ============================================================
# Alembic이 명령을 실행할 때마다 가장 먼저 읽는 파일 (DB 3단계, AI 작성: Claude)
# 하는 일: ① 어느 DB에 접속할지 정하고 ② 설계도(tables.py)를 알려 주고 ③ 마이그레이션을 실행한다
# ============================================================

from pathlib import Path
from alembic import context  # 지금 실행 중인 alembic 명령의 정보(설정, 옵션)
from dotenv import load_dotenv
from prometheus_mind.db import database_url, make_engine
from prometheus_mind.tables import Base

config = context.config  # alembic.ini 내용 + 실행할 때 넘긴 값

# 설계도 목록. "alembic revision --autogenerate"가 DB와 이것을 비교해 바뀐 점을 찾아낸다
target_metadata = Base.metadata


# ① 접속 주소 정하기
#   테스트는 config.attributes["database_url"]로 임시 SQLite 주소를 직접 넘긴다 → 진짜 .env를 읽지 않는다 (0013과 같은 원칙)
#   평소(터미널에서 alembic 명령)에는 저장소의 .env를 읽어 db.py의 database_url()로 MySQL 주소를 만든다
def _url():
    given = config.attributes.get("database_url")
    if given:
        return given
    load_dotenv(Path(__file__).parent.parent / ".env")  # 이미 있는 환경 변수는 덮어쓰지 않는다
    return database_url()


# DB에 실제로 접속해서 마이그레이션을 실행한다
def run_migrations_online():
    engine = make_engine(_url())
    with engine.connect() as connection:  # 블록이 끝나면 연결을 자동으로 닫는다
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=connection.dialect.name == "sqlite",  # SQLite는 열 수정이 제한적이라 "표를 새로 만들어 옮기는" 방식이 필요하다
        )
        with context.begin_transaction():  # 마이그레이션 전체를 한 묶음으로: 중간에 실패하면 되돌린다 (MySQL은 표 만들기 일부가 예외)
            context.run_migrations()


# DB에 접속하지 않고 SQL 문장만 화면에 뽑는 모드 (alembic upgrade head --sql). 실제 SQL이 궁금할 때 쓴다
def run_migrations_offline():
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
