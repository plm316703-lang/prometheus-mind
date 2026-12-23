"""인증 메일 전송만 담당한다. 인증번호 판정과 발송 허용 여부는 호출하는 쪽에서 처리한다."""
import re
import smtplib
import ssl
from email.message import EmailMessage

from prometheus_mind.auth_config import AuthConfig


class MailDeliveryError(RuntimeError):
    """SMTP 응답에 포함될 수 있는 주소나 계정 정보를 외부에 전달하지 않는다."""


_PURPOSES = {
    "register": "회원가입",
    "login": "로그인",
    "reset": "비밀번호 재설정",
    "change_email": "이메일 변경",
}


def validate_recipient(recipient):
    # 한 통에는 수신자 한 명만 허용한다. 헤더나 주소 목록을 입력할 수 없다.
    if not re.fullmatch(r'[^@\s,;<>:"()\\\x00-\x1f\x7f]+@[^@\s,;<>:"()\\\x00-\x1f\x7f]+', recipient):
        raise ValueError("수신 이메일 주소를 확인하세요.")


def send_verification_code(config: AuthConfig, recipient: str, purpose: str, code: str) -> None:
    if purpose not in _PURPOSES:
        raise ValueError("지원하지 않는 인증 용도입니다.")
    if not re.fullmatch(r"[0-9]{6}", code):
        raise ValueError("발송할 번호는 숫자 6자리여야 합니다.")
    validate_recipient(recipient)
    label = _PURPOSES[purpose]
    if config.delivery == "terminal" and config.environment == "development":
        print(f"[개발용] {label} 인증번호 {code} (5분 이내 입력)", flush=True)
        return
    if config.delivery != "gmail":
        raise MailDeliveryError("메일 발송 설정을 확인하세요.")

    message = EmailMessage()
    message["From"] = config.gmail_address
    message["To"] = recipient
    message["Subject"] = f"[PROMETHEUS] {label} 인증번호"
    message.set_content(
        f"PROMETHEUS {label} 인증번호는 {code}입니다.\n"
        "5분 이내에 입력해 주세요. 인증번호를 다른 사람에게 알려 주지 마세요.\n"
        "직접 요청하지 않았다면 이 메일을 무시해 주세요."
    )
    _deliver(config, recipient, message)


def send_existing_account_notice(config, recipient):
    validate_recipient(recipient)
    if config.delivery == "terminal" and config.environment == "development":
        print("[개발용] 이미 가입된 이메일 안내", flush=True)
        return
    message = EmailMessage()
    message["From"] = config.gmail_address
    message["To"] = recipient
    message["Subject"] = "[PROMETHEUS] 회원가입 안내"
    message.set_content("이미 가입한 이메일입니다. 본인이 요청하지 않았다면 무시하세요.")
    _deliver(config, recipient, message)


def send_test(config, recipient):
    """메일 설정이 맞는지 운영자가 직접 확인한다 (maintenance test-mail)."""
    validate_recipient(recipient)
    message = EmailMessage()
    message["From"] = config.gmail_address
    message["To"] = recipient
    message["Subject"] = "[PROMETHEUS] 메일 발송 확인"
    message.set_content("PROMETHEUS가 메일을 보낼 수 있는지 확인하는 메일입니다. 이 메일을 받았다면 설정이 맞습니다.")
    _deliver(config, recipient, message)


def _deliver(config, recipient, message):
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10, context=ssl.create_default_context()) as smtp:
            smtp.login(config.gmail_address, config.gmail_app_password)
            smtp.send_message(message, from_addr=config.gmail_address, to_addrs=[recipient])
    except (OSError, UnicodeError):
        # SMTPException도 OSError에 포함된다. 실패해도 터미널 발송으로 전환하지 않는다.
        raise MailDeliveryError("메일을 보내지 못했습니다. 잠시 후 다시 시도하세요.") from None


def send_email_change_notice(config: AuthConfig, recipient: str) -> None:
    """기존 주소에는 새 주소나 인증번호를 노출하지 않는다."""
    validate_recipient(recipient)
    if config.delivery == "terminal" and config.environment == "development":
        print("[개발용] 기존 주소에 이메일 변경 완료 안내", flush=True)
        return
    if config.delivery != "gmail":
        raise MailDeliveryError("메일 발송 설정을 확인하세요.")
    message = EmailMessage()
    message["From"] = config.gmail_address
    message["To"] = recipient
    message["Subject"] = "[PROMETHEUS] 계정 이메일 변경 안내"
    message.set_content(
        "PROMETHEUS 계정의 로그인 이메일이 변경되었습니다.\n"
        "직접 변경하지 않았다면 서비스 운영자에게 문의해 주세요."
    )
    _deliver(config, recipient, message)
