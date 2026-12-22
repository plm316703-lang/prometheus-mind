"""이미 인증한 이메일을 변경할 때의 본인 확인과 저장 (0021 순서 7)."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from prometheus_mind import verification
from prometheus_mind.accounts import PASSWORD_PROVIDER, as_utc, revoke_challenges
from prometheus_mind.auth_sessions import record_password_failure
from prometheus_mind.passwords import verify_password
from prometheus_mind.tables import AuthIdentity, EmailSendLog, User, UserSession
from prometheus_mind.verification import VerificationError, now_utc
from prometheus_mind.verification_store import quota_transaction, server_limit


def _account(db, session_id, new_email):
    # 두 요청 사이에 로그아웃, 정지, 탈퇴가 발생할 수 있으므로 매번 검사한다.
    session = db.get(UserSession, session_id, with_for_update=True) if session_id else None
    if not session or as_utc(session.expires_at) <= now_utc():
        raise VerificationError("NOT_AUTHENTICATED")
    user = db.get(User, session.user_id, with_for_update=True)
    if not user or not user.is_active or user.deletion_requested_at:
        raise VerificationError("NOT_AUTHENTICATED")
    if not user.email_verified_at:
        raise VerificationError("EMAIL_VERIFICATION_REQUIRED")
    if user.email == new_email:
        raise VerificationError("SAME_EMAIL")
    return user, session  # 잠근 기기 줄도 함께 돌려준다 (비밀번호 실패 횟수를 이 줄에 적는다)


def request_change(db, body, session_id, config, ip):
    with quota_transaction(db) as locked:
        if locked is None:
            raise VerificationError("RATE_LIMITED")
        user, _ = _account(locked, session_id, body.email)
        return verification.send(locked, body, None, config, ip, user_id=user.id, session_id=session_id)


def confirm_change(db, body, session_id, token, config, ip):
    with quota_transaction(db) as locked:
        if locked is None:
            raise VerificationError("RATE_LIMITED")
        user, device = _account(locked, session_id, body.email)
        grant = verification.check(locked, body, token, config, session_id=session_id)
        if grant.user_id != user.id:
            raise VerificationError("CHALLENGE_EXPIRED")
        identity = locked.scalar(select(AuthIdentity).where(
            AuthIdentity.user_id == user.id, AuthIdentity.provider == PASSWORD_PROVIDER,
        ).with_for_update())
        if not identity or not identity.password_hash or not verify_password(identity.password_hash, body.current_password):
            # 번호 사용 처리와 실패 횟수를 한 번에 저장한다. 맞힌 번호 하나로 비밀번호를 계속 시도할 수 없고,
            # 비밀번호 변경·탈퇴와 같은 횟수로 세어 다섯 번째면 이 기기만 로그아웃한다 (0021 4항).
            ended = record_password_failure(locked, device)
            raise VerificationError("PASSWORD_ATTEMPTS_EXCEEDED" if ended else "CHANGE_PASSWORD_MISMATCH")

        now = now_utc()
        if server_limit(locked, "change_notice", config.limits, now):
            raise VerificationError("RATE_LIMITED")
        notice = EmailSendLog(email=user.email, purpose="change_notice", ip_address=ip,
                              delivery_method=config.delivery, status="pending", created_at=now)
        locked.add(notice)
        user.email = body.email
        user.email_verified_at = now
        # 비밀번호를 맞혀 본인임을 확인했으므로 이 기기의 실패 횟수를 0으로 되돌린다.
        # 아래에서 저장에 실패하면 이메일 변경과 함께 취소된다.
        device.password_failures = 0
        try:
            # 새 주소 선점 여부는 DB의 고유 제약이 마지막으로 확인한다.
            locked.flush()
            notice_id = notice.id
            revoke_challenges(locked, user.id)
            locked.commit()
        except IntegrityError as exc:
            locked.rollback()
            raise VerificationError("CHALLENGE_EXPIRED") from exc
        return notice_id
