# 마이그레이션 테스트 (DB 3단계, AI 작성: Claude)
# 진짜 MySQL 대신 임시 폴더(tmp_path)의 SQLite 파일에 마이그레이션을 실제로 적용해 본다.
# 진짜 .env는 읽지 않는다: 주소를 config.attributes로 직접 넘긴다 (alembic/env.py 참고)

from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from prometheus_mind.db import make_engine
from prometheus_mind.tables import Base, User

ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"  # 실행 위치와 관계없이 저장소의 설정 파일


@pytest.fixture
def db(tmp_path):
    # 테스트마다 새 SQLite 파일 주소와, 그 주소를 쓰는 alembic 설정을 만든다
    url = f"sqlite:///{tmp_path / 'test.db'}"
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = url
    return url, config


def test_upgrade_head_creates_users_table(db):
    url, config = db
    command.upgrade(config, "head")  # 터미널의 "alembic upgrade head"와 같다
    columns = {c["name"] for c in inspect(make_engine(url)).get_columns("users")}
    assert columns == {"id", "email", "password_hash", "created_at"}


def test_downgrade_base_removes_users_table(db):
    url, config = db
    command.upgrade(config, "head")
    command.downgrade(config, "base")  # 맨 처음(표 없음)으로 되돌리기
    assert "users" not in inspect(make_engine(url)).get_table_names()


def test_tables_py_matches_migrations(db):
    # 설계도(tables.py)를 고치고 마이그레이션을 안 만들면(또는 그 반대) 여기서 걸린다
    url, config = db
    command.upgrade(config, "head")
    with make_engine(url).connect() as conn:
        differences = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert differences == []


def test_same_email_twice_is_rejected(db):
    # unique 규칙이 진짜 DB에서 동작하는지: 같은 이메일 두 번째 저장은 DB가 거부해야 한다
    url, config = db
    command.upgrade(config, "head")
    engine = make_engine(url)
    with Session(engine) as session:
        session.add(User(email="min@example.com", password_hash="x"))
        session.commit()
    with Session(engine) as session:
        session.add(User(email="min@example.com", password_hash="y"))
        with pytest.raises(IntegrityError):  # IntegrityError: DB 규칙(unique 등)을 어겼을 때 나는 오류
            session.commit()


def test_new_user_gets_id_and_created_at(db):
    # id·created_at은 저장할 때 서버(코드)가 채운다. 사람이 넣지 않아도 비어 있으면 안 된다
    url, config = db
    command.upgrade(config, "head")
    with Session(make_engine(url)) as session:
        user = User(email="a@example.com", password_hash="x")
        session.add(user)
        session.commit()
        assert len(user.id) == 36
        assert user.created_at is not None


def test_user_repr_hides_password_hash():
    shown = repr(User(id="1", email="a@example.com", password_hash="secret-hash"))
    assert "secret-hash" not in shown


def test_alembic_ini_is_ascii_only():
    # Alembic은 alembic.ini를 컴퓨터 기본 글자 방식으로 읽는다. 한국어 Windows(cp949)에서
    # UTF-8 한글이 있으면 깨진다. Linux CI는 UTF-8이라 그냥 두면 이 실수를 못 잡으므로 직접 검사한다
    text = ALEMBIC_INI.read_bytes()
    assert text.isascii(), "alembic.ini에는 영어·숫자·기호만 쓴다 (설명은 alembic/env.py에)"
