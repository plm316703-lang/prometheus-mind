from fastapi.testclient import TestClient  # 서버를 띄우지 않고 app에 요청을 보내는 도구
from prometheus_mind.api import app  # 시험할 API


client = TestClient(app)  # app에 요청을 보낼 시험용 클라이언트를 만든다


def test_health_returns_ok():  # /api/health가 정상 응답을 주는지 확인한다
    response = client.get("/api/health")  # GET 요청을 보내고 결과를 받는다
    assert response.status_code == 200  # 성공(200)인지 확인한다
    assert response.json() == {"status": "ok"}  # 돌려준 내용이 맞는지 확인한다