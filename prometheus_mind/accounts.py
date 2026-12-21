# ============================================================
# 회원가입·로그인 로직 (DB 5단계, AI 작성: Claude, 결정 0019)
#
# 이 파일은 HTTP(API)를 모른다. "DB 세션을 받아서 일을 하는 함수"만 있다.
#   6단계의 API는 이 함수들을 부르기만 한다. (learn.py ↔ api.py와 같은 나눔)
#   그래서 브라우저 없이 테스트만으로 로그인 규칙을 확인할 수 있다.
#
# 큰 흐름:
#   회원가입: 이메일 정리·검사 → 비밀번호 검사 → users 한 줄 + auth_identities(password) 한 줄 저장
#   로그인:   이메일로 사람 찾기 → 그 사람의 password 열쇠 찾기 → 해시 비교 → 맞으면 User, 아니면 None
# ============================================================

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from prometheus_mind.tables import User, AuthIdentity
from prometheus_mind.passwords import hash_password, verify_password, needs_rehash

PASSWORD_PROVIDER = "password"  # auth_identities.provider 값. 오타를 막으려고 이름을 붙여 둔다
MIN_PASSWORD_LENGTH = 8         # 너무 짧은 비밀번호 막기
MAX_PASSWORD_LENGTH = 128       # 너무 긴 입력으로 해시 계산에 서버 시간을 낭비시키는 공격 막기
MAX_DISPLAY_NAME_LENGTH = 50    # users.display_name 칸 크기와 같다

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


# 회원가입: 성공하면 저장된 User를 돌려준다
# session: DB와 대화하는 창구 (sqlalchemy.orm.Session). 저장 확정(commit)까지 이 함수가 한다
def register_user(session, email, password, display_name=None):
    email = normalize_email(email)
    check_password_rules(password)
    if display_name is not None:
        display_name = display_name.strip() or None  # 공백뿐이면 이름 없음으로
        if display_name and len(display_name) > MAX_DISPLAY_NAME_LENGTH:
            raise InvalidDisplayNameError(f"이름은 {MAX_DISPLAY_NAME_LENGTH}자 이하여야 합니다.")

    # 먼저 찾아보기: 대부분의 중복은 여기서 친절한 오류로 걸린다
    if session.scalar(select(User.id).where(User.email == email)) is not None:
        raise EmailTakenError("이미 가입된 이메일입니다.")

    password_hash = hash_password(password)  # 느린 계산(Argon2)은 DB에 보내기 전에 미리 해 둔다
    try:
        user = User(email=email, display_name=display_name)
        session.add(user)
        session.flush()  # DB에 보내서 user.id를 확정한다 (아직 commit 전). 동시 가입이면 여기서 IntegrityError가 날 수 있다
        session.add(AuthIdentity(
            user_id=user.id,
            provider=PASSWORD_PROVIDER,
            provider_uid=user.id,  # 비밀번호 열쇠의 고유번호는 그 사람의 id (이메일을 바꿔도 열쇠가 그대로 맞도록)
            password_hash=password_hash,
        ))
        session.commit()
    except IntegrityError:
        # 위에서 찾아본 직후, 같은 이메일로 다른 요청이 먼저 저장한 경우 (동시 가입)
        # DB의 uq_users_email 규칙이 막아 주므로 같은 오류로 바꿔서 알린다
        session.rollback()  # 이번 요청에서 보낸 것을 모두 취소
        raise EmailTakenError("이미 가입된 이메일입니다.")
    return user


# 로그인: 이메일·비밀번호가 맞으면 User, 아니면 None
# "없는 이메일"과 "틀린 비밀번호"를 구분해서 돌려주지 않는 이유:
#   구분해서 알려 주면, 남의 이메일이 이 사이트에 가입돼 있는지를 알아낼 수 있다 (0019 2항)
def authenticate(session, email, password):
    try:
        email = normalize_email(email)
    except InvalidEmailError:
        return None
    if not isinstance(password, str) or len(password) > MAX_PASSWORD_LENGTH:
        return None

    user = session.scalar(select(User).where(User.email == email))
    identity = None
    if user is not None:
        identity = session.scalar(
            select(AuthIdentity).where(AuthIdentity.user_id == user.id, AuthIdentity.provider == PASSWORD_PROVIDER)
        )

    if identity is None or identity.password_hash is None:
        # 사람이 없거나 비밀번호 열쇠가 없을 때(구글로만 가입한 경우 등)도 가짜 해시로 한 번 비교한다
        # 이유: 바로 None을 돌려주면 응답이 눈에 띄게 빨라서, 시간만 재 봐도 "가입된 이메일인지" 알 수 있다
        verify_password(_DUMMY_HASH, password)
        return None

    if not verify_password(identity.password_hash, password):
        return None
    if not user.is_active:  # 정지·탈퇴 처리된 계정은 비밀번호가 맞아도 로그인시키지 않는다
        return None

    # 해시 강도를 올렸을 때를 위한 준비: 원문을 아는 지금, 새 강도로 다시 해시해 저장한다
    if needs_rehash(identity.password_hash):
        identity.password_hash = hash_password(password)
        session.commit()
    return user
