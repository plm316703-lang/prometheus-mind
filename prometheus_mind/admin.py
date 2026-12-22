# ============================================================
# 좁은 관리자 + 감사 로그 (DB 8단계, AI 작성: Claude, 결정 0019 4항)
#
# 관리자가 할 수 있는 것 (이 파일에 있는 것이 전부다):
#   - 사람 목록 보기 (id·이메일·이름·상태만. 학습 기록·비밀번호 해시는 없음)
#   - 계정 정지 / 정지 해제 (이유 필수)
#   - 감사 로그 보기
# 관리자가 할 수 없는 것: 남의 학습 기록 보기, 남의 비밀번호 바꾸기, 누군가를 관리자로 만들기
#   → 그런 함수를 아예 만들지 않는다. "만들어 놓고 막기"보다 "처음부터 없기"가 안전하다
#
# 관리자 지정·해제는 서버에 직접 접속한 사람만 명령으로 한다:
#   uv run python -m prometheus_mind.maintenance make-admin 이메일 "이유"
#
# 모든 관리자 행동은 감사 로그에 남는다. 감사 로그를 고치거나 지우는 함수도 만들지 않는다.
# ============================================================

from sqlalchemy import select
from prometheus_mind.tables import User, AuditLog
from prometheus_mind.accounts import revoke_challenges
from prometheus_mind.auth_sessions import delete_all_sessions

ROLE_USER = "user"
ROLE_ADMIN = "admin"
MAX_REASON_LENGTH = 500  # audit_logs.reason 칸 크기


class AdminError(Exception):
    """관리자 작업 규칙 위반의 부모 예외."""

class TargetNotFoundError(AdminError):
    """대상 사람이 없다."""

class ForbiddenTargetError(AdminError):
    """그 사람에게는 이 작업을 할 수 없다 (자기 자신, 다른 관리자)."""

class ReasonRequiredError(AdminError):
    """이유가 비었거나 너무 길다."""


def is_admin(user):
    return user is not None and user.role == ROLE_ADMIN


# 이유 검사: 앞뒤 공백을 빼고 1~500자
def _clean_reason(reason):
    if not isinstance(reason, str) or not reason.strip():
        raise ReasonRequiredError("이유를 적어 주세요. 관리자 작업은 이유와 함께 기록됩니다.")
    reason = reason.strip()
    if len(reason) > MAX_REASON_LENGTH:
        raise ReasonRequiredError(f"이유는 {MAX_REASON_LENGTH}자 이하로 적어 주세요.")
    return reason


# 감사 로그 한 줄 추가 (commit은 부른 쪽이 작업과 함께 한 번에 한다 → 작업과 기록이 함께 저장되거나 함께 취소된다)
def _log(session, actor, action, target_user_id, reason, actor_kind="admin"):
    session.add(AuditLog(
        actor_user_id=actor.id if actor is not None else None,
        actor_kind=actor_kind,
        action=action,
        target_user_id=target_user_id,
        reason=reason,
    ))


# 사람 목록 (관리자용). 이 조회 자체도 감사 로그에 남긴다: 누가 언제 회원 명단을 봤는지
def list_users(session, admin):
    _log(session, admin, "user.list", None, "회원 목록 조회")
    session.commit()
    return session.scalars(select(User).order_by(User.created_at)).all()


def _target(session, admin, user_id):
    target = session.get(User, user_id)
    if target is None:
        raise TargetNotFoundError("그런 사람이 없습니다.")
    if target.id == admin.id:
        raise ForbiddenTargetError("자기 자신에게는 할 수 없습니다.")
    if is_admin(target):
        raise ForbiddenTargetError("다른 관리자에게는 할 수 없습니다. 서버 명령으로 관리자를 먼저 해제하세요.")
    return target


# 계정 정지: 로그인 막기(is_active=False) + 모든 기기 로그아웃 + 기록
def suspend_user(session, admin, user_id, reason):
    reason = _clean_reason(reason)
    target = _target(session, admin, user_id)
    target.is_active = False
    revoke_challenges(session, target.id)
    _log(session, admin, "user.suspend", target.id, reason)
    session.commit()  # 정지와 기록이 함께 저장된다
    delete_all_sessions(session, target.id)
    return target


# 정지 해제
def unsuspend_user(session, admin, user_id, reason):
    reason = _clean_reason(reason)
    target = _target(session, admin, user_id)
    target.is_active = True
    _log(session, admin, "user.unsuspend", target.id, reason)
    session.commit()
    return target


# 감사 로그 보기 (최근 것부터). 이 조회는 따로 기록하지 않는다 (기록을 보는 일이 기록을 끝없이 늘리지 않게)
def list_audit_logs(session, limit=100):
    return session.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all()


# ---- 서버 명령 전용 (maintenance.py에서만 부른다. API에는 연결하지 않는다) ----

def set_role_by_cli(session, email, role, reason):
    reason = _clean_reason(reason)
    if role not in (ROLE_USER, ROLE_ADMIN):
        raise AdminError(f"알 수 없는 역할: {role!r}")
    from prometheus_mind.accounts import normalize_email  # 이 함수에서만 쓰므로 여기서 불러온다
    user = session.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None:
        raise TargetNotFoundError("그런 이메일의 사람이 없습니다.")
    user.role = role
    _log(session, None, "role.admin.grant" if role == ROLE_ADMIN else "role.admin.revoke", user.id, reason, actor_kind="cli")
    session.commit()
    return user
