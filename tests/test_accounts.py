# 회원가입·로그인 로직 테스트 (DB 5단계, AI 작성: Claude)
# 임시 SQLite에 마이그레이션(0001→0002)을 실제로 적용한 뒤, 그 DB에서 accounts.py 함수를 시험한다.

from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.orm import Session
from prometheus_mind.db import make_engine
from prometheus_mind.tables import User, AuthIdentity
from prometheus_mind import accounts
from prometheus_mind.accounts import (
    register_user, authenticate, normalize_email, update_display_name,
    InvalidEmailError, WeakPasswordError, EmailTakenError, InvalidDisplayNameError, AccountError,
)

ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"
GOOD_PW = "correct-horse-1"


@pytest.fixture
def session(tmp_path):
    # 테스트마다 새 DB 파일 → 마이그레이션 적용 → 그 DB와 대화하는 세션을 빌려준다
    url = f"sqlite:///{tmp_path / 'accounts.db'}"
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = url
    command.upgrade(config, "head")
    with Session(make_engine(url)) as s:
        yield s  # yield: 테스트가 끝날 때까지 빌려줬다가, 끝나면 with가 세션을 닫는다


# ---- 이메일 정리 ----

def test_normalize_email_trims_and_lowercases():
    assert normalize_email("  Min@Example.COM ") == "min@example.com"


@pytest.mark.parametrize("bad", ["", "min", "min@", "@example.com", "min@example", "a@b@c.com", "min @example.com", "min@.com", None])
def test_normalize_email_rejects_bad_shapes(bad):
    # parametrize: 같은 테스트를 값만 바꿔 여러 번 돌린다 (위 목록 9개 → 테스트 9번)
    with pytest.raises(InvalidEmailError):
        normalize_email(bad)


# ---- 회원가입 ----

def test_register_user_saves_user_and_password_identity(session):
    user = register_user(session, "Min@Example.com", GOOD_PW, display_name="민혁")
    assert user.email == "min@example.com"
    assert user.display_name == "민혁"
    identity = session.scalar(select(AuthIdentity).where(AuthIdentity.user_id == user.id))
    assert identity.provider == "password"
    assert identity.provider_uid == user.id
    assert identity.password_hash != GOOD_PW           # 원문이 저장되면 안 된다
    assert identity.password_hash.startswith("$argon2id$")


def test_register_user_same_email_with_different_case_is_taken(session):
    register_user(session, "min@example.com", GOOD_PW)
    with pytest.raises(EmailTakenError):
        register_user(session, "MIN@example.com", GOOD_PW)


def test_register_user_rejects_short_password(session):
    with pytest.raises(WeakPasswordError):
        register_user(session, "a@example.com", "short7!")  # 7자


def test_register_user_rejects_too_long_password(session):
    with pytest.raises(WeakPasswordError):
        register_user(session, "a@example.com", "x" * 129)


def test_register_user_rejects_blank_password(session):
    with pytest.raises(WeakPasswordError):
        register_user(session, "a@example.com", " " * 10)


def test_register_user_rejects_long_display_name(session):
    with pytest.raises(InvalidDisplayNameError):
        register_user(session, "a@example.com", GOOD_PW, display_name="가" * 51)


def test_register_user_blank_display_name_becomes_none(session):
    assert register_user(session, "a@example.com", GOOD_PW, display_name="   ").display_name is None


def test_failed_register_saves_nothing(session):
    with pytest.raises(WeakPasswordError):
        register_user(session, "a@example.com", "short")
    assert session.scalar(select(User)) is None  # 규칙 위반이면 사람 행도 남지 않아야 한다


def test_all_account_errors_share_parent():
    # API에서 except AccountError 하나로 "요청 쪽 잘못"을 모두 잡을 수 있어야 한다
    for error in (InvalidEmailError, WeakPasswordError, EmailTakenError, InvalidDisplayNameError):
        assert issubclass(error, AccountError)


# ---- 로그인 ----

def test_authenticate_with_right_password_returns_user(session):
    user = register_user(session, "min@example.com", GOOD_PW)
    assert authenticate(session, "  MIN@example.com", GOOD_PW).id == user.id  # 대소문자·공백이 달라도 같은 사람


def test_authenticate_with_wrong_password_returns_none(session):
    register_user(session, "min@example.com", GOOD_PW)
    assert authenticate(session, "min@example.com", "wrong-password") is None


def test_authenticate_unknown_email_returns_none_after_dummy_check(session, monkeypatch):
    # 없는 이메일이어도 해시 비교를 한 번 해야 한다 (시간으로 가입 여부를 알아내지 못하게)
    calls = []
    real_verify = accounts.verify_password
    monkeypatch.setattr(accounts, "verify_password", lambda h, p: calls.append(h) or real_verify(h, p))
    assert authenticate(session, "nobody@example.com", GOOD_PW) is None
    assert calls == [accounts._DUMMY_HASH]


def test_authenticate_user_without_password_identity_returns_none(session):
    # 구글로만 가입한 사람(7단계)처럼 비밀번호 열쇠가 없으면 비밀번호 로그인은 실패
    user = User(email="g@example.com")
    session.add(user)
    session.flush()
    session.add(AuthIdentity(user_id=user.id, provider="google", provider_uid="sub-1"))
    session.commit()
    assert authenticate(session, "g@example.com", GOOD_PW) is None


def test_authenticate_inactive_user_returns_none(session):
    user = register_user(session, "min@example.com", GOOD_PW)
    user.is_active = False  # 정지·탈퇴 처리
    session.commit()
    assert authenticate(session, "min@example.com", GOOD_PW) is None


@pytest.mark.parametrize("bad_email", ["not-an-email", "", None])
def test_authenticate_bad_email_shape_returns_none(session, bad_email):
    # 로그인에서는 모양이 이상해도 예외 대신 None (실패 이유를 드러내지 않는다)
    assert authenticate(session, bad_email, GOOD_PW) is None


def test_authenticate_rehashes_old_hash(session, monkeypatch):
    # 해시 강도를 올린 뒤를 흉내 낸다: "이 해시는 다시 만들어야 함"이라고 답하게 바꿔치기
    user = register_user(session, "min@example.com", GOOD_PW)
    identity = session.scalar(select(AuthIdentity).where(AuthIdentity.user_id == user.id))
    old_hash = identity.password_hash
    monkeypatch.setattr(accounts, "needs_rehash", lambda h: h == old_hash)
    assert authenticate(session, "min@example.com", GOOD_PW) is not None
    session.refresh(identity)  # DB에서 다시 읽기
    assert identity.password_hash != old_hash
    assert authenticate(session, "min@example.com", GOOD_PW) is not None  # 새 해시로도 로그인된다


@pytest.mark.parametrize("value, expected", [
    ("  민 혁  ", "민 혁"), ("  " + "가" * 50 + "  ", "가" * 50),
    ("", None), ("  ", None), (None, None),
])
def test_display_name_uses_signup_rules(session, value, expected):
    user = register_user(session, "profile@example.org", GOOD_PW, display_name="기존 이름")
    update_display_name(session, user, value)
    session.refresh(user)
    assert user.display_name == expected


@pytest.mark.parametrize("invalid", ["가" * 51, 123, False])
def test_invalid_display_name_keeps_previous_name(session, invalid):
    user = register_user(session, "profile@example.org", GOOD_PW, display_name="기존 이름")
    with pytest.raises(InvalidDisplayNameError):
        update_display_name(session, user, invalid)
    assert user.display_name == "기존 이름"
