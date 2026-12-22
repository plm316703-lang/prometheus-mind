"""인증번호와 발송 기록을 조회하고 동시 요청의 DB 잠금을 관리한다."""
import logging
from contextlib import contextmanager
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from prometheus_mind.accounts import as_utc
from prometheus_mind.tables import EmailSendLog, EmailVerificationCode, EmailVerificationFailure

DAY = timedelta(days=1)


def begin_write(db):
    # SQLite는 FOR UPDATE를 무시하므로 조회 전에 쓰기 트랜잭션을 시작한다.
    if db.get_bind().dialect.name == "sqlite" and not db.in_transaction():
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")


def failure_window(db, body, now):
    row = db.scalar(select(EmailVerificationFailure).where(
        EmailVerificationFailure.email == body.email,
        EmailVerificationFailure.purpose == body.purpose,
    ).with_for_update())
    if row and as_utc(row.first_failed_at) + DAY <= now:
        db.delete(row)
        db.flush()
        return None
    return row


def over_limit(db, body, ip, limits, now):
    def count(period, *filters):
        return db.scalar(select(func.count()).select_from(EmailSendLog).where(
            EmailSendLog.created_at > now - period, *filters))

    hour = timedelta(hours=1)
    address = EmailSendLog.email == body.email
    if (count(timedelta(seconds=limits.resend_seconds), address)
            or count(hour, address) >= limits.email_hour or count(DAY, address) >= limits.email_day):
        return True
    if limits.ip_enabled:
        source = EmailSendLog.ip_address == ip
        if count(hour, source) >= limits.ip_hour or count(DAY, source) >= limits.ip_day:
            return True
    return server_limit(db, body.purpose, limits, now)


def server_limit(db, purpose, limits, now):
    # 로그인과 재설정에 남겨 둔 몫을 가입이나 이메일 변경으로 소진하지 않는다.
    recent = EmailSendLog.created_at > now - DAY
    total = db.scalar(select(func.count()).select_from(EmailSendLog).where(recent))
    if total + 1 > limits.server_day * 0.8:
        logging.getLogger(__name__).warning("메일 발송 한도의 80%% 초과 (%d건)", total + 1)
    # 변경 번호를 보내기 전에 기존 주소로 보낼 알림 한 통의 여유도 확인한다.
    needed = 2 if purpose == "change_email" else 1
    if total + needed > limits.server_day:
        return True
    if purpose in ("login", "reset"):
        return False
    ordinary = db.scalar(select(func.count()).select_from(EmailSendLog).where(
        recent, EmailSendLog.purpose.not_in(("login", "reset"))))
    return ordinary + needed > limits.server_day - limits.reserved


def revoke_old_codes(db, body, now, *, user_id):
    # 이메일 변경은 새 주소를 고쳐도 같은 계정의 이전 요청을 대체한다.
    target = EmailVerificationCode.email == body.email
    if body.purpose == "change_email":
        target = EmailVerificationCode.user_id == user_id
    db.execute(update(EmailVerificationCode).where(
        target, EmailVerificationCode.purpose == body.purpose,
        EmailVerificationCode.used_at.is_(None), EmailVerificationCode.revoked_at.is_(None),
    ).values(revoked_at=now))


def lock_code(db, body, grant):
    return db.scalar(select(EmailVerificationCode).where(
        EmailVerificationCode.challenge_id == grant.id, EmailVerificationCode.purpose == body.purpose,
        EmailVerificationCode.email == body.email,
    ).with_for_update())


@contextmanager
def quota_transaction(db):
    # MySQL에서 마지막 발송 한 자리를 두 요청이 동시에 쓰지 않도록 한다.
    # 연결 단위 잠금이므로 커밋 뒤에도 같은 연결에서 해제한다.
    engine = db.get_bind()
    if engine.dialect.name != "mysql":
        begin_write(db)
        yield db
        return
    with engine.connect() as connection:
        name = "prometheus_mail_quota"
        if connection.scalar(select(func.get_lock(name, 5))) != 1:
            yield None
            return
        try:
            connection.commit()
            with Session(connection) as locked:
                yield locked
        finally:
            connection.scalar(select(func.release_lock(name)))
