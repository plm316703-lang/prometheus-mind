"""메일 발송과 시작 설정 검사. 실제 .env나 Gmail을 쓰지 않는다."""
from unittest.mock import patch

import pytest

from prometheus_mind.auth_config import AuthConfigError, load_auth_config
from prometheus_mind.mail import MailDeliveryError, send_verification_code


def gmail_env():
    return {
        "PROMETHEUS_COOKIE_SECURE": "1",
        "PROMETHEUS_VERIFICATION_KEY": "test-only-key",
        "PROMETHEUS_GMAIL_ADDRESS": "sender@example.org",
        "PROMETHEUS_GMAIL_APP_PASSWORD": "dummy-only",
    }


def test_production_defaults():
    config = load_auth_config(gmail_env())
    assert config.environment == "production"
    assert config.policy == "required"
    assert config.limits.ip_enabled
    assert (config.limits.server_day, config.limits.reserved) == (200, 50)
    assert "dummy-only" not in repr(config)
    assert "test-only-key" not in repr(config)


@pytest.mark.parametrize("name,value", [
    ("ENV", "dev"), ("EMAIL_POLICY", "disabled"), ("COOKIE_SECURE", "0"),
    ("VERIFICATION_KEY", "  "), ("MAIL_DELIVERY", "terminal"),
    ("GMAIL_APP_PASSWORD", ""), ("MAIL_RESERVED", "200"), ("MAIL_EMAIL_DAY", "-1"),
])
def test_startup_rejects_invalid_settings(name, value):
    with pytest.raises(AuthConfigError, match=name):
        load_auth_config({**gmail_env(), "PROMETHEUS_" + name: value})


def test_development_terminal(capsys):
    config = load_auth_config({"PROMETHEUS_ENV": "development", "PROMETHEUS_EMAIL_POLICY": "optional"})
    assert not config.limits.ip_enabled
    assert config.policy == "optional"
    with patch("prometheus_mind.mail.smtplib.SMTP_SSL") as smtp:
        send_verification_code(config, "demo@example.org", "login", "012345")
        smtp.assert_not_called()
    assert "012345" in capsys.readouterr().out


def test_gmail_delivery(capsys):
    config = load_auth_config(gmail_env())
    with patch("prometheus_mind.mail.smtplib.SMTP_SSL") as smtp:
        send_verification_code(config, "demo@example.org", "register", "012345")
        assert smtp.call_args.args == ("smtp.gmail.com", 465)
        client = smtp.return_value.__enter__.return_value
        client.login.assert_called_once_with(config.gmail_address, config.gmail_app_password)
        message = client.send_message.call_args.args[0]
        assert message["To"] == "demo@example.org"
        assert "회원가입" in message["Subject"]
        assert "012345" in message.get_content()
        assert "5분" in message.get_content()
    assert not capsys.readouterr().out


def test_gmail_failure_does_not_print_code(capsys):
    with patch("prometheus_mind.mail.smtplib.SMTP_SSL", side_effect=TimeoutError):
        with pytest.raises(MailDeliveryError):
            send_verification_code(load_auth_config(gmail_env()), "demo@example.org", "reset", "012345")
    assert not capsys.readouterr().out


def test_change_notice_goes_to_previous_address_without_code():
    from prometheus_mind.mail import send_email_change_notice
    config = load_auth_config(gmail_env())
    with patch("prometheus_mind.mail.smtplib.SMTP_SSL") as smtp:
        send_email_change_notice(config, "previous@example.org")
        message = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
        assert message["To"] == "previous@example.org"
        assert "변경" in message["Subject"]
        assert "인증번호" not in message.get_content()
