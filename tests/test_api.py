from fastapi.testclient import TestClient  # 서버를 띄우지 않고 app에 요청을 보내는 도구
from prometheus_mind.api import app, load_env  # 시험할 API
import os


client = TestClient(app)  # app에 요청을 보낼 시험용 클라이언트를 만든다


def test_health_returns_ok():  # /api/health가 정상 응답을 주는지 확인한다
    response = client.get("/api/health")  # GET 요청을 보내고 결과를 받는다
    assert response.status_code == 200  # 성공(200)인지 확인한다
    assert response.json() == {"status": "ok"}  # 돌려준 내용이 맞는지 확인한다

# 환경 변수가 이미 있으면 .env 값이 그것을 덮어쓰지 않는지 확인한다 (0013: 이미 설정된 환경 변수가 우선)
def test_load_env_keeps_existing_env_var(tmp_path, monkeypatch):
    emd =tmp_path / ".env"                      # 임시 폴더 안에 가짜 .env 경로를 만든다
    emd.write_text("PROMETHEUS_DATA_DIR=from_file", encoding="utf-8")   # 1. 그 파일에 from_file 값을 적는다 (메모장은 아직 그대로)
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", "from_env")               # 2. 메모장(환경 변수)에 from_env를 먼저 적어 둔다
    load_env(emd)                                                       # 3. 가짜 .env를 읽게 한다 (이미 있는 값은 덮어쓰지 않아야 함)
    assert os.environ["PROMETHEUS_DATA_DIR"] == "from_env"              # 4. 메모장에 from_env가 그대로 남아 있는지 확인한다
                                                                        # 테스트가 끝나면 monkeypatch가 환경 변수를 원래 상태로 되돌린다 (5)

# 환경 변수가 없으면 .env값이 들어가는지 
def test_load_env_reads_file_when_env_ver_missing(tmp_path, monkeypatch):
    emd = tmp_path / ".env"
    emd.write_text("PROMETHEUS_DATA_DIR=from_file", encoding="utf-8")   # 1. 그 파일에 from_file 값을 적는다 (메모장은 아직 그대로)
    monkeypatch.setenv("PROMETHEUS_DATA_DIR", "placeholder")    # 2. monkeypatch가 원래 상태를 기억하게 한다 (끝나면 되돌리기 위해)
    monkeypatch.delenv("PROMETHEUS_DATA_DIR")                   # 2. 그다음 환경 변수를 지운다
    load_env(emd)                                               # 3. 가짜 .env를 읽게 한다 (이미 있는 값은 덮어쓰지 않아야 함)
    assert os.environ["PROMETHEUS_DATA_DIR"] == "from_file"     # 4. 메모장에 from_file가 그대로 남아 있는지 확인한다