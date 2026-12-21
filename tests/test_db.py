# DB 연결 테스트 (DB 2단계, AI 작성: Claude)
# 진짜 MySQL 없이 돈다: 주소 조립은 글자만 비교하고, 실제 접속은 메모리 SQLite로 확인한다.
# 그래서 Docker를 켜지 않은 컴퓨터와 GitHub CI에서도 통과해야 한다.

import pytest
from prometheus_mind.db import database_url, make_engine, check_connection, DatabaseConfigError

DB_ENV_NAMES = [  # db.py가 읽는 환경 변수 전부
    "PROMETHEUS_DATABASE_URL", "PROMETHEUS_DB_HOST", "PROMETHEUS_DB_PORT",
    "PROMETHEUS_DB_NAME", "PROMETHEUS_DB_USER", "PROMETHEUS_DB_PASSWORD",
]


@pytest.fixture
def clean_env(monkeypatch):
    # 개발자 컴퓨터에 진짜 DB 환경 변수가 있어도 테스트가 그 값에 끌려가지 않게 모두 지운다
    for name in DB_ENV_NAMES:
        monkeypatch.delenv(name, raising=False)  # raising=False: 원래 없던 변수여도 오류 없이 넘어간다
    return monkeypatch


def test_database_url_builds_mysql_url_from_db_env(clean_env):
    clean_env.setenv("PROMETHEUS_DB_PASSWORD", "pw123")
    url = database_url()
    assert url.drivername == "mysql+pymysql"
    assert (url.host, url.port, url.database, url.username) == ("127.0.0.1", 3307, "prometheus", "prometheus")
    assert url.query["charset"] == "utf8mb4"


def test_database_url_uses_custom_port_and_name(clean_env):
    clean_env.setenv("PROMETHEUS_DB_PASSWORD", "pw123")
    clean_env.setenv("PROMETHEUS_DB_PORT", "3310")
    clean_env.setenv("PROMETHEUS_DB_NAME", "other")
    url = database_url()
    assert (url.port, url.database) == (3310, "other")


def test_database_url_keeps_special_characters_in_password(clean_env):
    # 글자를 이어 붙여 주소를 만들었다면 @와 :에서 주소가 깨진다 → URL.create를 쓰는 이유
    clean_env.setenv("PROMETHEUS_DB_PASSWORD", "p@ss:w/rd")
    url = database_url()
    assert url.password == "p@ss:w/rd"
    assert url.host == "127.0.0.1"  # @ 뒤를 주소로 잘못 읽지 않았다


def test_database_url_without_password_raises_without_leaking(clean_env):
    with pytest.raises(DatabaseConfigError) as error:
        database_url()
    assert "PROMETHEUS_DB_PASSWORD" in str(error.value)  # 무엇을 채워야 하는지 알려 준다


def test_database_url_rejects_non_number_port(clean_env):
    clean_env.setenv("PROMETHEUS_DB_PASSWORD", "pw123")
    clean_env.setenv("PROMETHEUS_DB_PORT", "33o7")  # 숫자 0 대신 영문 o
    with pytest.raises(DatabaseConfigError):
        database_url()


def test_database_url_prefers_full_url(clean_env):
    # 전체 주소가 있으면 비밀번호가 없어도 그 주소를 쓴다 (테스트·배포용)
    clean_env.setenv("PROMETHEUS_DATABASE_URL", "sqlite://")
    assert database_url() == "sqlite://"


def test_rendered_url_hides_password(clean_env):
    # db.py를 직접 실행하면 주소를 화면에 찍는데, 그때 비밀번호가 보이면 안 된다
    clean_env.setenv("PROMETHEUS_DB_PASSWORD", "secret-pw")
    shown = make_engine().url.render_as_string(hide_password=True)
    assert "secret-pw" not in shown


def test_check_connection_with_sqlite_memory():
    # "sqlite://"는 파일 없이 메모리에만 생기는 DB. 실제로 SELECT 1을 보내 본다
    engine = make_engine("sqlite://")
    assert check_connection(engine) is True
