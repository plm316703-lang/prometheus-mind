"""가입·로그인·비밀번호 재설정 단계의 임시 권한과 이메일 인증 (0021)."""
import asyncio
import hashlib
import hmac
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass, field

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from prometheus_mind import mail
from prometheus_mind.verification_store import (
    DAY, begin_write, failure_window, lock_code, over_limit, quota_transaction, revoke_old_codes,
)
from prometheus_mind.account_rules import evaluate_verification_code
from prometheus_mind.accounts import as_utc
from prometheus_mind.tables import (
    AuthChallenge, EmailSendLog, EmailVerificationCode, EmailVerificationFailure, User,
)

MAX_ATTEMPTS = 5


@dataclass(frozen=True)
class Delivery:
    token: str = field(repr=False)
    log_id: str | None
    code: str | None = field(repr=False)


class VerificationError(Exception):
    """API 계층에서 응답 문장과 상태 번호를 정한다."""


def now_utc():
    return datetime.now(timezone.utc)


def issue(db, purpose, step, email, user_id=None):
    token = secrets.token_urlsafe(32)
    now = now_utc()
    grant = AuthChallenge(
        token_hash=hashlib.sha256(token.encode()).hexdigest(), purpose=purpose,
        step=step, email=email, user_id=user_id, created_at=now,
        expires_at=now + timedelta(minutes=10),
    )
    db.add(grant)
    db.flush()
    return grant, token


def find_grant(db, token, purpose, step):
    begin_write(db)
    grant = db.scalar(select(AuthChallenge).where(
        AuthChallenge.token_hash == hashlib.sha256(token.encode()).hexdigest(),
        AuthChallenge.purpose == purpose, AuthChallenge.step == step,
        AuthChallenge.revoked_at.is_(None), AuthChallenge.consumed_at.is_(None),
    ).with_for_update())
    if grant and as_utc(grant.expires_at) > now_utc():
        return grant


def login_user(db, grant):
    user = db.get(User, grant.user_id, with_for_update=True)
    if user and user.is_active and not user.deletion_requested_at and not user.email_verified_at:
        return user


def can_reset(user, email):
    # DB의 대소문자·악센트 비교 설정과 무관하게 인증한 주소와 정확히 일치해야 한다.
    return (user is not None and user.email == email
            and user.email_verified_at is not None and user.is_active)


def reset_user(db, grant):
    if not grant or grant.purpose != "reset" or not grant.user_id:
        raise VerificationError("CHALLENGE_EXPIRED")
    user = db.get(User, grant.user_id, with_for_update=True, populate_existing=True)
    if not can_reset(user, grant.email) or as_utc(grant.expires_at) <= now_utc():
        raise VerificationError("CHALLENGE_EXPIRED")
    return user


def digest(config, token, code):
    # 개발 환경에서 키를 생략해도 DB에는 없는 임시 쿠키 원문이 있어야 비교할 수 있다.
    key = (config.verification_key or token).encode()
    return hmac.new(key, f"{token}:{code}".encode(), "sha256").hexdigest()


def deliver(engine, config, log_id, code):
    # SMTP를 기다리는 동안 DB 잠금을 유지하지 않는다. 가입 여부와 관계없이 응답은 동일하다.
    with Session(engine) as db:
        log = db.get(EmailSendLog, log_id)
        if log is None:  # 줄에서 기다리는 사이 계정과 함께 지워졌다
            return
        email, purpose = log.email, log.purpose
    # 여기서는 DB 연결도 쥐지 않는다. 메일 서버가 느려도 다른 사람의 저장을 막지 않는다 (0025)
    try:
        if purpose == "change_notice":
            mail.send_email_change_notice(config, email)
        elif code is None:
            mail.send_existing_account_notice(config, email)
        else:
            mail.send_verification_code(config, email, purpose, code)
        result = {"status": "sent", "sent_at": now_utc()}
    except mail.MailDeliveryError:
        result = {"status": "failed", "error_code": "DELIVERY_FAILED"}
    with Session(engine) as db:
        db.execute(update(EmailSendLog).where(EmailSendLog.id == log_id).values(**result))
        db.commit()


# 메일만 보내는 스레드. 서버가 요청을 처리하는 스레드(40개)를 메일이 모두 차지하지 못하게 따로 둔다 (0025)
_mailers = ThreadPoolExecutor(max_workers=8, thread_name_prefix="mail")


async def deliver_later(*args):
    await asyncio.get_running_loop().run_in_executor(_mailers, deliver, *args)


def send(db, body, token, config, ip, *, user_id=None, session_id=None):
    if body.purpose == "login":
        previous = find_grant(db, token, "login", "send") or find_grant(db, token, "login", "code")
        if not previous or not login_user(db, previous):
            raise VerificationError("CHALLENGE_EXPIRED")
        user_id = previous.user_id
        previous.consumed_at = now_utc()

    now = now_utc()
    failures = failure_window(db, body, now)
    if (failures and failures.locked_until) or over_limit(db, body, ip, config.limits, now):
        raise VerificationError("RATE_LIMITED")

    owner = db.scalar(select(User).where(User.email == body.email))
    if body.purpose == "change_email":
        if not user_id or not session_id:
            raise VerificationError("NOT_AUTHENTICATED")
        allowed = owner is None
    elif body.purpose == "reset":
        allowed = can_reset(owner, body.email)
        user_id = owner.id if allowed else None
    else:
        allowed = owner is None or owner.id == user_id
    notice = not allowed and body.purpose == "register" and owner.email_verified_at is not None
    log = EmailSendLog(email=body.email, purpose=body.purpose, ip_address=ip,
                       delivery_method=config.delivery, created_at=now,
                       status="pending" if allowed or notice else "suppressed")
    db.add(log)
    grant, token = issue(db, body.purpose, "code", body.email, user_id)
    if session_id:
        # 임시 쿠키를 다른 기기로 옮겨도 처음 요청한 로그인 세션에서만 확인할 수 있다.
        grant.token_hash = hashlib.sha256(f"{session_id}:{token}".encode()).hexdigest()
    # 발송 생략 시에도 같은 실패 응답과 제한을 적용한다. 6자리로는 일치할 수 없는 값을 쓴다.
    code = f"{secrets.randbelow(1_000_000):06d}" if allowed else None
    revoke_old_codes(db, body, now, user_id=user_id)
    db.add(EmailVerificationCode(
        challenge_id=grant.id, email=body.email, user_id=user_id, purpose=body.purpose,
        code_hash=digest(config, token, code or "suppressed"), created_at=now,
        expires_at=now + timedelta(minutes=5),
    ))
    delivery = Delivery(token, log.id if allowed or notice else None, code)
    db.commit()
    return delivery


def check(db, body, token, config, *, session_id=None):
    lookup = f"{session_id}:{token}" if session_id else token
    grant = find_grant(db, lookup, body.purpose, "code")
    if not grant or grant.email != body.email:
        raise VerificationError("NEW_VERIFICATION_CODE_REQUIRED")
    now = now_utc()
    failures = failure_window(db, body, now)
    if failures and failures.locked_until:
        raise VerificationError("RATE_LIMITED")
    row = lock_code(db, body, grant)
    if not row:
        raise VerificationError("NEW_VERIFICATION_CODE_REQUIRED")
    expected = digest(config, token, body.code)
    result = evaluate_verification_code(
        hmac.compare_digest(row.code_hash, expected), as_utc(row.expires_at), now_utc(),
        row.failed_attempts, MAX_ATTEMPTS, row.used_at, row.revoked_at,
    )
    if result == "VERIFIED":
        row.used_at = grant.consumed_at = now
        if failures:
            db.delete(failures)
        return grant
    if result in ("INVALID", "LOCKED") and row.failed_attempts < MAX_ATTEMPTS:
        if failures is None:
            failures = EmailVerificationFailure(email=body.email, purpose=body.purpose,
                                                failed_attempts=0, first_failed_at=now)
            db.add(failures)
        row.failed_attempts += 1
        failures.failed_attempts += 1
        failures.last_failed_at = now
        if failures.failed_attempts >= 15:
            failures.locked_until = as_utc(failures.first_failed_at) + DAY
        db.commit()
    if result == "INVALID":
        raise VerificationError("INVALID_VERIFICATION_CODE")
    raise VerificationError("NEW_VERIFICATION_CODE_REQUIRED")


def reserve_send(db, body, token, config, ip):
    with quota_transaction(db) as locked:
        if locked is None:
            raise VerificationError("RATE_LIMITED")
        return send(locked, body, token, config, ip)
