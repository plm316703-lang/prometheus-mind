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
#   PATCH /me             내 닉네임 수정·삭제                     → 200, 규칙에 안 맞으면 422
#   GET  /me              지금 로그인한 사람                       → 200, 아니면 401
#   POST /password        비밀번호 변경 + 다른 기기 모두 로그아웃   → 204 (7단계)
#   POST /delete-account  탈퇴 요청 (7일 유예) + 모든 기기 로그아웃 → 202 (7단계)
#   GET  /sessions        로그인한 기기 목록                       → 200 (8단계)
#   DELETE /sessions      이 기기까지 모든 기기 로그아웃            → 204 (0021)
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
from typing import ClassVar, Literal
from prometheus_mind import email_change, mail, verification
from sqlalchemy.exc import IntegrityError
from fastapi import BackgroundTasks, APIRouter, Depends, HTTPException, Request, Response, Path as ApiPath
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from prometheus_mind.db import get_db, leave_db
from datetime import datetime, timezone
from prometheus_mind.accounts import (
    DELETION_GRACE, as_utc, normalize_email, register_user, authenticate, change_password, reset_password, request_deletion, cancel_deletion,
    update_display_name, InvalidDisplayNameError,
    AccountError, EmailTakenError, LoginLockedError, WrongPasswordError, NoPasswordLoginError,
)
from prometheus_mind.auth_sessions import (
    create_session, user_for_token, delete_session, delete_all_sessions, SESSION_LIFETIME,
    session_id_for_token, list_sessions, revoke_session, lock_session, record_password_failure,
)
from sqlalchemy import select
from prometheus_mind.tables import AuthIdentity, LessonAttempt, User, UserSession
from prometheus_mind.record_store import load_records
from prometheus_mind.security import RateLimit, ip_key
from prometheus_mind.store import RecordFileError

EXPORT_FORMAT_VERSION = 2  # 2: 학습 기록과 단원 시도가 들어감 (0024). 내보내기 파일 모양이 바뀌면 올린다 (다른 프로그램이 이 숫자를 보고 읽는 법을 정한다)

router = APIRouter(prefix="/api/auth")

COOKIE_NAME = "prometheus_session"
SAVE_LIMIT = RateLimit(60, 3600)  # 계정마다 기록·복습·단원 시도 저장을 합쳐 1시간 60번 (0025)
POLICY_VERSION = "2026-12-23"  # 개인정보처리방침의 판. 방침을 고치면 함께 바꾼다 (0026)
LOGIN_LIMIT = RateLimit(50, 600)  # 운영 환경에서 IP마다 로그인 실패 10분 50번. 교실처럼 IP를 함께 쓰는 곳을 생각해 넉넉히 둔다 (0025)
TUTOR_LIMIT = RateLimit(60, 600)  # 계정마다 튜터 질문과 단원 찾기를 합쳐 10분 60번 (0025)
LOGIN_FAILED_DETAIL = "이메일 또는 비밀번호가 맞지 않습니다."  # 어느 쪽이 틀렸는지 말하지 않는다 (0019 2항)
NOT_LOGGED_IN_DETAIL = "로그인이 필요합니다."


# ---- 요청·응답 모양 ----
# extra="forbid": 정해 둔 칸 말고 다른 칸이 오면 422 (오타나 이상한 요청을 조용히 넘기지 않는다)
class EmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    email: str

    @field_validator("email")
    @classmethod
    def validate_address(cls, value):
        try:
            email = normalize_email(value)
            mail.validate_recipient(email)
            return email
        except (AccountError, ValueError):
            raise ValueError("이메일 주소를 확인하세요.") from None


class SendRequest(EmailRequest):
    purpose: Literal["register", "login", "reset"]


class ChangeEmailRequest(EmailRequest):
    purpose: ClassVar[str] = "change_email"


class ConfirmEmailRequest(ChangeEmailRequest):
    code: str = Field(pattern=r"^[0-9]{6}$")
    current_password: str = Field(min_length=1, max_length=128)


class VerifyRequest(SendRequest):
    code: str = Field(pattern=r"^[0-9]{6}$")


class RecoveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    email: str
    confirm: bool


class ResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    email: str
    new_password: str


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)  # strict: 숫자 123을 글자 "123"으로 바꿔 주지 않는다
    email: str
    password: str
    display_name: Optional[str] = None
    # 생략하면 None. 운영 환경에서는 둘 다 True여야 가입된다 (0026)
    age_14_or_older: Optional[bool] = None
    policy_agreed: Optional[bool] = None


class DisplayNameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    # 키를 생략하면 입력 오류이고, 명시적으로 null을 보내면 닉네임을 지운다.
    display_name: str | None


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
    email_verified: bool
    email: str
    display_name: Optional[str]


class LoginOut(UserOut):  # 로그인 응답 = 사람 정보 + 탈퇴 취소 여부 (UserOut을 물려받아 칸을 하나 더한다)
    deletion_cancelled: bool  # True면 화면이 "탈퇴 요청이 취소되었습니다"를 보여 준다


class DeletionOut(BaseModel):  # 7단계
    delete_after: datetime  # 이 시각이 지나면 완전히 지워진다 (그 전에 복구를 확정해야 유지)


class DeviceOut(BaseModel):  # 8단계: 기기 목록의 한 줄. 토큰·토큰 해시는 넣지 않는다
    id: str                          # public_id ("이 기기 로그아웃"에 쓰는 번호)
    user_agent: Optional[str]
    created_at: datetime             # 그 기기에서 로그인한 시각
    last_seen_at: Optional[datetime]  # 마지막으로 쓴 시각
    current: bool                    # 지금 이 요청을 보낸 기기인지


CHALLENGE_COOKIE = "prometheus_challenge"


def set_challenge(response, config, token):
    response.set_cookie(CHALLENGE_COOKIE, token, max_age=600, path="/api/auth",
                        httponly=True, secure=config.environment == "production", samesite="strict")


def auth_error(status, code, detail):
    return JSONResponse({"code": code, "detail": detail}, status_code=status)


def restart():
    return auth_error(403, "CHALLENGE_EXPIRED", "인증을 처음부터 다시 시작하세요.")


async def verification_error(request, exc):
    code = str(exc)
    if code == "CHANGE_PASSWORD_MISMATCH":
        return auth_error(403, "WRONG_PASSWORD", "현재 비밀번호가 다릅니다. 새 인증번호를 요청하세요.")
    if code == "PASSWORD_ATTEMPTS_EXCEEDED":  # 비밀번호 변경·탈퇴·이메일 변경이 함께 쓰는 다섯 번째 실패 응답
        ended = auth_error(401, "NOT_AUTHENTICATED", "비밀번호를 5번 틀려 이 기기에서 로그아웃했습니다. 다시 로그인하세요.")
        ended.delete_cookie(COOKIE_NAME, path="/")
        return ended
    if code == "CHALLENGE_EXPIRED":
        return restart()
    status, detail = {
        "RATE_LIMITED": (429, "요청이 너무 많습니다. 나중에 다시 시도하세요."),
        "INVALID_VERIFICATION_CODE": (400, "인증번호가 다릅니다."),
        "NEW_VERIFICATION_CODE_REQUIRED": (400, "새 번호를 요청하세요."),
        "NOT_AUTHENTICATED": (401, NOT_LOGGED_IN_DETAIL),
        "ACCOUNT_CHANGED": (409, "로그인한 계정이 바뀌어 요청을 처리하지 않았습니다."),
        "EMAIL_VERIFICATION_REQUIRED": (403, "기존 이메일을 먼저 인증해 주세요."),
        "SAME_EMAIL": (422, "현재 주소와 다른 이메일을 입력하세요."),
        "WRONG_PASSWORD": (403, "현재 비밀번호가 맞지 않습니다."),
    }[code]
    return auth_error(status, code, detail)


def _user_out(user):
    return UserOut(id=user.id, email_verified=user.email_verified_at is not None, email=user.email, display_name=user.display_name)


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
        raise verification.VerificationError("NOT_AUTHENTICATED")
    # 화면이 알고 있는 사람과 쿠키의 사람이 다르면 거절한다 (0025)
    # 다른 탭에서 계정을 바꾼 직후, 앞 사람이 쓰던 내용이 새 계정에 저장되는 것을 막는다
    expected = request.headers.get("X-Prometheus-User")
    if expected is not None and expected != user.id:
        raise verification.VerificationError("ACCOUNT_CHANGED")
    return user


# 로그인만 확인하고 DB 연결을 곧바로 돌려준다 (0024 2항). AI의 답을 오래 기다리는 튜터 API가 쓴다
# 연결을 쥔 채 기다리면, 튜터를 쓰는 사람이 몰릴 때 다른 사람의 기록 저장까지 막힌다
def tutor_login(user=Depends(current_user), db=Depends(get_db)):
    _limit(TUTOR_LIMIT, user)
    leave_db(db)


# 기록을 저장하는 API가 쓴다. 한 계정이 저장 공간을 모두 채우지 못하게 횟수를 센다 (0025)
def saving_user(user=Depends(current_user)):
    _limit(SAVE_LIMIT, user)
    return user


def _limit(limit, user):
    if not limit.allow(user.id):
        raise verification.VerificationError("RATE_LIMITED")


# DB 함수가 기다리는(블로킹) 일이라 async 없이 def (0013과 같은 이유)
@router.post("/email-change/send")
def send_email_change(body: ChangeEmailRequest, request: Request, response: Response,
                      tasks: BackgroundTasks, db=Depends(get_db)):
    config = request.app.state.auth_config
    session_id = session_id_for_token(request.cookies.get(COOKIE_NAME))
    ip = request.client.host if request.client else None
    delivery = email_change.request_change(db, body, session_id, config, ip)
    set_challenge(response, config, delivery.token)
    if delivery.log_id:
        tasks.add_task(verification.deliver_later, db.get_bind().engine, config, delivery.log_id, delivery.code)
    leave_db(db)  # 메일은 응답 뒤에 보낸다. 그동안 DB 자리를 쥐고 있지 않는다 (0025)
    return {"retry_after": config.limits.resend_seconds}


@router.post("/email-change/verify")
def confirm_email_change(body: ConfirmEmailRequest, request: Request, response: Response,
                         tasks: BackgroundTasks, db=Depends(get_db)):
    config = request.app.state.auth_config
    session_id = session_id_for_token(request.cookies.get(COOKIE_NAME))
    ip = request.client.host if request.client else None
    notice_id = email_change.confirm_change(
        db, body, session_id, request.cookies.get(CHALLENGE_COOKIE, ""), config, ip,
    )
    response.delete_cookie(CHALLENGE_COOKIE, path="/api/auth")
    tasks.add_task(verification.deliver_later, db.get_bind().engine, config, notice_id, None)
    leave_db(db)
    return {"email": body.email, "email_verified": True}


@router.post("/verification/send")
def send_code(body: SendRequest, request: Request, response: Response,
              tasks: BackgroundTasks, db=Depends(get_db)):
    config = request.app.state.auth_config
    ip = request.client.host if request.client else None
    delivery = verification.reserve_send(db, body, request.cookies.get(CHALLENGE_COOKIE, ""), config, ip)
    set_challenge(response, config, delivery.token)
    if delivery.log_id:
        tasks.add_task(verification.deliver_later, db.get_bind().engine, config, delivery.log_id, delivery.code)
    leave_db(db)  # 메일은 응답 뒤에 보낸다. 그동안 DB 자리를 쥐고 있지 않는다 (0025)
    return {"retry_after": config.limits.resend_seconds}


@router.post("/verification/verify")
def verify_code(body: VerifyRequest, request: Request, response: Response, db=Depends(get_db)):
    config = request.app.state.auth_config
    grant = verification.check(db, body, request.cookies.get(CHALLENGE_COOKIE, ""), config)
    if body.purpose in ("register", "reset"):
        if body.purpose == "reset":
            verification.reset_user(db, grant)
        _, token = verification.issue(db, body.purpose, "password", body.email, grant.user_id)
        set_challenge(response, config, token)
        db.commit()
        return {"verified": True}

    user = verification.login_user(db, grant)
    if not user:
        return restart()
    user.email = body.email
    user.email_verified_at = grant.consumed_at
    try:
        token = create_session(db, user, user_agent=request.headers.get("user-agent"))
    except IntegrityError:
        db.rollback()
        return restart()
    _set_session_cookie(response, token)
    response.delete_cookie(CHALLENGE_COOKIE, path="/api/auth")
    return _user_out(user)


@router.post("/password/reset", status_code=204)
def finish_reset(body: ResetRequest, request: Request, response: Response, db=Depends(get_db)):
    grant = verification.find_grant(db, request.cookies.get(CHALLENGE_COOKIE, ""), "reset", "password")
    user = verification.reset_user(db, grant)
    try:
        if normalize_email(body.email) != grant.email:
            return restart()
        # 다른 탭에서 별도 계정으로 로그인했다면 그 쿠키는 유지한다.
        session_id = session_id_for_token(request.cookies.get(COOKIE_NAME))
        own_session = session_id is not None and db.scalar(
            select(UserSession.user_id).where(UserSession.id == session_id)
        ) == user.id
        reset_password(db, user, body.new_password)
    except NoPasswordLoginError:
        return restart()
    except AccountError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    response.delete_cookie(CHALLENGE_COOKIE, path="/api/auth")
    if own_session:
        response.delete_cookie(COOKIE_NAME, path="/")
    response.status_code = 204


@router.post("/register", status_code=201)
def register(body: RegisterRequest, request: Request, response: Response, db=Depends(get_db)) -> UserOut:
    # 인증 권한을 쓰기 전에 확인한다. 그래야 화면에서 고쳐 다시 보낼 수 있다 (0026)
    required = request.app.state.auth_config.environment == "production"
    if body.age_14_or_older is False or (required and not body.age_14_or_older):
        return auth_error(403, "GUARDIAN_CONSENT_REQUIRED", "만 14세 미만은 보호자의 동의가 필요합니다. 보호자 동의 기능을 준비하고 있습니다.")
    if body.policy_agreed is False or (required and not body.policy_agreed):
        return auth_error(403, "POLICY_AGREEMENT_REQUIRED", "가입하려면 개인정보처리방침에 동의해 주세요.")
    try:
        email = normalize_email(body.email)
        grant = verification.find_grant(db, request.cookies.get(CHALLENGE_COOKIE, ""), "register", "password")
        if not grant or grant.email != email:
            return restart()
        grant.consumed_at = verification.now_utc()
        user = register_user(
            db, email, body.password, body.display_name, verified_at=grant.created_at, commit=False,
        )
        if body.policy_agreed:
            user.policy_agreed_at, user.policy_version = verification.now_utc(), POLICY_VERSION
    except EmailTakenError:
        return restart()
    except AccountError as error:  # 이메일 모양·비밀번호 길이·이름 길이 → 요청 쪽 잘못
        raise HTTPException(status_code=422, detail=str(error))
    _set_session_cookie(response, create_session(db, user, user_agent=request.headers.get("user-agent")))  # 가입하면 바로 로그인 상태로
    response.delete_cookie(CHALLENGE_COOKIE, path="/api/auth")
    return _user_out(user)


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response, db=Depends(get_db)) -> LoginOut:
    # 계정별 잠금은 한 계정만 지킨다. 이메일을 바꿔 가며 흔한 비밀번호를 넣어 보는 것은 IP로 막는다 (0025)
    ip = None
    if request.app.state.auth_config.limits.ip_enabled and request.client:
        ip = ip_key(request.client.host)
        if LOGIN_LIMIT.blocked(ip):  # 비밀번호를 확인하기 전에 거부한다
            raise verification.VerificationError("RATE_LIMITED")
    try:
        verification.begin_write(db)
        user = authenticate(db, body.email, body.password, commit_success=False)
    except LoginLockedError as error:
        # 429 = 요청이 너무 많음. Retry-After: 몇 초 뒤에 다시 하면 되는지 (가입 안 된 이메일도 똑같이 잠기므로 가입 여부는 드러나지 않는다)
        wait = max(1, int((error.until - datetime.now(timezone.utc)).total_seconds()))
        blocked = auth_error(429, "RATE_LIMITED", str(error))
        blocked.headers["Retry-After"] = str(wait)
        return blocked
    if user is None:
        if ip:
            LOGIN_LIMIT.allow(ip)  # 실패만 센다. 제대로 로그인하는 사람은 횟수를 쓰지 않는다
        return auth_error(401, "INVALID_CREDENTIALS", LOGIN_FAILED_DETAIL)  # 401 = 신원 확인 실패
    if user.deletion_requested_at is not None:
        deadline = as_utc(user.deletion_requested_at) + DELETION_GRACE
        pending = JSONResponse({
            "code": "ACCOUNT_RECOVERY_REQUIRED",
            "detail": "탈퇴 신청 중입니다. 로그인하려면 먼저 계정을 복구하세요.",
            "delete_after": deadline.isoformat(),
        }, status_code=403)
        _, token = verification.issue(db, "recovery", "confirm", user.email, user.id)
        set_challenge(pending, request.app.state.auth_config, token)
        db.commit()
        return pending
    return _complete_login(db, user, request, response, cancelled=False)


@router.post("/recovery")
def recover_account(body: RecoveryRequest, request: Request, response: Response, db=Depends(get_db)):
    grant = verification.find_grant(db, request.cookies.get(CHALLENGE_COOKIE, ""), "recovery", "confirm")
    if not grant or not grant.user_id or body.email.strip().lower() != grant.email:
        return restart()
    if not body.confirm:
        grant.revoked_at = verification.now_utc()
        db.commit()
        response.delete_cookie(CHALLENGE_COOKIE, path="/api/auth")
        response.status_code = 204
        return response

    user = db.get(User, grant.user_id, with_for_update=True, populate_existing=True)
    now = verification.now_utc()
    if (not user or user.email != grant.email or as_utc(grant.expires_at) <= now
            or not cancel_deletion(db, user, now=now, commit=False)):
        grant.revoked_at = now
        db.commit()
        return restart()
    grant.consumed_at = now
    return _complete_login(db, user, request, response, cancelled=True)


def _complete_login(db, user, request, response, *, cancelled):
    if not user.is_active or user.deletion_requested_at is not None:
        return restart()
    config = request.app.state.auth_config
    if user.email_verified_at is None and config.policy == "required":
        detail = "이메일 주소를 확인하고 인증번호를 요청하세요."
        if cancelled:
            detail = "계정을 복구했습니다. " + detail
        pending = auth_error(403, "EMAIL_VERIFICATION_REQUIRED", detail)
        _, token = verification.issue(db, "login", "send", user.email, user.id)
        set_challenge(pending, config, token)
        db.commit()
        return pending
    _set_session_cookie(response, create_session(db, user, user_agent=request.headers.get("user-agent")))
    response.delete_cookie(CHALLENGE_COOKIE, path="/api/auth")
    return LoginOut(**_user_out(user).model_dump(), deletion_cancelled=cancelled)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db=Depends(get_db)):
    delete_session(db, request.cookies.get(COOKIE_NAME))  # 장부에서 지우기 (쿠키가 없거나 이미 지워졌어도 괜찮다)
    response.delete_cookie(COOKIE_NAME, path="/")         # 브라우저 손목에서 밴드 떼기
    response.status_code = 204                            # 204 = 성공, 돌려줄 내용 없음


@router.get("/me")
def me(user=Depends(current_user)) -> UserOut:
    return _user_out(user)


@router.patch("/me")
def edit_display_name(body: DisplayNameRequest, user=Depends(current_user), db=Depends(get_db)) -> UserOut:
    try:
        update_display_name(db, user, body.display_name)
    except InvalidDisplayNameError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return _user_out(user)


# 비밀번호를 다시 묻는 API가 먼저 부른다: 이 기기의 줄을 잠근다 (실패 횟수를 정확히 세기 위해)
def _lock_device(db, request):
    row = lock_session(db, request.cookies.get(COOKIE_NAME))
    if row is None:
        raise verification.VerificationError("NOT_AUTHENTICATED")
    return row


# 현재 비밀번호가 틀렸을 때: 네 번째까지는 403, 다섯 번째는 이 기기만 로그아웃하고 401 (0021 4항)
def _wrong_password(db, device):
    ended = record_password_failure(db, device)
    raise verification.VerificationError("PASSWORD_ATTEMPTS_EXCEEDED" if ended else "WRONG_PASSWORD")


@router.post("/password", status_code=204)
def password(body: ChangePasswordRequest, request: Request, response: Response, user=Depends(current_user), db=Depends(get_db)):
    device = _lock_device(db, request)
    try:
        change_password(db, user, body.current_password, body.new_password)
    except WrongPasswordError:
        _wrong_password(db, device)
    except NoPasswordLoginError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except AccountError as error:  # 새 비밀번호 규칙 위반
        raise HTTPException(status_code=422, detail=str(error))
    # 비밀번호가 새거나 도둑맞았을 수 있어서 바꾸는 경우가 많다 → 다른 기기(혹시 모를 침입자)를 모두 내보낸다
    delete_all_sessions(db, user.id)
    _set_session_cookie(response, create_session(db, user, user_agent=request.headers.get("user-agent")))  # 지금 이 기기는 새 밴드로 로그인 유지
    response.status_code = 204


@router.post("/delete-account", status_code=202)
def delete_account(body: DeleteAccountRequest, request: Request, response: Response, user=Depends(current_user), db=Depends(get_db)) -> DeletionOut:
    device = _lock_device(db, request)
    try:
        delete_after = request_deletion(db, user, body.password)
    except WrongPasswordError:
        _wrong_password(db, device)
    except NoPasswordLoginError as error:
        raise HTTPException(status_code=400, detail=str(error))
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


# 지금 쓰는 기기까지 모두 로그아웃한다. 대상은 언제나 로그인한 본인이다 (요청에서 회원 번호를 받지 않는다)
# 요청에서 회원 번호를 받으면 다른 사람 번호를 넣을 수 있어서, 로그인한 본인의 기기만 지운다
@router.delete("/sessions", status_code=204)
def revoke_all(response: Response, user=Depends(current_user), db=Depends(get_db)):
    delete_all_sessions(db, user.id)
    response.delete_cookie(COOKIE_NAME, path="/")
    response.status_code = 204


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
    try:
        records = load_records(db, user.id)
    except RecordFileError:  # 일부가 빠진 파일을 전체인 것처럼 주지 않는다 (0014)
        raise HTTPException(500, "저장된 학습 기록을 읽을 수 없어 내려받지 못했습니다.")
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
            "policy_agreed_at": _iso(user.policy_agreed_at),
            "policy_version": user.policy_version,
        },
        "login_methods": [{"provider": i.provider, "created_at": _iso(i.created_at)} for i in identities],
        "devices": [
            {"user_agent": r.user_agent, "created_at": _iso(r.created_at), "last_seen_at": _iso(r.last_seen_at)}
            for r in list_sessions(db, user.id)
        ],
        "learning_records": records,
        "lesson_attempts": list(db.scalars(
            select(LessonAttempt.body).where(LessonAttempt.user_id == user.id).order_by(LessonAttempt.seq))),
        "notes": [],
    }
    filename = f"prometheus-export-{now:%Y%m%d}.json"
    # Content-Disposition: attachment → 브라우저가 화면에 띄우지 않고 파일로 내려받는다
    return JSONResponse(data, headers={"Content-Disposition": f'attachment; filename="{filename}"'})
