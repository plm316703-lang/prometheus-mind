# ============================================================
# 로그인 유지(세션) 로직 (DB 6단계, AI 작성: Claude, 결정 0019)
#
# 비유: 놀이공원 손목 밴드
#   1) 매표소(로그인)에서 신분 확인이 끝나면, 무작위 번호가 적힌 밴드(토큰)를 손목(쿠키)에 채워 준다
#   2) 놀이기구(API)마다 비밀번호를 다시 묻지 않고, 밴드 번호만 확인한다
#   3) 매표소 장부(user_sessions 표)에는 번호 원문이 아니라 "번호를 간 값"(해시)만 적어 둔다
#      → 장부를 도둑맞아도 그걸로 밴드를 위조할 수 없다
#   4) 나갈 때(로그아웃) 장부에서 그 줄을 지운다. 기한(14일)이 지난 밴드도 무효
#
# 이 파일도 HTTP를 모른다. 쿠키에 넣고 꺼내는 일은 auth_api.py가 한다.
# ============================================================

import hashlib  # SHA-256 해시
import secrets  # 예측할 수 없는 무작위 값 (random 모듈은 예측 가능해서 보안용으로 쓰면 안 된다)
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete
from prometheus_mind.tables import User, UserSession

SESSION_LIFETIME = timedelta(days=14)  # 로그인 유지 기간


# 토큰 원문 → 장부에 적을 해시
# 비밀번호와 달리 Argon2(느린 해시)가 아니라 SHA-256(빠른 해시)을 쓰는 이유:
#   토큰은 사람이 정한 짧은 비밀번호가 아니라 컴퓨터가 만든 32바이트 무작위 값이라, 무작위 대입으로 맞힐 수 없다.
#   그리고 요청마다 확인해야 해서 빨라야 한다.
def _hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _utc_now():
    return datetime.now(timezone.utc)


# MySQL은 시각을 시간대 없이 돌려준다(저장은 UTC로 한다는 약속, tables.py 참고) → 비교 전에 UTC 표시를 붙인다
def _as_utc(moment):
    return moment.replace(tzinfo=timezone.utc) if moment.tzinfo is None else moment


# 로그인 성공 뒤 부른다: 새 밴드를 만들고 장부에 적은 뒤, 토큰 "원문"을 돌려준다 (원문은 이때 한 번만 존재)
def create_session(session, user, now=None):
    now = now or _utc_now()  # now를 받을 수 있게 한 이유: 테스트에서 "14일 뒤"를 흉내 내려고
    token = secrets.token_urlsafe(32)  # 32바이트 무작위 → 쿠키에 넣기 좋은 43글자 문자열
    session.add(UserSession(id=_hash_token(token), user_id=user.id, created_at=now, expires_at=now + SESSION_LIFETIME))
    session.commit()
    return token


# 요청마다 부른다: 쿠키의 토큰으로 사람을 찾는다. 없거나·만료됐거나·정지된 사람이면 None
def user_for_token(session, token, now=None):
    if not token or not isinstance(token, str) or len(token) > 200:  # 터무니없는 값은 DB에 묻지도 않는다
        return None
    now = now or _utc_now()
    row = session.get(UserSession, _hash_token(token))  # get: primary_key로 한 줄 찾기
    if row is None:
        return None
    if _as_utc(row.expires_at) <= now:
        session.delete(row)  # 만료된 밴드는 장부에서 지운다
        session.commit()
        return None
    user = session.get(User, row.user_id)
    if user is None or not user.is_active:
        return None
    return user


# 로그아웃: 그 밴드 한 줄만 지운다. 이미 없어도 오류 없이 끝난다 (두 번 눌러도 안전)
def delete_session(session, token):
    if token and isinstance(token, str):
        session.execute(delete(UserSession).where(UserSession.id == _hash_token(token)))
        session.commit()


# 그 사람의 모든 밴드 지우기: 비밀번호를 바꿨을 때 "다른 기기 전부 로그아웃"에 쓴다 (7단계)
def delete_all_sessions(session, user_id):
    session.execute(delete(UserSession).where(UserSession.user_id == user_id))
    session.commit()
