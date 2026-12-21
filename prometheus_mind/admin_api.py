# ============================================================
# 관리자 API (DB 8단계, AI 작성: Claude, 결정 0019 4항)
#
# 주소 (모두 /api/admin 아래, 관리자만):
#   GET  /users                    사람 목록 (조회도 감사 로그에 남음)
#   POST /users/{id}/suspend       계정 정지 (이유 필수)   → 200
#   POST /users/{id}/unsuspend     정지 해제 (이유 필수)   → 200
#   GET  /audit-logs               감사 로그 (최근 100개)
#
# 로그인 안 했으면 401, 로그인했지만 관리자가 아니면 403
# 관리자를 만드는 주소는 일부러 없다 (서버 명령으로만: maintenance.py make-admin)
# ============================================================

from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Path as ApiPath
from pydantic import BaseModel, ConfigDict
from prometheus_mind.db import get_db
from prometheus_mind.auth_api import current_user
from prometheus_mind import admin

router = APIRouter(prefix="/api/admin")

USER_ID_PATTERN = r"^[0-9a-f-]{36}$"  # UUID 모양만 받는다


class ReasonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    reason: str


class AdminUserOut(BaseModel):  # 관리자가 보는 사람 정보. 학습 기록·해시는 없다 (0019 4항)
    id: str
    email: str
    display_name: Optional[str]
    role: str
    is_active: bool
    created_at: datetime
    deletion_requested_at: Optional[datetime]


class AuditLogOut(BaseModel):
    id: str
    created_at: datetime
    actor_user_id: Optional[str]
    actor_kind: str
    action: str
    target_user_id: Optional[str]
    reason: str


def _utc(moment):  # DB에서 읽은 시각에 UTC 표시 붙이기
    if moment is None:
        return None
    return moment.replace(tzinfo=timezone.utc) if moment.tzinfo is None else moment


def _user_out(u):
    return AdminUserOut(id=u.id, email=u.email, display_name=u.display_name, role=u.role, is_active=u.is_active,
                        created_at=_utc(u.created_at), deletion_requested_at=_utc(u.deletion_requested_at))


# 관리자만 통과시키는 의존성: current_user(로그인 확인, 401) 다음에 역할을 확인한다(403)
def current_admin(user=Depends(current_user)):
    if not admin.is_admin(user):
        raise HTTPException(status_code=403, detail="관리자만 할 수 있습니다.")
    return user


# 관리자 규칙 예외 → HTTP 응답 번호
def _raise_http(error):
    if isinstance(error, admin.TargetNotFoundError):
        raise HTTPException(status_code=404, detail=str(error))
    if isinstance(error, admin.ForbiddenTargetError):
        raise HTTPException(status_code=403, detail=str(error))
    raise HTTPException(status_code=422, detail=str(error))  # 이유 없음·너무 김


@router.get("/users")
def users(me=Depends(current_admin), db=Depends(get_db)) -> list[AdminUserOut]:
    return [_user_out(u) for u in admin.list_users(db, me)]


@router.post("/users/{user_id}/suspend")
def suspend(body: ReasonRequest, user_id: str = ApiPath(pattern=USER_ID_PATTERN), me=Depends(current_admin), db=Depends(get_db)) -> AdminUserOut:
    try:
        return _user_out(admin.suspend_user(db, me, user_id, body.reason))
    except admin.AdminError as error:
        _raise_http(error)


@router.post("/users/{user_id}/unsuspend")
def unsuspend(body: ReasonRequest, user_id: str = ApiPath(pattern=USER_ID_PATTERN), me=Depends(current_admin), db=Depends(get_db)) -> AdminUserOut:
    try:
        return _user_out(admin.unsuspend_user(db, me, user_id, body.reason))
    except admin.AdminError as error:
        _raise_http(error)


@router.get("/audit-logs")
def audit_logs(me=Depends(current_admin), db=Depends(get_db)) -> list[AuditLogOut]:
    return [
        AuditLogOut(id=r.id, created_at=_utc(r.created_at), actor_user_id=r.actor_user_id, actor_kind=r.actor_kind,
                    action=r.action, target_user_id=r.target_user_id, reason=r.reason)
        for r in admin.list_audit_logs(db)
    ]
