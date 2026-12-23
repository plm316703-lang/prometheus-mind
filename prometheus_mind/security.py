"""모든 요청에 똑같이 적용하는 보호 장치 (0025, AI 작성: Claude, 개발자 검토 전).

1. SecurityMiddleware: 너무 큰 요청을 거부하고, 개인 데이터 응답을 브라우저나 중간 서버가 보관하지 않게 한다
2. RateLimit: 계정 하나가 짧은 시간에 너무 많이 요청하면 거부한다
"""
import ipaddress
import time
from collections import defaultdict, deque
from threading import Lock

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse

MAX_BODY = 512 * 1024  # 요청 하나의 최대 크기 (512KB). 긴 코드와 설명을 담은 단원 시도도 충분히 들어간다
MAX_KEYS = 10_000  # 횟수를 기억하는 계정·IP 수가 이만큼 되면 지난 것을 비운다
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
        """아직 한도 안이면 한 번 세고 True."""
        now = time.monotonic() if now is None else now
        with self._lock:
            if self._full(key, now):
                return False
            if len(self._times) >= MAX_KEYS:  # IP를 바꿔 가며 보내도 메모리가 끝없이 늘지 않게 지난 것을 비운다
                for old in [k for k, times in self._times.items() if now - times[-1] >= self.seconds]:
                    del self._times[old]
                if len(self._times) >= MAX_KEYS:  # 모두 최근 것이면 먼저 들어온 것부터 비워 상한을 지킨다
                    for old in list(self._times)[:max(1, MAX_KEYS // 10)]:
                        del self._times[old]
            self._times[key].append(now)
            return True

    def blocked(self, key, now=None):
        """세지 않고 한도를 채웠는지만 본다."""
        with self._lock:
            return self._full(key, time.monotonic() if now is None else now)

    def _full(self, key, now):
        times = self._times.get(key)
        while times and now - times[0] >= self.seconds:  # 기간이 지난 요청은 잊는다
            times.popleft()
        if times is not None and not times:
            del self._times[key]
        return bool(times) and len(times) >= self.count


def ip_key(address):
    """IPv6는 한 사람이 주소를 아주 많이 바꿔 쓸 수 있어 앞 64비트가 같으면 같은 곳으로 센다."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    return str(ipaddress.ip_network((ip, 64), strict=False)) if ip.version == 6 else address
