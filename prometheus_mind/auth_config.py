"""이메일 인증 설정 (0021). 서버를 시작할 때 한 번 읽는다."""
import os
from collections.abc import Mapping
from dataclasses import dataclass, field


class AuthConfigError(ValueError):
    """실제 입력값이나 비밀 키를 오류에 넣지 않는다."""


@dataclass(frozen=True)
class MailLimits:
    resend_seconds: int
    email_hour: int
    email_day: int
    ip_hour: int
    ip_day: int
    server_day: int
    reserved: int
    ip_enabled: bool


@dataclass(frozen=True)
class AuthConfig:
    environment: str
    policy: str
    delivery: str
    limits: MailLimits
    verification_key: str = field(repr=False)
    gmail_address: str = field(repr=False)
    gmail_app_password: str = field(repr=False)


def load_auth_config(env: Mapping[str, str] | None = None) -> AuthConfig:
    source = os.environ if env is None else env

    def read(name, default=""):
        return source.get("PROMETHEUS_" + name, "").strip() or default

    def choice(name, default, options):
        value = read(name, default)
        if value not in options:
            raise AuthConfigError(f".env의 PROMETHEUS_{name}에 다음 중 하나를 지정하세요: {', '.join(options)}")
        return value

    def limit(name, default):
        value = read("MAIL_" + name, str(default))
        if not value.isdecimal() or len(value) > 9 or int(value) < 1:
            raise AuthConfigError(f".env의 PROMETHEUS_MAIL_{name}에 양의 정수를 지정하세요.")
        return int(value)

    environment = choice("ENV", "production", ("development", "production"))
    production = environment == "production"
    policy = choice("EMAIL_POLICY", "required", ("required", "optional"))
    delivery = choice("MAIL_DELIVERY", "gmail" if production else "terminal", ("gmail", "terminal"))
    key = read("VERIFICATION_KEY")
    address = read("GMAIL_ADDRESS")
    password = read("GMAIL_APP_PASSWORD").replace(" ", "")

    if production:
        if delivery == "terminal":
            raise AuthConfigError("운영 환경에서는 .env에 PROMETHEUS_MAIL_DELIVERY=gmail을 지정하세요.")
        if source.get("PROMETHEUS_COOKIE_SECURE") != "1":
            raise AuthConfigError("운영 환경에서는 .env에 PROMETHEUS_COOKIE_SECURE=1을 지정하세요.")
        if not key:
            raise AuthConfigError(".env에 PROMETHEUS_VERIFICATION_KEY를 지정하세요.")
    if delivery == "gmail" and not (address and password):
        raise AuthConfigError(".env에 PROMETHEUS_GMAIL_ADDRESS와 PROMETHEUS_GMAIL_APP_PASSWORD를 지정하세요.")

    limits = MailLimits(
        resend_seconds=limit("RESEND_SECONDS", 60),
        email_hour=limit("EMAIL_HOUR", 5),
        email_day=limit("EMAIL_DAY", 15),
        ip_hour=limit("IP_HOUR", 30),
        ip_day=limit("IP_DAY", 100),
        server_day=limit("SERVER_DAY", 200),
        reserved=limit("RESERVED", 50),
        ip_enabled=production,
    )
    if limits.reserved >= limits.server_day:
        raise AuthConfigError(".env의 PROMETHEUS_MAIL_RESERVED는 PROMETHEUS_MAIL_SERVER_DAY보다 작아야 합니다.")
    return AuthConfig(environment, policy, delivery, limits, key, address, password)
