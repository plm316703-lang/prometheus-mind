"""인증 API 테스트에서는 메일을 외부로 보내지 않는다."""
import pytest


@pytest.fixture
def outbox(monkeypatch):
    from prometheus_mind import mail
    from prometheus_mind.api import app
    from prometheus_mind.auth_config import load_auth_config

    config = load_auth_config({"PROMETHEUS_ENV": "development"})
    monkeypatch.setattr(app.state, "auth_config", config, raising=False)
    messages = []
    monkeypatch.setattr(mail, "send_verification_code",
                        lambda config, email, purpose, code: messages.append((email, purpose, code)))
    monkeypatch.setattr(mail, "send_existing_account_notice",
                        lambda config, email: messages.append((email, "notice", None)))
    monkeypatch.setattr(mail, "send_email_change_notice",
                        lambda config, email: messages.append((email, "change_notice", None)))
    return messages


@pytest.fixture
def verified_register(outbox):
    def register(client, body):
        data = {"email": body["email"], "purpose": "register"}
        assert client.post("/api/auth/verification/send", json=data).status_code == 200
        data["code"] = outbox[-1][2]
        assert client.post("/api/auth/verification/verify", json=data).status_code == 200
        return client.post("/api/auth/register", json=body)
    return register


# ---- 계정별 학습 기록 (0024): 임시 SQLite와 로그인한 클라이언트 ----
@pytest.fixture
def account_db(tmp_path):
    from sqlalchemy.orm import Session
    from prometheus_mind.api import app
    from prometheus_mind.db import get_db, make_engine
    from prometheus_mind.tables import Base

    engine = make_engine(f"sqlite:///{tmp_path / 'account.db'}")
    Base.metadata.create_all(engine)

    def connection():
        with Session(engine) as db:
            yield db
    app.dependency_overrides[get_db] = connection
    yield engine
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


@pytest.fixture
def sign_in(account_db):
    """sign_in(client, "이메일")은 새 계정을 만들어 그 클라이언트를 로그인시키고 계정 id를 돌려준다."""
    from sqlalchemy.orm import Session
    from prometheus_mind.auth_api import COOKIE_NAME
    from prometheus_mind.auth_sessions import create_session
    from prometheus_mind.tables import User
    clients = []

    def run(client, email="me@example.com"):
        with Session(account_db) as db:
            user = User(email=email)
            db.add(user)
            db.commit()
            client.cookies.set(COOKIE_NAME, create_session(db, user))
            clients.append(client)
            return user.id
    yield run
    for client in clients:  # 파일 전체가 함께 쓰는 클라이언트에 쿠키가 남지 않게 한다
        client.cookies.clear()
