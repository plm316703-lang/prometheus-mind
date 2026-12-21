# ============================================================
# 운영용 명령 모음 (DB 7단계, AI 작성: Claude)
#
#   uv run python -m prometheus_mind.maintenance purge
#     → 탈퇴 요청 뒤 7일이 지난 계정을 완전히 지운다 (0019 3항)
#   uv run python -m prometheus_mind.maintenance make-admin 이메일 "이유"
#   uv run python -m prometheus_mind.maintenance remove-admin 이메일 "이유"
#     → 관리자 지정·해제 (8단계, 0019 4항). API로는 할 수 없고 서버에서 이 명령으로만 한다. 감사 로그에 남는다
#
# 지금은 손으로 실행한다. 배포하면 서버가 하루 한 번 자동으로 실행하게 한다 (예: cron).
# ============================================================

import sys
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy.orm import Session
from prometheus_mind.db import make_engine
from prometheus_mind.accounts import purge_deleted_users
from prometheus_mind.admin import set_role_by_cli, AdminError, ROLE_ADMIN, ROLE_USER

USAGE = "\n".join([
    "사용법:",
    "  uv run python -m prometheus_mind.maintenance purge",
    '  uv run python -m prometheus_mind.maintenance make-admin 이메일 "이유"',
    '  uv run python -m prometheus_mind.maintenance remove-admin 이메일 "이유"',
])


# engine을 받을 수 있게 한 이유: 테스트에서 임시 SQLite를 넘기려고 (평소에는 .env를 읽어 MySQL)
def main(argv, engine=None):
    command = argv[0] if argv else None
    if not ((command == "purge" and len(argv) == 1) or (command in ("make-admin", "remove-admin") and len(argv) == 3)):
        print(USAGE)
        return 2  # 2 = 사용법이 틀림 (명령줄 프로그램의 관례)
    if engine is None:
        load_dotenv(Path(__file__).parent.parent / ".env")  # 직접 실행할 때만 .env를 읽는다
        engine = make_engine()
    with Session(engine) as session:
        if command == "purge":
            count = purge_deleted_users(session)
            print(f"유예가 끝난 탈퇴 계정 {count}개를 완전히 지웠습니다.")
            return 0
        email, reason = argv[1], argv[2]
        role = ROLE_ADMIN if command == "make-admin" else ROLE_USER
        try:
            user = set_role_by_cli(session, email, role, reason)
        except AdminError as error:
            print(f"실패: {error}")
            return 1  # 1 = 실행했지만 실패
        print(f"{user.email}의 역할을 {user.role}(으)로 바꿨습니다. (감사 로그에 기록됨)")
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))  # sys.argv[1:]: 명령 뒤에 붙인 단어들 (예: ["purge"])
