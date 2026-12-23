# 배포용 이미지 (AI 작성: Claude, 개발자 검토 전). 만들 때: docker compose -f deploy/compose.yml build
# 이미지 두 개를 만든다: api(Python 서버)와 web(화면 파일 + HTTPS를 맡는 Caddy)

# 1. 화면을 브라우저가 읽을 파일로 만든다. 이 단계의 도구는 최종 이미지에 남지 않는다
FROM node:24-slim AS web-build
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY content /app/content
COPY cases /app/cases
COPY web ./
RUN npm run build

# 2. 화면 파일을 보여 주고 /api 요청을 api로 넘긴다
FROM caddy:2-alpine AS web
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=web-build /app/web/dist /srv

# 3. Python 서버
FROM python:3.12-slim AS api
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY alembic.ini ./
COPY alembic ./alembic
COPY cases ./cases
COPY content ./content
COPY prometheus_mind ./prometheus_mind
RUN useradd --no-create-home app
USER app
# TZ: 오늘의 복습을 한국 날짜로 정한다 (0024)
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TZ=Asia/Seoul
# --workers를 쓰지 않는다: 요청 횟수를 서버 메모리에 세므로 프로세스는 하나여야 한다 (0025)
# --proxy-headers: Caddy가 알려 준 실제 접속 IP를 쓴다. api는 밖으로 포트를 열지 않아 Caddy만 접속한다
CMD ["uvicorn", "prometheus_mind.api:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
