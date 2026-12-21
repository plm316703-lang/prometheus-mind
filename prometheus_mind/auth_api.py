# ============================================================
# 회원가입·로그인·로그아웃·내 정보 API (DB 6단계, AI 작성: Claude, 결정 0019)
#
# 이 파일은 "창구"만 한다. 규칙은 accounts.py(가입·로그인)와 auth_sessions.py(로그인 유지)에 있다.
#   요청 모양 검사(Pydantic) → 규칙 함수 부르기 → 결과를 HTTP 응답·쿠키로 바꾸기
#
# 주소 (모두 /api/auth 아래):
#   POST /register        가입 + 바로 로그인 (쿠키 발급)          → 201
#   POST /login           로그인 (쿠키 발급)                      → 200, 틀리면 401, 너무 많이 틀리면 429
#   POST /logout          로그아웃 (쿠키·장부 줄 삭제)             → 204
#   GET  /me              지금 로그인한 사람                       → 200, 아니면 401
#   POST /password        비밀번호 변경 + 다른 기기 모두 로그아웃   → 204 (7단계)
#   POST /delete-account  탈퇴 요청 (7일 유예) + 모든 기기 로그아웃 → 202 (7단계)
#   GET  /sessions        로그인한 기기 목록                       → 200 (8단계)
#   DELETE /sessions/{id} 기기 하나 로그아웃                       → 204, 내 기기가 아니면 404 (8단계)
#   GET  /export          내 데이터 내보내기 (JSON 파일 내려받기)    → 200 (8단계, 0019 분기권)
#
# 쿠키 설정의 뜻:
#   httponly : 화면의 자바스크립트가 쿠키를 읽지 못한다 → 화면에 악성 코드가 끼어들어도 토큰을 훔쳐 가기 어렵다
#   samesite=lax : 다른 사이트에서 보낸 POST 요청에는 쿠키를 붙이지 않는다 → 남의 사이트가 몰래 우리 API를 부르는 공격(CSRF) 방어
#   secure : https에서만 쿠키를 보낸다. 내 컴퓨터(http://localhost) 개발 중에는 꺼야 동작하므로 .env로 켠다(배포 때 1)
# ============================================================

import os
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, Path as ApiPath
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from prometheus_mind.db import get_db
from datetime import datetime, timezone
from prometheus_mind.accounts import (
    register_user, authenticate, change_password, request_deletion, cancel_deletion,
    AccountError, EmailTakenError, LoginLockedError, WrongPasswordError, NoPasswordLoginError,
)
from prometheus_mind.auth_sessions import (
    create_session, user_for_token, delete_session, delete_all_sessions, SESSION_LIFETIME,
    session_id_for_token, list_sessions, revoke_session,
)
from sqlalchemy import select
from prometheus_mind.tables import AuthIdentity

EXPORT_FORMAT_VERSION = 1  # 내보내기 파일 모양이 바뀌면 올린다 (다른 프로그램이 이 숫자를 보고 읽는 법을 정한다)

router = APIRouter(prefix="/api/auth")

COOKIE_NAME = "prometheus_session"
LOGIN_FAILED_DETAIL = "이메일 또는 비밀번호가 맞지 않습니다."  # 어느 쪽이 틀렸는지 말하지 않는다 (0019 2항)
NOT_LOGGED_IN_DETAIL = "로그인이 필요합니다."


# ---- 요청·응답 모양 ----
# extra="forbid": 정해 둔 칸 말고 다른 칸이 오면 422 (오타나 이상한 요청을 조용히 넘기지 않는다)
class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)  # strict: 숫자 123을 글자 "123"으로 바꿔 주지 않는다
    email: str
    password: str
    display_name: Optional[str] = None


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    email: str
    password: str


class ChangePasswordRequest(BaseModel):  # 7단계
    model_config = ConfigDict(extra="forbid", strict=True)
    current_password: str
    new_password: str


class DeleteAccountRequest(BaseModel):  # 7단계
    model_config = ConfigDict(extra="forbid", strict=True)
    password: str


class UserOut(BaseModel):  # 화면에 돌려줄 사람 정보. 해시·내부 값은 넣지 않는다
    id: str
    email: str
    display_name: Optional[str]


class LoginOut(UserOut):  # 로그인 응답 = 사람 정보 + 탈퇴 취소 여부 (UserOut을 물려받아 칸을 하나 더한다)
    deletion_cancelled: bool  # True면 화면이 "탈퇴 요청이 취소되었습니다"를 보여 준다


class DeletionOut(BaseModel):  # 7단계
    delete_after: datetime  # 이 시각이 지나면 완전히 지워진다 (그 전에 로그인하면 복구)


class DeviceOut(BaseModel):  # 8단계: 기기 목록의 한 줄. 토큰·토큰 해시는 넣지 않는다
    id: str                          # public_id ("이 기기 로그아웃"에 쓰는 번호)
    user_agent: Optional[str]
    created_at: datetime             # 그 기기에서 로그인한 시각
    last_seen_at: Optional[datetime]  # 마지막으로 쓴 시각
    current: bool                    # 지금 이 요청을 보낸 기기인지


def _user_out(user):
    return UserOut(id=user.id, email=user.email, display_name=user.display_name)


# 쿠키를 응답에 붙인다
def _set_session_cookie(response, token):
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),  # 브라우저가 이 쿠키를 지니는 기간 (장부 기한과 같게)
        httponly=True,
        samesite="lax",
        secure=os.environ.get("PROMETHEUS_COOKIE_SECURE") == "1",
        path="/",
    )


# ---- 다른 API에서도 쓸 "로그인한 사람" 의존성 ----
# 사용법: def 어떤_API(user = Depends(current_user)): ...  → 로그인 안 했으면 함수가 실행되기 전에 401
def current_user(request: Request, db=Depends(get_db)):
    user = user_for_token(db, request.cookies.get(COOKIE_NAME))
    if user is None:
        raise HTTPException(status_code=401, detail=NOT_LOGGED_IN_DETAIL)
    return user


# DB 함수가 기다리는(블로킹) 일이라 async 없이 def (0013과 같은 이유)
@router.post("/register", status_code=201)
def register(body: RegisterRequest, request: Request, response: Response, db=Depends(get_db)) -> UserOut:
    try:
        user = register_user(db, body.email, body.password, body.display_name)
    except EmailTakenError as error:
        raise HTTPException(status_code=409, detail=str(error))  # 409 = 이미 있는 것과 충돌
    except AccountError as error:  # 이메일 모양·비밀번호 길이·이름 길이 → 요청 쪽 잘못
        raise HTTPException(status_code=422, detail=str(error))
    _set_session_cookie(response, create_session(db, user, user_agent=request.headers.get("user-agent")))  # 가입하면 바로 로그인 상태로
    return _user_out(user)


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response, db=Depends(get_db)) -> LoginOut:
    try:
        user = authenticate(db, body.email, body.password)
    except LoginLockedError as error:
        # 429 = 요청이 너무 많음. Retry-After: 몇 초 뒤에 다시 하면 되는지 (가입 안 된 이메일도 똑같이 잠기므로 가입 여부는 드러나지 않는다)
        wait = max(1, int((error.until - datetime.now(timezone.utc)).total_seconds()))
        raise HTTPException(status_code=429, detail=str(error), headers={"Retry-After": str(wait)})
    if user is None:
        raise HTTPException(status_code=401, detail=LOGIN_FAILED_DETAIL)  # 401 = 신원 확인 실패
    cancelled = cancel_deletion(db, user)  # 탈퇴 유예 중이었다면 로그인하는 순간 복구 (0019 3항)
    _set_session_cookie(response, create_session(db, user, user_agent=request.headers.get("user-agent")))
    return LoginOut(**_user_out(user).model_dump(), deletion_cancelled=cancelled)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db=Depends(get_db)):
    delete_session(db, request.cookies.get(COOKIE_NAME))  # 장부에서 지우기 (쿠키가 없거나 이미 지워졌어도 괜찮다)
    response.delete_cookie(COOKIE_NAME, path="/")         # 브라우저 손목에서 밴드 떼기
    response.status_code = 204                            # 204 = 성공, 돌려줄 내용 없음


@router.get("/me")
def me(user=Depends(current_user)) -> UserOut:
    return _user_out(user)


@router.post("/password", status_code=204)
def password(body: ChangePasswordRequest, request: Request, response: Response, user=Depends(current_user), db=Depends(get_db)):
    try:
        change_password(db, user, body.current_password, body.new_password)
    except WrongPasswordError as error:
        raise HTTPException(status_code=403, detail=str(error))  # 403 = 로그인은 됐지만 이 일을 할 확인이 안 됨
    except NoPasswordLoginError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except AccountError as error:  # 새 비밀번호 규칙 위반
        raise HTTPException(status_code=422, detail=str(error))
    # 비밀번호가 새거나 도둑맞았을 수 있어서 바꾸는 경우가 많다 → 다른 기기(혹시 모를 침입자)를 모두 내보낸다
    delete_all_sessions(db, user.id)
    _set_session_cookie(response, create_session(db, user, user_agent=request.headers.get("user-agent")))  # 지금 이 기기는 새 밴드로 로그인 유지
    response.status_code = 204


@router.post("/delete-account", status_code=202)
def delete_account(body: DeleteAccountRequest, response: Response, user=Depends(current_user), db=Depends(get_db)) -> DeletionOut:
    try:
        delete_after = request_deletion(db, user, body.password)
    except WrongPasswordError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except NoPasswordLoginError as error:
        raise HTTPException(status_code=400, detail=str(error))
    delete_all_sessions(db, user.id)               # 모든 기기 로그아웃
    response.delete_cookie(COOKIE_NAME, path="/")
    return DeletionOut(delete_after=delete_after)  # 202 = 요청은 받았고, 실제 삭제는 나중에 일어난다


def _iso(moment):  # 시각을 "2026-12-21T09:00:00+00:00" 글자로 (없으면 None). DB에서 읽은 시각에 UTC 표시를 붙인다
    if moment is None:
        return None
    return (moment.replace(tzinfo=timezone.utc) if moment.tzinfo is None else moment).isoformat()


@router.get("/sessions")
def sessions(request: Request, user=Depends(current_user), db=Depends(get_db)) -> list[DeviceOut]:
    current_id = session_id_for_token(request.cookies.get(COOKIE_NAME))
    return [
        DeviceOut(id=row.public_id, user_agent=row.user_agent, created_at=_iso(row.created_at),
                  last_seen_at=_iso(row.last_seen_at), current=row.id == current_id)
        for row in list_sessions(db, user.id)
    ]


# public_id는 UUID 모양만 받는다 (그 밖의 글자는 DB에 묻지도 않고 422)
@router.delete("/sessions/{public_id}", status_code=204)
def revoke(response: Response, public_id: str = ApiPath(pattern=r"^[0-9a-f-]{36}$"), user=Depends(current_user), db=Depends(get_db)):
    if not revoke_session(db, user.id, public_id):
        # 남의 기기 번호를 보냈을 때도 "없음"과 같은 404 → 그 번호가 남의 것인지조차 알려 주지 않는다
        raise HTTPException(status_code=404, detail="그런 로그인 기기가 없습니다.")
    response.status_code = 204


# 내 데이터 내보내기 (0019: 분기권, 기록은 사용자 소유)
# 비밀번호 해시·세션 토큰처럼 "나에게도 쓸모없고 새면 위험한 것"은 넣지 않는다
@router.get("/export")
def export(user=Depends(current_user), db=Depends(get_db)):
    now = datetime.now(timezone.utc)
    identities = db.scalars(select(AuthIdentity).where(AuthIdentity.user_id == user.id)).all()
    data = {
        "format": "prometheus-export",
        "format_version": EXPORT_FORMAT_VERSION,
        "exported_at": now.isoformat(),
        "account": {
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "created_at": _iso(user.created_at),
            "updated_at": _iso(user.updated_at),
            "deletion_requested_at": _iso(user.deletion_requested_at),
        },
        "login_methods": [{"provider": i.provider, "created_at": _iso(i.created_at)} for i in identities],
        "devices": [
            {"user_agent": r.user_agent, "created_at": _iso(r.created_at), "last_seen_at": _iso(r.last_seen_at)}
            for r in list_sessions(db, user.id)
        ],
        # 학습 기록은 아직 DB가 아니라 각 컴퓨터의 my_data(JSON)에 있다. DB로 옮기면 여기에 담는다 (0019 이후 단계)
        "learning_records": None,
        "notes": ["학습 기록은 아직 이 계정이 아니라 각 컴퓨터의 my_data 폴더(JSON 파일)에 저장되어 있습니다."],
    }
    filename = f"prometheus-export-{now:%Y%m%d}.json"
    # Content-Disposition: attachment → 브라우저가 화면에 띄우지 않고 파일로 내려받는다
    return JSONResponse(data, headers={"Content-Disposition": f'attachment; filename="{filename}"'})
