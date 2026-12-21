# ============================================================
# 운영용 명령 모음 (DB 7단계, AI 작성: Claude)
#
#   uv run python -m prometheus_mind.maintenance purge
#     → 탈퇴 요청 뒤 7일이 지난 계정을 완전히 지운다 (0019 3항)
#
# 지금은 손으로 실행한다. 배포하면 서버가 하루 한 번 자동으로 실행하게 한다 (예: cron).
# ============================================================

import sys
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy.orm import Session
from prometheus_mind.db import make_engine
from prometheus_mind.accounts import purge_deleted_users


def main(argv):
    if argv != ["purge"]:
        print("사용법: uv run python -m prometheus_mind.maintenance purge")
        return 2  # 2 = 사용법이 틀림 (명령줄 프로그램의 관례)
    load_dotenv(Path(__file__).parent.parent / ".env")  # 직접 실행할 때만 .env를 읽는다 (테스트는 main을 부르지 않음)
    with Session(make_engine()) as session:
        count = purge_deleted_users(session)
    print(f"유예가 끝난 탈퇴 계정 {count}개를 완전히 지웠습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))  # sys.argv[1:]: 명령 뒤에 붙인 단어들 (예: ["purge"])
