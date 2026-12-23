"""모든 요청에 똑같이 적용하는 보호 장치 (0025, AI 작성: Claude, 개발자 검토 전).

1. SecurityMiddleware: 너무 큰 요청을 거부하고, 개인 데이터 응답을 브라우저나 중간 서버가 보관하지 않게 한다
2. RateLimit: 계정 하나가 짧은 시간에 너무 많이 요청하면 거부한다
"""
import time
from collections import defaultdict, deque
from threading import Lock

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse

MAX_BODY = 512 * 1024  # 요청 하나의 최대 크기 (512KB). 긴 코드와 설명을 담은 단원 시도도 충분히 들어간다
DOC_PATHS = ("/docs", "/redoc", "/openapi.json")


class SecurityMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def protected_send(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"  # 브라우저가 JSON을 다른 종류로 추측해 실행하지 않게
                headers["Cache-Control"] = "no-store"          # 로그아웃 뒤나 공용 컴퓨터에 기록이 남지 않게
            await send(message)

        def refuse(status, code, detail):
            return JSONResponse({"code": code, "detail": detail}, status_code=status)(scope, receive, protected_send)

        config = getattr(scope["app"].state, "auth_config", None)
        if config and config.environment == "production" and scope["path"].startswith(DOC_PATHS):
            return await refuse(404, "NOT_FOUND", "Not Found")

        # 본문을 한도까지만 미리 읽는다. 크기를 속이거나 알리지 않은 요청도 실제로 받은 양으로 막는다
        messages, size = [], 0
        while True:
            message = await receive()
            messages.append(message)
            size += len(message.get("body", b""))
            if size > MAX_BODY:
                return await refuse(413, "REQUEST_TOO_LARGE", "보낸 내용이 너무 큽니다.")
            if message["type"] != "http.request" or not message.get("more_body"):
                break
        waiting = iter(messages)

        async def replay():  # 읽어 둔 본문을 차례로 넘기고, 그 뒤에는 진짜 연결을 기다린다 (튜터의 취소 확인)
            message = next(waiting, None)
            return message if message is not None else await receive()

        await self.app(scope, replay, protected_send)


class RateLimit:
    """최근 seconds초 안에 count번까지만 허용한다. 서버 메모리에 세므로 서버 프로세스는 하나로 실행한다."""

    def __init__(self, count, seconds):
        self.count, self.seconds = count, seconds
        self._times = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key, now=None):
        now = time.monotonic() if now is None else now
        with self._lock:
            times = self._times[key]
            while times and now - times[0] >= self.seconds:  # 기간이 지난 요청은 잊는다
                times.popleft()
            if len(times) >= self.count:
                return False
            times.append(now)
            return True
