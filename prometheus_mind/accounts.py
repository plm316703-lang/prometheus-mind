# ============================================================
# 회원가입·로그인 로직 (DB 5단계, AI 작성: Claude, 결정 0019)
#
# 이 파일은 HTTP(API)를 모른다. "DB 세션을 받아서 일을 하는 함수"만 있다.
#   6단계의 API는 이 함수들을 부르기만 한다. (learn.py ↔ api.py와 같은 나눔)
#   그래서 브라우저 없이 테스트만으로 로그인 규칙을 확인할 수 있다.
#
# 큰 흐름:
#   회원가입: 이메일 정리·검사 → 비밀번호 검사 → users 한 줄 + auth_identities(password) 한 줄 저장
#   로그인:   잠금 확인 → 이메일로 사람 찾기 → password 열쇠 찾기 → 해시 비교 → 맞으면 User, 아니면 실패 횟수 +1
#   (7단계) 비밀번호 변경, 탈퇴 요청·취소, 유예가 끝난 탈퇴 계정 완전 삭제
# ============================================================

from datetime import datetime, timedelta, timezone
from sqlalchemy import select, delete, update
from sqlalchemy.exc import IntegrityError
from prometheus_mind.tables import AuthChallenge, User, AuthIdentity, UserSession, LoginFailure, LearningRecord, LessonAttempt, EmailSendLog, EmailVerificationCode, EmailVerificationFailure
from prometheus_mind.account_rules import evaluate_account_recovery
from prometheus_mind.passwords import hash_password, verify_password, needs_rehash

PASSWORD_PROVIDER = "password"  # auth_identities.provider 값. 오타를 막으려고 이름을 붙여 둔다
MIN_PASSWORD_LENGTH = 8         # 너무 짧은 비밀번호 막기
MAX_PASSWORD_LENGTH = 128       # 너무 긴 입력으로 해시 계산에 서버 시간을 낭비시키는 공격 막기
MAX_DISPLAY_NAME_LENGTH = 50    # users.display_name 칸 크기와 같다

# 로그인 시도 제한 (7단계): 15분 안에 5번 틀리면 15분 잠금
MAX_FAILURES = 5
FAILURE_WINDOW = timedelta(minutes=15)
LOCK_DURATION = timedelta(minutes=15)

# 탈퇴 유예 기간 (7단계, 0019 3항)
DELETION_GRACE = timedelta(days=7)

# 없는 이메일로 로그인할 때도 "해시 비교 한 번"만큼 시간을 쓰게 하는 가짜 해시 (아래 authenticate 참고)
# 서버가 처음 이 파일을 불러올 때 한 번만 만든다
_DUMMY_HASH = hash_password("prometheus-dummy-password")


# ---- 실패 이유별 예외 (API에서 각각 다른 응답으로 바꾼다, 6단계) ----
class AccountError(Exception):
    """회원가입·로그인 규칙 위반의 부모 예외. except AccountError로 한꺼번에 잡을 수 있다."""

class InvalidEmailError(AccountError):
    """이메일 모양이 아니다."""

class WeakPasswordError(AccountError):
    """비밀번호가 규칙(길이 등)에 맞지 않는다."""

class EmailTakenError(AccountError):
    """이미 가입된 이메일이다."""

class InvalidDisplayNameError(AccountError):
    """이름이 너무 길다."""

class WrongPasswordError(AccountError):
    """비밀번호 변경·탈퇴처럼 이미 로그인한 사람에게 비밀번호를 다시 확인했는데 틀렸다."""

class NoPasswordLoginError(AccountError):
    """비밀번호 열쇠가 없는 계정이다 (구글로만 가입한 경우 등)."""

class LoginLockedError(AccountError):
    """로그인 실패가 너무 많아 잠시 잠겼다. until = 잠금이 풀리는 시각"""
    def __init__(self, until):
        super().__init__("로그인 시도가 너무 많습니다. 잠시 뒤에 다시 시도해 주세요.")
        self.until = until


def _utc_now():
    return datetime.now(timezone.utc)


# MySQL·SQLite는 시각을 시간대 없이 돌려준다(저장은 UTC로 한다는 약속) → 비교 전에 UTC 표시를 붙인다
def as_utc(moment):
    return moment.replace(tzinfo=timezone.utc) if moment.tzinfo is None else moment


# 이메일을 저장·비교하기 좋은 모양으로 정리하고 검사한다
#   "  Min@Example.COM " → "min@example.com"
# 대문자를 소문자로 바꾸는 이유: 같은 사람이 대소문자만 바꿔 두 번 가입하거나, 로그인할 때 못 찾는 일을 막는다
def normalize_email(email):
    if not isinstance(email, str):
        raise InvalidEmailError("이메일은 글자여야 합니다.")
    cleaned = email.strip().lower()
    # 아주 기본적인 모양 검사: @가 하나, 앞뒤에 글자, 뒤쪽에 점, 공백 없음
    # (진짜 존재하는 주소인지는 7단계 이후 이메일 인증에서 확인한다)
    local, at, domain = cleaned.partition("@")  # partition: 첫 @를 기준으로 셋으로 나눈다
    if (
        not at
        or not local
        or "@" in domain
        or "." not in domain
        or domain.startswith(".")
        or domain.endswith(".")
        or any(ch.isspace() for ch in cleaned)
        or len(cleaned) > 254
    ):
        raise InvalidEmailError("올바른 이메일 주소가 아닙니다.")
    return cleaned


# 비밀번호 규칙 검사. 통과하면 아무것도 돌려주지 않고, 어기면 WeakPasswordError
# 규칙을 "길이"만 두는 이유: 대문자·특수문자 강제는 오히려 Password1! 같은 뻔한 비밀번호를 늘린다는 것이
# 최근 권고(NIST SP 800-63B)의 입장이다. 대신 충분히 길게 쓰도록 한다
def check_password_rules(password):
    if not isinstance(password, str):
        raise WeakPasswordError("비밀번호는 글자여야 합니다.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise WeakPasswordError(f"비밀번호는 {MIN_PASSWORD_LENGTH}자 이상이어야 합니다.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise WeakPasswordError(f"비밀번호는 {MAX_PASSWORD_LENGTH}자 이하여야 합니다.")
    if password.strip() == "":
        raise WeakPasswordError("비밀번호가 공백으로만 되어 있습니다.")


def normalize_display_name(display_name: str | None) -> str | None:
    """가입과 수정 모두 앞뒤 공백을 빼고, 빈 이름은 닉네임 없음으로 저장한다."""
    if display_name is None:
        return None
    if not isinstance(display_name, str):
        raise InvalidDisplayNameError("이름은 글자여야 합니다.")
    cleaned = display_name.strip()
    if len(cleaned) > MAX_DISPLAY_NAME_LENGTH:
        raise InvalidDisplayNameError(f"이름은 {MAX_DISPLAY_NAME_LENGTH}자 이하여야 합니다.")
    return cleaned or None


def update_display_name(session, user, display_name: str | None) -> None:
    user.display_name = normalize_display_name(display_name)
    session.commit()


# 회원가입: 성공하면 저장된 User를 돌려준다
# API에서는 자동 로그인 세션까지 저장한 뒤 가입과 임시 권한 사용을 함께 확정한다.
def register_user(session, email, password, display_name=None, *, verified_at=None, commit=True):
    email = normalize_email(email)
    check_password_rules(password)
    display_name = normalize_display_name(display_name)

    # 먼저 찾아보기: 대부분의 중복은 여기서 친절한 오류로 걸린다
    if session.scalar(select(User.id).where(User.email == email)) is not None:
        raise EmailTakenError("이미 가입된 이메일입니다.")

    password_hash = hash_password(password)  # 느린 계산(Argon2)은 DB에 보내기 전에 미리 해 둔다
    try:
        user = User(email=email, display_name=display_name, email_verified_at=verified_at)
        session.add(user)
        session.flush()  # DB에 보내서 user.id를 확정한다 (아직 commit 전). 동시 가입이면 여기서 IntegrityError가 날 수 있다
        session.add(AuthIdentity(
            user_id=user.id,
            provider=PASSWORD_PROVIDER,
            provider_uid=user.id,  # 비밀번호 열쇠의 고유번호는 그 사람의 id (이메일을 바꿔도 열쇠가 그대로 맞도록)
            password_hash=password_hash,
        ))
        if commit:
            session.commit()
        else:
            session.flush()
    except IntegrityError:
        # 위에서 찾아본 직후, 같은 이메일로 다른 요청이 먼저 저장한 경우 (동시 가입)
        # DB의 uq_users_email 규칙이 막아 주므로 같은 오류로 바꿔서 알린다
        session.rollback()  # 이번 요청에서 보낸 것을 모두 취소
        raise EmailTakenError("이미 가입된 이메일입니다.")
    return user


# 그 사람의 비밀번호 열쇠 (없으면 None)
def _password_identity(session, user_id):
    return session.scalar(
        select(AuthIdentity).where(AuthIdentity.user_id == user_id, AuthIdentity.provider == PASSWORD_PROVIDER)
    )


# ---- 로그인 시도 제한 (7단계) ----

# 지금 잠겨 있으면 LoginLockedError
def _check_not_locked(session, email, now):
    row = session.get(LoginFailure, email)
    if row is not None and row.locked_until is not None and as_utc(row.locked_until) > now:
        raise LoginLockedError(as_utc(row.locked_until))


# 실패 한 번 기록. 15분 창이 지났으면 새로 센다. 5번째 실패에서 잠근다
def _record_failure(session, email, now):
    row = session.get(LoginFailure, email)
    if row is None:
        session.add(LoginFailure(email=email, fail_count=1, first_failed_at=now, locked_until=None))
    elif now - as_utc(row.first_failed_at) > FAILURE_WINDOW:
        row.fail_count, row.first_failed_at, row.locked_until = 1, now, None  # 창이 지났으니 처음부터
    else:
        row.fail_count += 1
        if row.fail_count >= MAX_FAILURES:
            row.locked_until = now + LOCK_DURATION
    session.commit()


# 로그인: 이메일·비밀번호가 맞으면 User, 아니면 None. 잠겨 있으면 LoginLockedError
# "없는 이메일"과 "틀린 비밀번호"를 구분해서 돌려주지 않는 이유:
#   구분해서 알려 주면, 남의 이메일이 이 사이트에 가입돼 있는지를 알아낼 수 있다 (0019 2항)
def recovery_status(user, now):
    requested = user.deletion_requested_at
    return evaluate_account_recovery(
        as_utc(requested) if requested is not None else None, now, DELETION_GRACE, user.is_active
    )


# 유예 중이면 비밀번호 확인까지만 허용한다. 복구 확정 전에는 로그인하지 않는다.
def authenticate(session, email, password, now=None, *, commit_success=True):
    now = now or _utc_now()
    try:
        email = normalize_email(email)
    except InvalidEmailError:
        return None
    if not isinstance(password, str) or len(password) > MAX_PASSWORD_LENGTH:
        return None

    # 재설정과 로그인이 겹쳐도 이전 비밀번호로 새 세션이 뒤늦게 생기지 않게 한다.
    user = session.scalar(select(User).where(User.email == email).with_for_update())
    _check_not_locked(session, email, now)  # 잠겨 있으면 비밀번호를 확인하지도 않는다 (맞혀도 소용없게)

    identity = _password_identity(session, user.id) if user is not None else None

    if identity is None or identity.password_hash is None:
        # 사람이 없거나 비밀번호 열쇠가 없을 때(구글로만 가입한 경우 등)도 가짜 해시로 한 번 비교한다
        # 이유: 바로 실패하면 응답이 눈에 띄게 빨라서, 시간만 재 봐도 "가입된 이메일인지" 알 수 있다
        verify_password(_DUMMY_HASH, password)
        _record_failure(session, email, now)  # 없는 이메일도 똑같이 센다 (잠금으로 가입 여부를 알 수 없게)
        return None

    if not verify_password(identity.password_hash, password) or recovery_status(user, now) in ("SUSPENDED", "EXPIRED"):
        _record_failure(session, email, now)
        return None

    # 성공: 실패 기록을 지운다
    session.execute(delete(LoginFailure).where(LoginFailure.email == email))
    # 해시 강도를 올렸을 때를 위한 준비: 원문을 아는 지금, 새 강도로 다시 해시해 저장한다
    if needs_rehash(identity.password_hash):
        identity.password_hash = hash_password(password)
    if commit_success:
        session.commit()
    return user


# ---- 비밀번호 변경 (7단계) ----
# 현재 비밀번호를 다시 확인하는 이유: 잠깐 자리를 비운 사이 남이 내 컴퓨터로 비밀번호를 바꾸는 것을 막는다
# 다른 기기 로그아웃은 API가 auth_sessions.delete_all_sessions()로 한다 (이 파일은 세션을 모른다)
def revoke_challenges(session, user_id):
    # MySQL은 연결된 인증번호도 함께 지우지만 SQLite는 지우지 않는다. 그래서 인증번호를 먼저 직접 지운다 (0025)
    mine = select(AuthChallenge.id).where(AuthChallenge.user_id == user_id)
    session.execute(delete(EmailVerificationCode).where(EmailVerificationCode.challenge_id.in_(mine))
                    .execution_options(synchronize_session=False))
    session.execute(delete(AuthChallenge).where(AuthChallenge.user_id == user_id))


def reset_password(session, user, new_password):
    """이메일 확인을 마친 재설정 요청만 호출한다. 저장은 한 번에 확정한다."""
    check_password_rules(new_password)
    identity = _password_identity(session, user.id)
    if identity is None or identity.password_hash is None:
        raise NoPasswordLoginError("비밀번호로 로그인하는 계정이 아닙니다.")
    identity.password_hash = hash_password(new_password)
    session.execute(delete(LoginFailure).where(LoginFailure.email == user.email))
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    revoke_challenges(session, user.id)
    session.commit()


def change_password(session, user, current_password, new_password):
    identity = _password_identity(session, user.id)
    if identity is None or identity.password_hash is None:
        raise NoPasswordLoginError("비밀번호로 로그인하는 계정이 아닙니다.")
    if not isinstance(current_password, str) or not verify_password(identity.password_hash, current_password):
        raise WrongPasswordError("현재 비밀번호가 맞지 않습니다.")
    check_password_rules(new_password)
    if new_password == current_password:
        raise WeakPasswordError("새 비밀번호가 지금 비밀번호와 같습니다.")
    revoke_challenges(session, user.id)
    identity.password_hash = hash_password(new_password)
    session.commit()


# ---- 회원 탈퇴 (7단계, 0019 3항) ----

# 탈퇴 요청: 비밀번호를 다시 확인하고 요청 시각을 적는다. 완전 삭제 예정 시각을 돌려준다
# 탈퇴 신청과 모든 기기 로그아웃을 같은 트랜잭션에서 처리한다.
def request_deletion(session, user, password, now=None):
    now = now or _utc_now()
    identity = _password_identity(session, user.id)
    if identity is None or identity.password_hash is None:
        raise NoPasswordLoginError("비밀번호로 로그인하는 계정이 아닙니다.")
    if not isinstance(password, str) or not verify_password(identity.password_hash, password):
        raise WrongPasswordError("비밀번호가 맞지 않습니다.")
    # 두 기기가 함께 신청해도 처음 한 번만 기한을 정하고 기존 임시 권한을 지운다.
    result = session.execute(
        update(User).where(User.id == user.id, User.deletion_requested_at.is_(None))
        .values(deletion_requested_at=now)
    )
    if result.rowcount:
        revoke_challenges(session, user.id)
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    session.refresh(user, with_for_update=True)
    deadline = as_utc(user.deletion_requested_at) + DELETION_GRACE
    session.commit()
    return deadline


# 복구를 직접 선택한 시점에 다시 확인한다.
def cancel_deletion(session, user, *, now=None, commit=True):
    if recovery_status(user, now or _utc_now()) != "RECOVERABLE":
        return False
    # 구버전에서 탈퇴 당시 남아 있던 세션도 복구 뒤 다시 사용할 수 없게 한다.
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    user.deletion_requested_at = None
    if commit:
        session.commit()
    return True


# 유예(7일)가 지난 탈퇴 계정을 완전히 지운다. 지운 사람 수를 돌려준다
# 서버를 배포하면 하루 한 번 자동 실행하게 한다. 지금은 손으로: uv run python -m prometheus_mind.maintenance purge
# 열쇠·세션을 먼저 지우고 사람을 지운다: DB의 CASCADE에만 맡기지 않는 이유는, SQLite(테스트)는 기본 설정에서
# 외래 키 규칙을 검사하지 않아 CASCADE가 동작하지 않기 때문 (MySQL·SQLite 모두 같은 결과가 나오게)
# 학습 기록과 단원 시도도 함께 지운다 (0019 3항, 0024 5항)
def purge_deleted_users(session, now=None):
    now = now or _utc_now()
    cutoff = now - DELETION_GRACE
    users = session.scalars(
        # MySQL에서 복구 확정과 삭제가 겹치면 먼저 처리된 결과를 확인한 뒤 진행한다.
        select(User).where(User.deletion_requested_at.is_not(None), User.deletion_requested_at <= cutoff)
        .with_for_update()
    ).all()
    for user in users:
        revoke_challenges(session, user.id)
        session.execute(delete(UserSession).where(UserSession.user_id == user.id))
        session.execute(delete(LearningRecord).where(LearningRecord.user_id == user.id))
        session.execute(delete(LessonAttempt).where(LessonAttempt.user_id == user.id))
        session.execute(delete(AuthIdentity).where(AuthIdentity.user_id == user.id))
        for table in (LoginFailure, EmailSendLog, EmailVerificationFailure, EmailVerificationCode, AuthChallenge):  # 회원 번호 없이 이메일로만 남은 줄 (0025)
            session.execute(delete(table).where(table.email == user.email))
        session.delete(user)
    session.commit()
    return len(users)
