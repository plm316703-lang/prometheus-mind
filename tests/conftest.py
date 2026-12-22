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
