"""시연 전용 DB를 준비한다 (0024 6항, AI 작성: Claude, 개발자 검토 전).

run.sh --demo와 start.ps1 -Demo가 API를 켜기 전에 부른다: python -m prometheus_mind.demo 시연폴더
표를 만들고 → 시연 계정을 만들고 → 폴더의 records.json을 그 계정에 넣는다. 다시 불러도 이어 쓴다.
아래 비밀번호는 공개된 값이다. 그래서 SQLite 파일이 아닌 DB(실제 계정이 있는 MySQL)에는 실행하지 않는다.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.orm import Session

from prometheus_mind.accounts import register_user
from prometheus_mind.db import database_url, make_engine
from prometheus_mind.import_records import import_folder
from prometheus_mind.tables import User

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "prometheus-demo"


def prepare(folder, url):
    if not str(url).startswith("sqlite:///"):
        raise SystemExit("시연 준비는 SQLite 파일에만 할 수 있습니다.")
    config = Config(str(Path(__file__).parent.parent / "alembic.ini"))
    config.attributes["database_url"] = url
    command.upgrade(config, "head")
    engine = make_engine(url)
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if user is None:  # 메일을 받을 수 없는 주소라서 인증을 마친 상태로 만든다
            user = register_user(db, DEMO_EMAIL, DEMO_PASSWORD, "시연", verified_at=datetime.now(timezone.utc))
        import_folder(db, user.id, folder, apply=True)
    engine.dispose()


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), database_url())
    print(f"🔑 시연 계정: {DEMO_EMAIL} / {DEMO_PASSWORD}")
