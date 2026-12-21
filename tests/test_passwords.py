# 비밀번호 해시 테스트 (DB 4단계, AI 작성: Claude)

from prometheus_mind.passwords import hash_password, verify_password, needs_rehash


def test_hash_password_does_not_contain_original():
    hashed = hash_password("my-secret-1")
    assert "my-secret-1" not in hashed
    assert hashed.startswith("$argon2id$")  # Argon2id 방식으로 섞였다는 표시


def test_same_password_gives_different_hashes():
    # 해시마다 무작위 소금(salt)을 섞으므로 같은 비밀번호라도 결과가 다르다
    # → 두 회원이 같은 비밀번호를 써도 DB만 봐서는 알 수 없다
    assert hash_password("same-pw") != hash_password("same-pw")


def test_verify_password_accepts_right_password():
    assert verify_password(hash_password("right-pw"), "right-pw") is True


def test_verify_password_rejects_wrong_password():
    assert verify_password(hash_password("right-pw"), "wrong-pw") is False


def test_verify_password_is_case_sensitive():
    assert verify_password(hash_password("Password1"), "password1") is False


def test_verify_password_with_broken_hash_returns_false():
    # DB 값이 깨졌어도 서버가 500으로 죽지 않고 "로그인 실패"로 처리되게 한다
    assert verify_password("not-a-hash", "anything") is False


def test_fresh_hash_does_not_need_rehash():
    assert needs_rehash(hash_password("pw")) is False


def test_korean_password_works():
    # 한글 비밀번호도 그대로 동작해야 한다 (UTF-8)
    assert verify_password(hash_password("비밀번호123"), "비밀번호123") is True
