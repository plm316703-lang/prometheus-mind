# ============================================================
# DB 표 설계도 (DB 3단계, AI 작성: Claude)
#
# 이 파일은 "표가 어떻게 생겼는지"를 파이썬 클래스로 적어 둔 설계도다.
#   클래스 하나 = 표 하나, 클래스 안의 칸(mapped_column) 하나 = 표의 열 하나
#
# 주의: 이 파일을 고친다고 DB의 표가 바로 바뀌지 않는다.
#   실제 표를 만들고 바꾸는 일은 alembic/versions/의 마이그레이션 파일이 한다.
#   설계도(이 파일)와 마이그레이션이 같은 모양인지는 tests/test_migrations.py가 확인한다.
#
# 이름이 models.py가 아닌 이유: models.py는 이미 API 요청·응답 모양(Pydantic)에 쓰고 있다.
# ============================================================

import uuid  # 겹치지 않는 ID를 만드는 도구 (0001: 기록 ID는 UUID)
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


# 모든 표 클래스의 부모. SQLAlchemy가 이 부모를 보고 "이 프로젝트의 표 목록"을 모은다 (Base.metadata)
class Base(DeclarativeBase):
    pass


# 새 ID를 만든다. 문자열로 저장하는 이유: MySQL·SQLite 어디서나 같은 모양(36글자)으로 보이게
def _new_id():
    return str(uuid.uuid4())


# 지금 시각(UTC 기준). 서버가 어느 나라에 있든 같은 기준으로 저장하고, 보여 줄 때 한국 시간으로 바꾼다
def _utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"  # DB에 생기는 실제 표 이름
    # 같은 이메일로 두 번 가입할 수 없다 (DB가 직접 막아 준다). 마이그레이션 0001과 같은 이름을 붙인다
    __table_args__ = (UniqueConstraint("email", name="uq_users_email"),)

    # Mapped[str]: 파이썬에서는 str로 다룬다 / String(36): DB에서는 최대 36글자 문자열 칸
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)  # primary_key: 행마다 다른 값, 이 값으로 행을 찾는다

    # 254: 이메일 주소의 표준 최대 길이 / nullable=False: 빈칸(NULL) 금지
    email: Mapped[str] = mapped_column(String(254), nullable=False)

    # 비밀번호 "원문"이 아니라 해시(되돌릴 수 없게 섞은 값)를 저장할 칸. 해시 만들기는 4단계에서
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    # 가입한 시각을 서버가 채운다. 항상 UTC로 저장한다는 약속을 지킨다
    # (주의: MySQL의 DATETIME은 시간대를 함께 저장하지 않는다. 그래서 읽어 오면 시간대 없는 시각이 되고, 그 값은 UTC로 해석한다)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    # print(user) 했을 때 보이는 모양. 비밀번호 해시는 일부러 빼 둔다 (로그에 남지 않게)
    def __repr__(self):
        return f"User(id={self.id!r}, email={self.email!r})"
