# ============================================================
# 운영용 명령 모음 (DB 7단계, AI 작성: Claude)
#
#   uv run python -m prometheus_mind.maintenance purge
#     → 탈퇴 요청 뒤 7일이 지난 계정과, 기간이 끝난 로그인·인증 기록을 지운다 (0019 3항, 0025)
#   uv run python -m prometheus_mind.maintenance make-admin 이메일 "이유"
#   uv run python -m prometheus_mind.maintenance remove-admin 이메일 "이유"
#     → 관리자 지정·해제 (8단계, 0019 4항). API로는 할 수 없고 서버에서 이 명령으로만 한다. 감사 로그에 남는다
#   uv run python -m prometheus_mind.maintenance import-records 이메일 폴더 [--apply]
#     → 폴더의 records.json·attempts.json을 그 계정으로 옮긴다 (0024 4항). --apply가 없으면 미리 보기만 한다
#   uv run python -m prometheus_mind.maintenance test-mail 이메일
#     → Gmail 설정이 맞는지 확인 메일을 한 통 보낸다. DB는 쓰지 않는다
#
# 지금은 손으로 실행한다. 배포하면 서버가 하루 한 번 자동으로 실행하게 한다 (예: cron).
# ============================================================

import os
import smtplib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from prometheus_mind import mail
from prometheus_mind.auth_config import AuthConfigError, load_auth_config
from prometheus_mind.db import make_engine
from prometheus_mind.accounts import AccountError, normalize_email, purge_deleted_users
from prometheus_mind.import_records import ImportRecordsError, import_folder
from prometheus_mind.store import RecordFileError
from prometheus_mind.tables import (
    AuthChallenge, EmailSendLog, EmailVerificationCode, EmailVerificationFailure, LoginFailure, User, UserSession,
)
from prometheus_mind.admin import set_role_by_cli, AdminError, ROLE_ADMIN, ROLE_USER

SEND_LOG_DAYS = timedelta(days=30)  # 메일 발송 기록(이메일·IP)을 보관하는 기간. 문제를 추적할 만큼만 둔다 (0025)

USAGE = "\n".join([
    "사용법:",
    "  uv run python -m prometheus_mind.maintenance purge",
    '  uv run python -m prometheus_mind.maintenance make-admin 이메일 "이유"',
    '  uv run python -m prometheus_mind.maintenance remove-admin 이메일 "이유"',
    "  uv run python -m prometheus_mind.maintenance import-records 이메일 폴더 [--apply]",
    "  uv run python -m prometheus_mind.maintenance test-mail 이메일",
])


# engine을 받을 수 있게 한 이유: 테스트에서 임시 SQLite를 넘기려고 (평소에는 .env를 읽어 MySQL)
def main(argv, engine=None):
    command = argv[0] if argv else None
    if command == "test-mail" and len(argv) == 2:
        return _test_mail(argv[1])
    if not ((command == "purge" and len(argv) == 1) or (command in ("make-admin", "remove-admin") and len(argv) == 3)
            or (command == "import-records" and (len(argv) == 3 or (len(argv) == 4 and argv[3] == "--apply")))):
        print(USAGE)
        return 2  # 2 = 사용법이 틀림 (명령줄 프로그램의 관례)
    if engine is None:
        load_dotenv(Path(__file__).parent.parent / ".env")  # 직접 실행할 때만 .env를 읽는다
        engine = make_engine()
    with Session(engine) as session:
        if command == "purge":
            count = purge_deleted_users(session)
            print(f"유예가 끝난 탈퇴 계정 {count}개를 완전히 지웠습니다.")
            print(f"기간이 끝난 로그인·인증 기록 {delete_expired(session)}줄을 지웠습니다.")
            return 0
        if command == "import-records":
            return _import(session, argv[1], argv[2], apply=len(argv) == 4)
        email, reason = argv[1], argv[2]
        role = ROLE_ADMIN if command == "make-admin" else ROLE_USER
        try:
            user = set_role_by_cli(session, email, role, reason)
        except AdminError as error:
            print(f"실패: {error}")
            return 1  # 1 = 실행했지만 실패
        print(f"{user.email}의 역할을 {user.role}(으)로 바꿨습니다. (감사 로그에 기록됨)")
        return 0



# 더 쓸 일이 없는 기록을 지운다. 이메일과 IP가 필요 이상으로 쌓이지 않게 한다 (0025)
def delete_expired(session, now=None):
    now = now or datetime.now(timezone.utc)
    yesterday = now - timedelta(days=1)  # 실패 횟수와 발송 제한은 최대 24시간을 센다
    old_challenges = select(AuthChallenge.id).where(AuthChallenge.expires_at <= yesterday)
    count = 0
    for statement in (
        delete(UserSession).where(UserSession.expires_at <= now),
        delete(EmailVerificationCode).where(EmailVerificationCode.challenge_id.in_(old_challenges)),  # 임시 권한보다 먼저
        delete(AuthChallenge).where(AuthChallenge.expires_at <= yesterday),
        delete(EmailVerificationFailure).where(EmailVerificationFailure.first_failed_at <= yesterday),
        delete(LoginFailure).where(LoginFailure.first_failed_at <= yesterday),
        delete(EmailSendLog).where(EmailSendLog.created_at <= now - SEND_LOG_DAYS),
    ):
        count += session.execute(statement.execution_options(synchronize_session=False)).rowcount
    session.commit()
    return count


def _test_mail(recipient):
    load_dotenv(Path(__file__).parent.parent / ".env")
    try:
        # 개발 환경에서도 터미널이 아니라 진짜 Gmail로 보낸다
        config = load_auth_config({**os.environ, "PROMETHEUS_ENV": "development", "PROMETHEUS_MAIL_DELIVERY": "gmail"})
        mail.send_test(config, recipient)
    except (AuthConfigError, ValueError) as error:
        print(f"실패: {error}")
        return 1
    except mail.MailDeliveryError as error:
        # 원인의 종류만 알려 준다. 주소나 비밀번호가 들어 있을 수 있는 자세한 내용은 내보내지 않는다
        wrong = isinstance(error.__context__, smtplib.SMTPAuthenticationError)
        print("실패: Gmail 주소나 앱 비밀번호가 맞지 않습니다." if wrong
              else f"실패: Gmail에 보내지 못했습니다 ({type(error.__context__).__name__}).")
        return 1
    print("확인 메일을 보냈습니다. 메일함과 스팸함을 확인하세요.")
    return 0


def _import(session, email, folder, apply):
    try:
        user = session.scalar(select(User).where(User.email == normalize_email(email)))
        if user is None:
            print("실패: 그 이메일의 계정이 없습니다.")
            return 1
        counts = import_folder(session, user.id, folder, apply=apply)
    except (AccountError, ImportRecordsError, RecordFileError) as error:  # 정해 둔 문장만 있어 기록 내용이 나오지 않는다
        print(f"실패: {error} 아무것도 저장하지 않았습니다.")
        return 1
    for kind, states in counts.items():
        print(f"{kind}: " + (", ".join(f"{state} {count}건" for state, count in states.items()) or "없음"))
    print("새 기록을 저장했습니다." if apply else "미리 보기입니다. 실제로 옮기려면 끝에 --apply를 붙이세요.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))  # sys.argv[1:]: 명령 뒤에 붙인 단어들 (예: ["purge"])
