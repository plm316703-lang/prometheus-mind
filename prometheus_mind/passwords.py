# ============================================================
# 비밀번호 해시 (DB 4단계, AI 작성: Claude)
#
# 원칙: 비밀번호 "원문"은 어디에도 저장하지 않는다. 해시만 저장한다.
#   해시 = 되돌릴 수 없게 섞은 값. "abc123" → "$argon2id$v=19$m=65536,t=3,p=4$..."
#   로그인할 때는 입력한 비밀번호를 같은 방식으로 섞어 보고, 저장된 해시와 맞는지만 확인한다.
#   그래서 DB가 통째로 유출돼도 원래 비밀번호를 바로 알 수 없다.
#
# 왜 Argon2인가:
#   SHA-256 같은 일반 해시는 "빠르게" 만들어져서, 공격자가 1초에 수십억 개를 시험해 볼 수 있다.
#   Argon2는 일부러 "느리고 메모리를 많이 쓰게" 만들어져서 무작위 대입 공격을 어렵게 한다.
#   또 해시마다 무작위 소금(salt)을 섞어서, 같은 비밀번호라도 해시가 매번 다르게 나온다.
# ============================================================

from threading import BoundedSemaphore

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError, VerificationError

# 섞는 강도(시간·메모리) 설정이 들어 있는 도구. 기본값은 argon2-cffi가 권장하는 값이다
_hasher = PasswordHasher()
# 한 번 계산할 때 메모리를 64MB 쓴다. 여러 명이 한꺼번에 로그인해도 서버 메모리가 모자라지 않게 4개씩만 한다 (0025)
_turns = BoundedSemaphore(4)


# 비밀번호 원문 → 저장할 해시 문자열
def hash_password(password):
    with _turns:
        return _hasher.hash(password)


# 입력한 비밀번호가 저장된 해시와 맞으면 True, 아니면 False
# 해시가 깨졌거나 이상한 모양이어도 오류를 내지 않고 False (로그인 실패로 처리)
def verify_password(stored_hash, password):
    try:
        with _turns:
            return _hasher.verify(stored_hash, password)  # 맞으면 True를 돌려준다
    except VerifyMismatchError:    # 비밀번호가 틀림
        return False
    except InvalidHashError:       # 저장된 값이 Argon2 해시 모양이 아님 (데이터 손상 등)
        return False
    except VerificationError:      # 그 밖의 확인 실패
        return False


# 나중에 섞는 강도를 올렸을 때, 예전 강도로 만든 해시인지 알려 준다
# 로그인에 성공한 순간(원문을 아는 유일한 순간)에 새 강도로 다시 해시해서 바꿔 저장하는 데 쓴다 (5단계)
def needs_rehash(stored_hash):
    return _hasher.check_needs_rehash(stored_hash)
