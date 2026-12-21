# ============================================================
# 회원가입·로그인·로그아웃·내 정보 API (DB 6단계, AI 작성: Claude, 결정 0019)
#
# 이 파일은 "창구"만 한다. 규칙은 accounts.py(가입·로그인)와 auth_sessions.py(로그인 유지)에 있다.
#   요청 모양 검사(Pydantic) → 규칙 함수 부르기 → 결과를 HTTP 응답·쿠키로 바꾸기
#
# 주소 (모두 /api/auth 아래):
#   POST /register  가입 + 바로 로그인 (쿠키 발급)   → 201
#   POST /login     로그인 (쿠키 발급)               → 200, 틀리면 401
#   POST /logout    로그아웃 (쿠키·장부 줄 삭제)      → 204
#   GET  /me        지금 로그인한 사람                → 200, 아니면 401
#
# 쿠키 설정의 뜻:
#   httponly : 화면의 자바스크립트가 쿠키를 읽지 못한다 → 화면에 악성 코드가 끼어들어도 토큰을 훔쳐 가기 어렵다
#   samesite=lax : 다른 사이트에서 보낸 POST 요청에는 쿠키를 붙이지 않는다 → 남의 사이트가 몰래 우리 API를 부르는 공격(CSRF) 방어
#   secure : https에서만 쿠키를 보낸다. 내 컴퓨터(http://localhost) 개발 중에는 꺼야 동작하므로 .env로 켠다(배포 때 1)
# ============================================================

import os
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict
from prometheus_mind.db import get_db
from prometheus_mind.accounts import register_user, authenticate, AccountError, EmailTakenError
from prometheus_mind.auth_sessions import create_session, user_for_token, delete_session, SESSION_LIFETIME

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


class UserOut(BaseModel):  # 화면에 돌려줄 사람 정보. 해시·내부 값은 넣지 않는다
    id: str
    email: str
    display_name: Optional[str]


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
def register(body: RegisterRequest, response: Response, db=Depends(get_db)) -> UserOut:
    try:
        user = register_user(db, body.email, body.password, body.display_name)
    except EmailTakenError as error:
        raise HTTPException(status_code=409, detail=str(error))  # 409 = 이미 있는 것과 충돌
    except AccountError as error:  # 이메일 모양·비밀번호 길이·이름 길이 → 요청 쪽 잘못
        raise HTTPException(status_code=422, detail=str(error))
    _set_session_cookie(response, create_session(db, user))  # 가입하면 바로 로그인 상태로
    return _user_out(user)


@router.post("/login")
def login(body: LoginRequest, response: Response, db=Depends(get_db)) -> UserOut:
    user = authenticate(db, body.email, body.password)
    if user is None:
        raise HTTPException(status_code=401, detail=LOGIN_FAILED_DETAIL)  # 401 = 신원 확인 실패
    _set_session_cookie(response, create_session(db, user))
    return _user_out(user)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db=Depends(get_db)):
    delete_session(db, request.cookies.get(COOKIE_NAME))  # 장부에서 지우기 (쿠키가 없거나 이미 지워졌어도 괜찮다)
    response.delete_cookie(COOKIE_NAME, path="/")         # 브라우저 손목에서 밴드 떼기
    response.status_code = 204                            # 204 = 성공, 돌려줄 내용 없음


@router.get("/me")
def me(user=Depends(current_user)) -> UserOut:
    return _user_out(user)
