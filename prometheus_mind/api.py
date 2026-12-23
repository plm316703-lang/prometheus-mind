import uuid  # 주소에 들어온 기록 ID를 UUID 형식으로 검사한다
from datetime import date
from contextlib import asynccontextmanager  # "열고 → 멈춤 → 닫기" 모양의 함수를 만들어 주는 도구
from pathlib import Path  # 파일 위치를 다루는 도구
from dotenv import load_dotenv  # .env 파일을 읽어 환경 변수(os.environ)에 넣어 주는 도구
from fastapi import Depends, FastAPI, Header, HTTPException, Path as ApiPath  # API를 만드는 도구
from sqlalchemy import text
from prometheus_mind.auth_config import load_auth_config
from prometheus_mind.db import get_db
from prometheus_mind.record_store import load_record, load_records, save_record, update_record, RecordNotFoundError
from prometheus_mind.security import SecurityMiddleware
from prometheus_mind.store import RecordFileError, DuplicateRecordError, RecordConflictError
from prometheus_mind.learn import due_reviews, new_record, set_case, add_question, open_help, set_exercise, add_open_question, add_review
from prometheus_mind.models import NewRecordRequest, SavedRecord, NewReviewRequest  # POST 요청·응답 모양 (0017)
from prometheus_mind.cases import load_case, CaseNotFoundError, CaseFileError
from prometheus_mind.practice_api import router as practice_router
from prometheus_mind.verification import VerificationError
from prometheus_mind.auth_api import current_user, saving_user, verification_error, router as auth_router  # 회원가입·로그인 API (DB 6단계, 0019)
from prometheus_mind.admin_api import router as admin_router  # 관리자 API (DB 8단계, 0019 4항)

ENV_PATH = Path(__file__).parent.parent / ".env"  # 저장소 폴더의 .env 위치 (실행 위치와 관계없이 같은 파일)
DAMAGED_DETAIL = "저장된 기록이 손상되어 읽을 수 없습니다. 원본은 바꾸지 않았습니다."
CASE_UNKNOWN_DETAIL = "요청한 사례가 없습니다."  # 기록에 적은 사례가 cases/ 폴더에 없을 때
CASE_VERSION_DETAIL = "사례 버전이 현재 사례와 다릅니다."  # 기록에 적은 버전이 사례 파일의 version과 다를 때
CASE_DAMAGED_DETAIL = "사례 파일을 읽을 수 없습니다."  # 사례 파일이 깨졌을 때 보내는 정해 둔 문구. 경로·내부 오류는 내보내지 않는다 (#44)
RECORD_UNKNOWN_DETAIL = "요청한 기록이 없습니다."  # 주소의 기록 ID와 같은 내 기록이 없을 때 (404). 남의 기록이어도 같은 문구다 (0024)
RECORD_CONFLICT_DETAIL = "기록이 방금 다른 요청으로 바뀌었습니다. 최신 기록을 다시 읽어 확인해 주세요."  # RecordConflictError (409)
REVIEWS_MISSING_DETAIL = "이 기록은 복습 목록 칸이 없어 복습 결과를 붙일 수 없습니다."  # reviews 칸이 없거나 목록이 아닌 이상한 기록 (400)

# 서버 컴퓨터의 오늘 날짜를 돌려준다
# 변수가 아니라 함수인 이유: 부를 때마다 다시 계산해서 서버를 켠 채 자정이 지나도 맞는 날짜가 나온다
# 테스트는 이 함수를 고정 날짜로 바꿔치기한다 (monkeypatch)
def _today():
    return date.today()

# .env 파일을 읽어 환경 변수에 넣는다. 이미 있는 환경 변수는 덮어쓰지 않는다 (0013)
def load_env(path):
    load_dotenv(path)  # 받은 경로의 .env를 읽는다 (override=True로 바꾸면 테스트가 막는다)


@asynccontextmanager  # 아래 함수를 "열고 → 멈춤 → 닫기" 모양으로 만든다
async def lifespan(app):  # FastAPI가 서버를 켤 때 부르는 함수 (FastAPI 규칙상 async def)
    load_env(ENV_PATH)  # 문 열 때: 저장소 폴더의 .env를 읽어 환경 변수에 넣는다
    app.state.auth_config = load_auth_config()  # 잘못된 운영 설정이면 요청을 받기 전에 중단한다
    yield  # 영업 중: 서버가 꺼질 때까지 여기서 멈춰 있는다
    # 문 닫을 때: 지금은 할 일 없음


app = FastAPI(lifespan=lifespan)  # lifespan을 이 가게의 문 열기·닫기 담당으로 등록한다
app.add_middleware(SecurityMiddleware)  # 요청 크기 제한, 응답 보관 금지, 운영 환경에서 /docs 숨기기 (0025)
app.add_exception_handler(VerificationError, verification_error)
app.include_router(practice_router)
app.include_router(auth_router)  # /api/auth/... 주소 등록. DB는 로그인이 필요한 요청이 올 때 처음 접속한다
app.include_router(admin_router)  # /api/admin/... 주소 등록 (관리자만)


@app.get("/api/health")  # GET /api/health 요청이 오면 아래 함수를 부른다
def health():  # 서버가 살아 있는지 확인하는 주소
    return {"status": "ok"}  # 딕셔너리를 돌려주면 FastAPI가 JSON으로 바꿔 준다

# DB까지 쓸 수 있는지 확인한다. 배포한 서버 안에서만 부르고 밖에서는 Caddy가 막는다 (0025)
@app.get("/api/health/db")
def health_db(db=Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}

@app.get("/api/records")        # GET /api/records 요청이 오면 아래 함수를 부른다
def list_records(user=Depends(current_user), db=Depends(get_db)):     # 테스트가 prometheus_mind.api.list_records라는 이름으로 찾는다
    try:
        return load_records(db, user.id)       # 로그인한 사람의 기록만 읽는다 (0024)
    except RecordFileError:
        raise HTTPException(status_code=500, detail=DAMAGED_DETAIL)

@app.get("/api/reviews/today")   # GET /api/reviews/today 요청이 오면 아래 함수를 부른다
def today_reviews(user=Depends(current_user), db=Depends(get_db)):    # 오늘의 복습(밀린 복습 포함). DB를 기다리는 함수라서 async 없이 def (0013)
    try:
        # 기록 전체와 남은 차수를 묶어 [{"record": ..., "days": [...]}]로 돌려준다
        # 지난 설명·피드백 숨기기는 화면(M5)의 일이라 여기서는 그대로 보낸다 (2026-12-16 결정)
        return due_reviews(load_records(db, user.id), _today())
    except RecordFileError:      # 저장된 기록이 손상되어 읽을 수 없을 때 (0014)
        raise HTTPException(status_code=500, detail=DAMAGED_DETAIL)  # list_records와 같은 500, 경로·내용은 내보내지 않는다

@app.get("/api/cases/{case_id}")   # GET /api/cases/review-today처럼 요청이 오면 아래 함수를 부른다. {case_id} 자리의 글자가 case_id로 들어간다
def get_case(case_id : str = ApiPath(pattern=r"^[a-z0-9-]+$")):    # 공개 사례 하나를 돌려준다. load_case가 파일을 기다리는 함수라서 async 없이 def (0013)
    try:
        return load_case(case_id)   # 사례 파일을 읽고 모델 검사까지 통과한 내용을 그대로 돌려준다 (숨기기는 화면 M5의 일)
    except CaseNotFoundError:   # 형식은 맞는데 그 이름의 사례 파일이 없을 때
        raise HTTPException(status_code=404, detail=CASE_UNKNOWN_DETAIL)  # 404 = 찾는 것이 없음
    except CaseFileError:   # 파일은 있는데 JSON이 깨졌거나 모델 검사에 실패했을 때
        raise HTTPException(status_code=500, detail=CASE_DAMAGED_DETAIL)  # 500 = 서버 쪽 문제. 정해 둔 문구만 보낸다


# ---------------------------------------------------------------
# POST /api/records: 첫 학습(①~⑤)을 마친 기록 한 건을 저장한다 (0017 발표 준비, AI 작성)
# 큰 흐름: 요청 모양 검사(Pydantic, 실패하면 422) → 사례 확인 → learn.py 함수로 기록 만들기 → store.save_record로 저장
# 학습 규칙은 learn.py 함수만 쓰고 여기서 다시 만들지 않는다. id·created_at·revision은 서버가 만든다.
# 같은 요청을 두 번 보내면 id가 다른 기록 두 건이 저장된다 (POST는 "새로 만들기"라서 정상 동작)
# ---------------------------------------------------------------
@app.post(
    "/api/records",
    status_code=201,  # 성공하면 200이 아니라 201(새로 만들어짐)
    response_model=SavedRecord,  # /docs에 응답 모양을 보여 주고, 이 모양의 칸만 내보낸다
    responses={  # /docs에 실패 응답도 보여 준다
        400: {"description": "사례 버전이 다르거나, 사례에 없는 도움 ID 등 학습 규칙 위반"},
        404: {"description": "기록에 적은 사례가 없음"},
        500: {"description": "사례 파일을 읽을 수 없음"},
    },
    summary="첫 학습 기록 저장",
)
def create_record(body: NewRecordRequest, user=Depends(saving_user), db=Depends(get_db)):  # DB와 사례 파일을 기다리는 함수라서 async 없이 def (0013)
    # 1. 사례 확인: 사례 파일이 실제로 있고, 버전이 같아야 한다
    case = None  # 사례 없이 공부한 기록이면 None 그대로
    if body.case is not None:
        try:
            case = load_case(body.case.id)  # id 형식은 모델이 이미 검사했다 (경로 문자 차단)
        except CaseNotFoundError:
            raise HTTPException(status_code=404, detail=CASE_UNKNOWN_DETAIL)
        except CaseFileError:
            raise HTTPException(status_code=500, detail=CASE_DAMAGED_DETAIL)
        if case["version"] != body.case.version:  # 옛 버전 사례로 푼 기록은 도움 ID가 달라졌을 수 있어 받지 않는다
            raise HTTPException(status_code=400, detail=CASE_VERSION_DETAIL)

    # 2. 기록 만들기: 순서는 학습 순환과 같다. 규칙 위반은 learn.py가 ValueError로 알린다
    try:
        record = new_record(body.topic, body.source_note)  # ① id·created_at·schema_version은 여기서 생긴다
        if case is not None:
            set_case(record, case["id"], case["version"])  # ① 푼 사례 연결
        for item in body.questions:  # ②③④ 질문·설명·피드백
            writers = None if item.written_by is None else [w.model_dump() for w in item.written_by]  # 모델 → 딕셔너리 (learn.py는 딕셔너리를 받는다)
            add_question(record, item.question, item.answer, item.feedback, writers)
        for help_id in body.opened_helps:  # ④ 연 도움 (사례에 없는 ID면 open_help가 거부)
            open_help(record, help_id, case)
        exercise = body.exercise
        set_exercise(record, exercise.task, exercise.expected, exercise.result, exercise.note)  # ⑤ 응용 과제
        for question in body.open_questions:  # 아직 모르는 것
            add_open_question(record, question)
    except ValueError as e:
        # learn.py의 오류 문장은 입력값·경로를 넣지 않은 정해 둔 한국어 문장이라 그대로 알려 준다
        raise HTTPException(status_code=400, detail=str(e))

    # 3. 저장: 성공하면 save_record가 record에 revision 1을 붙인다
    try:
        save_record(db, user.id, record)
    except DuplicateRecordError:  # 새 UUID라 실제로는 거의 생기지 않지만 0013 표대로 409
        raise HTTPException(status_code=409, detail="중복 ID입니다. 이미 저장된 기록입니다.")
    return record


# ---------------------------------------------------------------
# POST /api/records/{record_id}/reviews: 저장된 기록 한 건에 복습 결과 한 건을 덧붙인다 (0017 발표 준비, AI 작성)
# 큰 흐름: 주소의 ID 검사(UUID, 실패하면 422) + 본문 검사(Pydantic, 실패하면 422)
#        → 내 기록에서 그 기록 찾기 → learn.add_review로 규칙 검사·덧붙이기 → store.update_record로 저장
# "추가만" 한다 (0013, 0017 5항): 화면은 day·result만 보내고, 기록 전체나 지난 복습을 보낼 방법이 없다.
# 학습 규칙(같은 차수 완료 결과 한 건, skip은 완료가 아님, 완료 뒤 skip 금지)은 add_review만 쓴다.
# ---------------------------------------------------------------
@app.post(
    "/api/records/{record_id}/reviews",
    status_code=201,  # 성공하면 201(복습 결과 한 건이 새로 생김)
    responses={  # /docs에 실패 응답도 보여 준다
        400: {"description": "학습 규칙 위반 (이미 완료(pass/fail)한 차수에 다시 제출, 완료 뒤 skip 등)"},
        404: {"description": "주소의 ID와 같은 내 기록이 없음"},
        409: {"description": "화면이 읽은 뒤, 또는 처리하는 사이 기록이 다른 요청으로 바뀜(0011)"},
        500: {"description": "저장된 기록을 읽을 수 없음"},
    },
    summary="복습 결과 덧붙이기",
    description="저장된 기록 한 건의 reviews 끝에 복습 결과 한 건을 덧붙이고, 바뀐 기록 전체를 돌려준다. "
                "done_at(복습한 시각)은 서버가 정한다. 기록 전체나 지난 복습을 바꾸는 방법은 없다.",
)
def create_review(
    body: NewReviewRequest,  # 본문: {"day": 1, "result": "pass"}
    record_id: uuid.UUID = ApiPath(description="복습 결과를 붙일 기록의 ID (UUID)"),  # UUID가 아니면 FastAPI가 422로 거부한다
    if_match: str | None = Header(default=None, description='화면이 읽은 기록의 수정 번호. 예: "1"'),
    user=Depends(saving_user),
    db=Depends(get_db),
):  # DB를 기다리는 함수라서 async 없이 def (0013)
    # 1. 기록 찾기: 이번에 읽은 사본(과 그 revision)으로 수정한다
    try:
        record = load_record(db, user.id, str(record_id))  # UUID → 소문자 표준 문자열 (저장된 id와 같은 모양)
    except RecordFileError:  # 기록이 손상되어 있으면 아무것도 쓰지 않는다 (0014)
        raise HTTPException(status_code=500, detail=DAMAGED_DETAIL)
    if record is None:
        raise HTTPException(status_code=404, detail=RECORD_UNKNOWN_DETAIL)
    # 화면이 읽은 뒤 다른 탭이나 기기에서 기록을 바꿨으면, 규칙을 검사하기 전에 충돌로 알린다 (0011, 0025)
    if if_match is not None and if_match != f'"{record.get("revision", 0)}"':
        raise HTTPException(status_code=409, detail=RECORD_CONFLICT_DETAIL)
    if not isinstance(record.get("reviews"), list):  # 복습 칸이 없는 기록에 칸을 새로 만들어 채우지 않는다 (MVP 4.4)
        raise HTTPException(status_code=400, detail=REVIEWS_MISSING_DETAIL)

    # 2. 규칙 검사와 덧붙이기: 규칙 위반이면 add_review가 ValueError를 내고 record를 바꾸지 않는다
    try:
        add_review(record, body.day, body.result)  # done_at은 여기서 서버 시계로 생긴다
    except ValueError as e:
        # learn.py의 오류 문장은 입력값·경로를 넣지 않은 정해 둔 한국어 문장이라 그대로 알려 준다
        raise HTTPException(status_code=400, detail=str(e))

    # 3. 저장: 1에서 읽은 revision이 아직 최신일 때만 쓴다 (0011). 성공하면 record의 revision이 1 늘어난다
    try:
        update_record(db, user.id, record)
    except RecordConflictError:  # 읽은 뒤 다른 요청이 먼저 저장했다. 옛 사본으로 덮어쓰지 않는다
        raise HTTPException(status_code=409, detail=RECORD_CONFLICT_DETAIL)
    except RecordNotFoundError:  # 읽은 뒤 기록이 지워졌다 (거의 없음)
        raise HTTPException(status_code=404, detail=RECORD_UNKNOWN_DETAIL)
    return record
