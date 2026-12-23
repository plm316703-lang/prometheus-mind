#!/usr/bin/env bash
# ============================================================
# 한 줄 실행
#   ./run.sh               내 계정으로 실행 (기록은 MySQL. 먼저 docker compose up -d, uv run alembic upgrade head)
#   ./run.sh --demo        시연용 기록으로 실행 (demo_data/ 폴더, 이전 시연 기록을 그대로 이어 씀)
#   ./run.sh --demo-reset  시연용 기록을 demo/의 기록으로 처음 상태로 되돌리고 실행
#   ./run.sh --remote      다른 네트워크의 내 기기에서 접속할 때 (--demo와 함께 쓸 수 있음, Tailscale 필요)
#
# 큰 흐름
#   1. 옵션·프로그램 확인 → 2. 포트(8000, 5173)가 비어 있는지 확인 → 3. 의존성 설치
#   → 4. 끄기 준비(정리 방법을 먼저 정해 둔다) → 기록 폴더 정하기(같은 폴더 중복 실행 거부,
#        시연 기록 복사는 앞의 검사를 모두 통과한 뒤에만, --demo-reset은 사본을 두었다가 실패하면 되돌림)
#   → 5. API 켜기 → API가 "이 스크립트가 켠 것"인지 확인(lsof로 프로세스 번호 비교) → 그다음 화면 켜기
#   → 6. 화면도 같은 방법으로 확인한 뒤에 주소 출력
#   → 6-1. LM Studio가 있으면 로컬 AI를 뒤에서 켠다 (없거나 실패해도 앱은 그대로 켜진다)
#   → 7. Ctrl+C를 누르면 이 스크립트가 켠 프로세스만 끈다
# 다른 사람이(또는 다른 창에서) 켠 서버는 절대 건드리지 않는다.
# ============================================================

set -euo pipefail  # 오류가 나면 멈추고, 없는 변수를 쓰면 멈춘다

# 스크립트가 있는 폴더(저장소 맨 위)로 이동한다. 어디서 실행해도 같은 결과가 나오게.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

# 포트: 보통은 바꿀 일이 없다. 테스트가 다른 포트로 실행할 수 있게 환경 변수로 열어 둔다.
# 화면(Vite)의 /api 프록시도 PROMETHEUS_API_PORT를 따라가므로 두 서버가 항상 짝이 맞는다 (web/vite.config.ts).
API_PORT="${PROMETHEUS_API_PORT:-8000}"
WEB_PORT="${PROMETHEUS_WEB_PORT:-5173}"
# 시연 기록 폴더: 보통은 demo_data/. 테스트가 저장소 밖 임시 폴더를 쓰도록 환경 변수로 열어 둔다.
DEMO_DIR="${PROMETHEUS_DEMO_DATA_DIR:-$ROOT/demo_data}"

# --- 1. 옵션 읽기 ---------------------------------------------
MODE=normal
REMOTE=0
for option in "$@"; do
  case "$option" in
    --demo) MODE=demo ;;                # 시연: demo_data/에 이미 기록이 있으면 그대로 쓴다
    --demo-reset) MODE=demo-reset ;;    # 시연: demo_data/를 처음 상태로 되돌린 뒤 실행
    --remote) REMOTE=1 ;;               # 원격: 개발 서버 대신 완성된 화면만 보여 준다
    -h|--help)
      echo "사용법: ./run.sh [--demo | --demo-reset] [--remote]"
      echo "  (옵션 없음)    MySQL에 계정별로 기록을 저장하며 실행"
      echo "  --demo         demo_data/ 폴더로 시연. 처음이면 demo/의 기록을 복사하고, 이미 있으면 그대로 이어 씀"
      echo "  --demo-reset   시연 기록과 단원 시도를 처음 상태로 되돌린 뒤 실행"
      echo "  --remote       다른 네트워크의 내 기기에서 Tailscale로 접속할 수 있게 실행"
      exit 0 ;;
    *) echo "❌ 모르는 옵션입니다: $option  (./run.sh --help 참고)"; exit 1 ;;
  esac
done

for port in "$API_PORT" "$WEB_PORT"; do
  case "$port" in
    ''|*[!0-9]*) echo "❌ 포트 번호가 올바르지 않습니다: '$port'"; exit 1 ;;
  esac
  if [ "$port" -lt 1024 ] || [ "$port" -gt 65535 ]; then
    echo "❌ 포트 번호는 1024~65535 사이여야 합니다: $port"; exit 1
  fi
done
if [ "$API_PORT" = "$WEB_PORT" ]; then
  echo "❌ API 포트와 화면 포트가 같습니다: $API_PORT"; exit 1
fi

# --- 2. 필요한 프로그램이 있는지 확인 ---------------------------
if ! command -v uv >/dev/null 2>&1; then
  echo "❌ uv가 없습니다. 설치 방법: https://docs.astral.sh/uv/getting-started/installation/"
  echo "   (Mac: brew install uv)"
  exit 1
fi
if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "❌ Node.js(node, npm)가 없습니다. 22 버전을 설치하세요: https://nodejs.org/"
  echo "   (Mac: brew install node@22)"
  exit 1
fi
if ! command -v curl >/dev/null 2>&1; then
  echo "❌ curl이 없습니다. 서버가 켜졌는지 확인할 때 필요합니다."
  exit 1
fi
# lsof: "포트를 듣고 있는 프로그램이 이 스크립트가 켠 것인지" 확인하는 도구. 없으면 확인할 수 없으므로 켜지 않는다.
if ! command -v lsof >/dev/null 2>&1; then
  echo "❌ lsof가 없습니다. 포트를 쓰는 프로그램이 이 스크립트가 켠 서버인지 확인할 때 필요합니다."
  echo "   설치: Ubuntu/Debian/Codespaces는 sudo apt-get install -y lsof, Mac은 기본으로 들어 있습니다."
  exit 1
fi

# --- 포트 검사 도구 ----------------------------------------------
# 그 포트에서 듣고 있는(LISTEN) 프로세스 번호들 (lsof는 위에서 있는지 확인했다)
listener_pids() {
  lsof -nP -t -iTCP:"$1" -sTCP:LISTEN 2>/dev/null || true
}

# 누군가 그 포트를 쓰고 있으면 0(참). IPv4(127.0.0.1)와 IPv6(::1) 양쪽에 접속을 시도해 본다.
port_busy() {
  if [ -n "$(listener_pids "$1")" ]; then
    return 0
  fi
  node -e '
    const net = require("net");
    const port = Number(process.argv[1]);
    let left = 2, busy = false;
    for (const host of ["127.0.0.1", "::1"]) {
      const s = net.connect({ port, host });
      let settled = false;
      const done = (ok) => {                 // 소켓마다 한 번만 센다
        if (settled) return; settled = true;
        if (ok) busy = true;
        s.destroy();
        if (--left === 0) process.exit(busy ? 0 : 1);
      };
      s.setTimeout(1000);
      s.once("connect", () => done(true));
      s.once("error", () => done(false));
      s.once("timeout", () => done(false));
    }' "$1"
}

# 프로세스 번호 하나와 그 자식·손자 번호를 모두 출력한다 (npm → sh → node(vite)처럼 여러 단계로 실행되기 때문)
tree_pids() {
  local pid="$1" child
  echo "$pid"
  for child in $(pgrep -P "$pid" 2>/dev/null); do
    tree_pids "$child"
  done
}

# --- 3. 포트가 비어 있는지 확인 (이미 켜진 서버가 있으면 멈춘다) ----
# 이미 켜진 서버에 붙으면 --demo인데 내 기록이 보이는 것처럼, 엉뚱한 기록을 보여 주거나 바꿀 수 있다.
for pair in "$API_PORT:API" "$WEB_PORT:화면"; do
  port="${pair%%:*}"; name="${pair#*:}"
  if port_busy "$port"; then
    echo "❌ ${port}번 포트($name)를 이미 다른 프로그램이 쓰고 있습니다."
    echo "   다른 터미널에서 켜 둔 run.sh나 서버가 있다면 그 창에서 Ctrl+C로 먼저 끄세요."
    echo "   (이 스크립트는 직접 켜지 않은 프로그램은 끄지 않습니다.)"
    exit 1
  fi
done

# --- 4. 의존성 설치 (처음 한 번, 또는 빠져 있거나 덜 깔렸을 때) ---------
echo "📦 Python 의존성 확인 (uv sync)"
if ! uv sync; then
  echo "❌ Python 의존성 설치(uv sync)에 실패했습니다. 인터넷 연결을 확인하고 다시 실행하세요."
  exit 1
fi
# npm ci는 설치를 끝까지 마쳐야 node_modules/.package-lock.json을 만든다.
# 이 파일이나 vite 실행 파일이 없으면(빈 폴더, 중간에 끊긴 설치) 다시 설치한다.
if [ ! -f web/node_modules/.package-lock.json ] || [ ! -e web/node_modules/.bin/vite ] \
   || [ web/package-lock.json -nt web/node_modules/.package-lock.json ]; then
  echo "📦 화면 의존성 설치 (npm ci)"
  if ! (cd web && npm ci); then
    echo "❌ 화면 의존성 설치(npm ci)에 실패했습니다. 인터넷 연결을 확인하고 다시 실행하세요."
    exit 1
  fi
fi

# --- 5. 끄기 준비: 이 스크립트가 켠 프로세스만 끈다 ----------------
# 기록 폴더를 손대기 전에 정리 방법부터 정해 둔다. 그래야 그다음 어디서 실패해도 아래 cleanup이 불린다.
API_PID=""
WEB_PID=""
WARM_PID=""
AI_PID=""        # 로컬 AI를 켜는 중인 프로세스
AI_STATE=""      # 이 실행이 켠 로컬 AI 목록 파일 (끌 때 여기 적힌 것만 끈다)
READY=0          # "준비 완료"를 알린 뒤에는 1
LOCK_DIR=""      # 이 실행이 잡은 기록 폴더 잠금 (같은 폴더를 두 run.sh가 함께 쓰지 않게, #59)
BACKUP_DIR=""    # --demo-reset 직전의 시연 기록 사본 (시작에 실패하면 되돌린다, #59)
KNOWN_PIDS=""    # 지금까지 본 이 스크립트의 프로세스들 "번호 시작시각" (부모가 강제로 죽어 고아가 된 자식도 끄기 위해, #60)

# 프로세스와 그 자식·손자까지 모두 끈다
kill_tree() {
  local pid
  for pid in $(tree_pids "$1"); do
    kill -TERM "$pid" 2>/dev/null || true
  done
}

# 프로세스가 시작된 시각. 번호가 같아도 시작 시각이 다르면 다른 프로그램이다 (번호 재사용 대비)
started_at() {
  ps -o lstart= -p "$1" 2>/dev/null || true
}

# API·화면 프로세스 묶음을 "번호<TAB>시작시각" 줄로 기억해 둔다 (새로 본 것만 더한다)
remember_pids() {
  local root pid
  for root in $API_PID $WEB_PID; do
    for pid in $(tree_pids "$root"); do
      if ! printf '%s\n' "$KNOWN_PIDS" | grep -q "^$pid	"; then
        KNOWN_PIDS="$KNOWN_PIDS$pid	$(started_at "$pid")
"
      fi
    done
  done
}

# 기억해 둔 프로세스 중 아직 살아 있고 시작 시각도 같은 것 (= 정말 우리가 켠 것)
still_ours() {
  local pid when
  printf '%s' "$KNOWN_PIDS" | while IFS='	' read -r pid when; do
    [ -n "$pid" ] || continue
    if kill -0 "$pid" 2>/dev/null && [ "$(started_at "$pid")" = "$when" ]; then
      echo "$pid"
    fi
  done
}

# 부모(npm 등)가 강제로 죽어 자식(vite 등)이 남았어도 끈다. 5초 안에 안 꺼지면 강제로 끈다
kill_known() {
  local pid i
  for pid in $(still_ours); do
    kill -TERM "$pid" 2>/dev/null || true
  done
  for i in $(seq 1 50); do
    [ -z "$(still_ours)" ] && return
    sleep 0.1
  done
  for pid in $(still_ours); do
    kill -KILL "$pid" 2>/dev/null || true
  done
}

# 시작하지 못했으면 --demo-reset 전의 시연 기록으로 되돌린다. 준비가 끝났으면 사본만 지운다
restore_demo_backup() {
  local f
  [ -n "$BACKUP_DIR" ] || return 0
  if [ "$READY" != 1 ]; then
    for f in records.json attempts.json demo.db; do
      if [ -f "$BACKUP_DIR/$f" ]; then
        cp -p "$BACKUP_DIR/$f" "$DEMO_DIR/$f"
      else
        rm -f "$DEMO_DIR/$f"  # 원래 없던 파일은 없는 상태로
      fi
    done
    echo "↩️  시작하지 못해 시연 기록을 초기화하기 전 상태로 되돌렸습니다"
  fi
  rm -rf "$BACKUP_DIR"
  BACKUP_DIR=""
}

# 이 실행이 켠 로컬 AI만 끈다. 사용자가 LM Studio에서 직접 켠 것은 목록에 없으므로 그대로 둔다
stop_local_ai() {
  [ -n "$AI_STATE" ] || return 0
  if [ -s "$AI_STATE" ]; then
    uv run --no-sync python -m prometheus_mind.lmstudio_server stop "$AI_STATE" || true
  fi
  rm -f "$AI_STATE"
  AI_STATE=""
}

cleanup() {
  trap - INT TERM EXIT  # 정리 중에 다시 불리지 않게 한다
  if [ -n "$API_PID$WEB_PID" ]; then
    echo ""
    echo "🛑 이 스크립트가 켠 서버를 끕니다..."
    remember_pids  # 끄기 직전의 자식들까지 기억한다
    # 예열은 먼저 끝날 수 있다. 아직 이 셸에서 실행 중일 때만 종료한다.
    if [ -n "$WARM_PID" ] && jobs -pr | grep -qx "$WARM_PID"; then
      kill_tree "$WARM_PID"
    fi
    for pid in $API_PID $WEB_PID; do
      kill_tree "$pid"
    done
    kill_known  # 부모가 먼저 죽어 위에서 못 찾은 고아 프로세스까지 (#60)
    # 로컬 AI를 아직 켜는 중이면 멈춘다 (그다음 stop_local_ai가 켜진 것까지 정리한다)
    if [ -n "$AI_PID" ] && jobs -pr | grep -qx "$AI_PID"; then
      kill_tree "$AI_PID"
    fi
    wait 2>/dev/null || true  # 모두 끝날 때까지 기다린다
    stop_local_ai
    echo "끝났습니다."
  fi
  restore_demo_backup
  if [ -n "$LOCK_DIR" ]; then
    rm -rf "$LOCK_DIR"
  fi
}
# Ctrl+C(INT)·종료 요청(TERM)·오류로 끝날 때(EXIT) 모두 정리한다. 종료 코드는 그대로 남긴다.
trap 'cleanup; exit 130' INT
trap 'cleanup; exit 143' TERM
trap 'status=$?; cleanup; exit $status' EXIT

# 기록 폴더 잠금: 같은 폴더를 쓰는 다른 run.sh가 살아 있으면 멈춘다 (포트가 달라도, #59)
# mkdir은 "이미 있으면 실패"가 한 번에 일어나서 두 실행이 동시에 잡을 수 없다
acquire_lock() {
  local dir="$1/.run.lock" owner
  if ! mkdir "$dir" 2>/dev/null; then
    owner="$(cat "$dir/pid" 2>/dev/null || true)"
    if [ -z "$owner" ] || kill -0 "$owner" 2>/dev/null; then
      echo "❌ 같은 기록 폴더($1)를 다른 run.sh${owner:+(프로세스 $owner)}가 쓰고 있습니다."
      echo "   그 창에서 Ctrl+C로 먼저 끄세요. 켜 둔 것이 없는데 이 안내가 나오면 $dir 폴더를 지우세요."
      exit 1
    fi
    # 주인이 이미 끝난 낡은 잠금 (컴퓨터가 꺼지는 등): 지우고 다시 잡는다
    rm -rf "$dir"
    if ! mkdir "$dir" 2>/dev/null; then
      echo "❌ 같은 기록 폴더($1)를 방금 다른 run.sh가 잡았습니다."
      exit 1
    fi
  fi
  echo $$ > "$dir/pid"
  LOCK_DIR="$dir"
}

# --- 6. 기록을 저장할 폴더 정하기 -------------------------------
# 앞의 검사(포트, 설치)를 모두 통과한 뒤에만 시연 기록을 복사한다. 실패한 실행이 시연 기록을 지우지 않게.
# --demo-reset은 초기화 전 기록을 사본으로 두었다가, 서버를 끝내 켜지 못하면 되돌린다 (#59).
# 개인 기록 폴더(my_data/)는 기본값으로 쓰지 않는다. local_data/, demo_data/는 .gitignore에 있어 커밋되지 않는다.
if [ "$MODE" = normal ]; then
  # 따로 지정하지 않으면 저장소 안의 local_data/ 를 쓴다
  PROMETHEUS_DATA_DIR="${PROMETHEUS_DATA_DIR:-$ROOT/local_data}"
else
  NORMAL_DIR="${PROMETHEUS_DATA_DIR:-$ROOT/local_data}"
  PROMETHEUS_DATA_DIR="$DEMO_DIR"
  # 개인 폴더와 시연 폴더가 같은 위치면 초기화를 막는다.
  mkdir -p "$PROMETHEUS_DATA_DIR"
  if [[ "$DEMO_DIR" -ef "$ROOT/local_data" || "$DEMO_DIR" -ef "$ROOT/my_data" ||
        "$DEMO_DIR" -ef "$NORMAL_DIR" ||
        -L "$DEMO_DIR/records.json" || -L "$DEMO_DIR/attempts.json" || -L "$DEMO_DIR/demo.db" ]]; then
    echo "❌ 별도의 시연 폴더를 지정하세요."
    exit 1
  fi
  acquire_lock "$DEMO_DIR"  # 다른 포트로 켠 run.sh가 같은 시연 폴더를 쓰고 있으면 여기서 멈춘다 (#59)
  if [ "$MODE" = demo-reset ]; then
    # 초기화 전 기록을 사본으로 남긴다. 서버를 켜지 못하면 cleanup이 이 사본으로 되돌린다 (#59)
    BACKUP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/prometheus-demo-backup.XXXXXX")"
    for f in records.json attempts.json demo.db; do
      if [ -f "$DEMO_DIR/$f" ]; then
        cp -p "$DEMO_DIR/$f" "$BACKUP_DIR/$f"
      fi
    done
    rm -f "$DEMO_DIR/attempts.json" "$DEMO_DIR/demo.db"
  fi
  if [ "$MODE" = demo-reset ] || [ ! -f "$PROMETHEUS_DATA_DIR/records.json" ]; then
    cp "$ROOT/demo/records.json" "$PROMETHEUS_DATA_DIR/records.json"
    cp "$ROOT/demo/attempts.json" "$PROMETHEUS_DATA_DIR/attempts.json"  # 단원 시도 (성장 화면에 보인다)
    echo "🎬 시연 기록을 처음 상태(demo/)로 준비했습니다"
  else
    echo "🎬 이전 시연 기록을 그대로 이어 씁니다 (처음 상태로 되돌리려면 ./run.sh --demo-reset)"
  fi
fi
mkdir -p "$PROMETHEUS_DATA_DIR"
export PROMETHEUS_DATA_DIR
if [ "$MODE" != normal ]; then
  # 시연은 실제 계정이 있는 MySQL 대신 시연 폴더의 SQLite 파일을 쓴다 (0024). Docker 없이도 켜진다
  export PROMETHEUS_DATABASE_URL="sqlite:///$(cd "$DEMO_DIR" && pwd)/demo.db"
  uv run --no-sync python -m prometheus_mind.demo "$DEMO_DIR"
fi
export PROMETHEUS_API_PORT="$API_PORT"  # web/vite.config.ts의 /api 프록시가 이 값을 읽는다

# 그 포트에서 듣는 프로세스가 "모두" 이 스크립트가 켠 프로세스(또는 그 자식)인지 확인한다.
# 0 = 모두 우리 것, 1 = 아직 아무도 없음(또는 lsof로 보이지 않음), 2 = 다른 프로그램이 하나라도 있음
owns_port() {
  local root="$1" port="$2" listeners ours pid
  listeners="$(listener_pids "$port")"
  if [ -z "$listeners" ]; then
    return 1
  fi
  ours="$(tree_pids "$root")"
  for pid in $listeners; do
    if ! echo "$ours" | grep -qx "$pid"; then
      return 2  # 우리 것이 아닌 프로그램이 같은 포트를 듣고 있다 (늦게 켜진 다른 API 등)
    fi
  done
  return 0
}

# 켠 서버가 준비될 때까지 기다린다 (최대 60초). 켠 프로세스가 죽거나 다른 프로그램이 포트를 잡으면 실패.
wait_ready() {
  local name="$1" pid="$2" port="$3" url="$4" i code answered=0
  for i in $(seq 1 120); do
    if ! kill -0 "$pid" 2>/dev/null; then
      echo "❌ $name 서버가 시작하지 못하고 멈췄습니다. 위의 오류 메시지를 확인하세요."
      return 1
    fi
    code=0; owns_port "$pid" "$port" || code=$?
    if [ "$code" = 2 ]; then
      echo "❌ ${port}번 포트($name)를 다른 프로그램이 쓰고 있어 이 스크립트의 서버가 연결되지 않았습니다."
      return 1
    fi
    if curl -fsS --max-time 2 -o /dev/null "$url" 2>/dev/null; then
      answered=1
      # 응답한 뒤에 한 번 더 확인한다: 응답하는 사이 다른 프로그램이 끼어들지 않았는지
      if [ "$code" = 0 ] && owns_port "$pid" "$port"; then
        return 0
      fi
    fi
    sleep 0.5
  done
  if [ "$answered" = 1 ]; then
    # 응답은 오는데 lsof로 주인을 확인하지 못했다 (예: 다른 사용자 계정의 프로그램). 확인 못 하면 켜지 않는다.
    echo "❌ ${port}번 포트($name)에 응답하는 프로그램이 이 스크립트가 켠 서버인지 확인하지 못했습니다."
  else
    echo "❌ $name 서버가 60초 안에 준비되지 않았습니다."
  fi
  return 1
}

# --- 7. 두 서버 켜기 (백그라운드, API 먼저 확인한 뒤 화면) ----------------------------------
export PROMETHEUS_ENV=development  # 로컬 실행기에서만 개발 환경을 지정한다
uv run uvicorn prometheus_mind.api:app --host 127.0.0.1 --port "$API_PORT" &
API_PID=$!
# 화면 서버는 API가 "이 스크립트가 켠 것"으로 확인된 뒤에만 켠다.
# 그 전에 켜면, 늦게 켜진 다른 API(예: 평소 기록을 쓰는 서버)로 /api 요청을 넘겨 --demo에서 평소 기록이 보일 수 있다.
if ! wait_ready "API" "$API_PID" "$API_PORT" "http://127.0.0.1:$API_PORT/api/health"; then
  exit 1
fi

# 로컬 AI(LM Studio 서버와 모델 두 개)를 뒤에서 켠다. 기다리지 않으므로 화면이 먼저 뜬다.
# 끄고 싶으면 .env에 PROMETHEUS_LOCAL_AI_START=0을 적는다.
AI_STATE="$(mktemp "${TMPDIR:-/tmp}/prometheus-local-ai.XXXXXX")"
uv run --no-sync python -m prometheus_mind.lmstudio_server start "$AI_STATE" &
AI_PID=$!

# 명시적으로 요청한 경우에만 예열한다. 실패해도 화면 실행은 계속한다.
if [ "${PROMETHEUS_WARMUP:-0}" = 1 ]; then
  uv run --no-sync python -m prometheus_mind.local_ai >/dev/null 2>&1 &
  WARM_PID=$!
fi

# --strictPort: 포트가 이미 쓰이고 있으면 다른 포트로 옮기지 않고 멈춘다 (엉뚱한 주소를 안내하지 않게)
# Codespaces 안에서는 모든 주소(0.0.0.0)에서 받게 해서 포트 전달이 확실히 닿게 한다. 내 컴퓨터에서는 localhost만.
VITE_ARGS=(--port "$WEB_PORT" --strictPort)
if [ "${CODESPACES:-}" = "true" ] && [ "$REMOTE" = 0 ]; then
  VITE_ARGS+=(--host 0.0.0.0)
fi
if [ "$REMOTE" = 1 ]; then
  # 개발 서버(vite dev)는 저장소 파일(시연 DB 등)까지 읽어 줄 수 있어 다른 기기에 열면 안 된다.
  # 그래서 화면을 먼저 완성(build)하고, 완성된 web/dist만 보여 주는 서버(vite preview)를 켠다.
  # 주소는 여전히 이 컴퓨터(127.0.0.1)에만 연다. 밖에서 오는 연결은 Tailscale이 암호화해서 넘겨준다.
  echo "🔨 원격 접속용 화면을 만드는 중입니다..."
  if ! (cd web && npm run build); then
    echo "❌ 화면을 만들지 못했습니다. 위의 오류 메시지를 확인하세요."
    exit 1
  fi
  (cd web && exec npx --no-install vite preview --config vite.remote.config.ts --host 127.0.0.1 "${VITE_ARGS[@]}") &
else
  (cd web && exec npm run dev -- "${VITE_ARGS[@]}") &
fi
WEB_PID=$!

# 두 서버가 모두 "이 스크립트가 켠 것"으로 준비됐을 때만 주소를 알려 준다. 하나라도 실패하면 둘 다 끄고 실패로 끝낸다.
if ! wait_ready "화면" "$WEB_PID" "$WEB_PORT" "http://localhost:$WEB_PORT/"; then
  exit 1
fi

READY=1
remember_pids
# 원격 접속 중에 Mac이 잠들면 연결이 끊긴다. 이 스크립트($$)가 끝날 때까지만 잠들지 않게 한다 (덮개를 닫으면 잠든다).
# (... &)로 켜야 정리할 때의 wait가 이 프로그램을 기다리지 않는다
if [ "$REMOTE" = 1 ] && command -v caffeinate >/dev/null 2>&1; then
  (caffeinate -is -w $$ >/dev/null 2>&1 &)
fi
restore_demo_backup  # 준비가 끝났으니 초기화 전 사본은 지운다 (되돌리지 않는다)

echo ""
echo "============================================================"
echo "✅ 준비 완료"
if [ "$MODE" = normal ]; then echo "📁 기록: MySQL의 내 계정"; else echo "📁 기록 저장 폴더: $PROMETHEUS_DATA_DIR"; fi
if [ "${CODESPACES:-}" = "true" ]; then
  echo "🌐 아래 '포트(PORTS)' 탭에서 ${WEB_PORT}번(화면)의 지구본 아이콘을 눌러 여세요"
else
  echo "🌐 브라우저에서 여세요: http://localhost:$WEB_PORT"
fi
if [ "$REMOTE" = 1 ]; then
  echo "🔒 다른 기기에서 접속하려면 새 터미널에서 실행하세요: tailscale serve $WEB_PORT"
  echo "   Mac은 실행 중에 잠들지 않습니다. 전원을 연결하고 덮개를 열어 두세요"
  echo "   그때 나오는 https://...ts.net 주소를 Tailscale에 로그인한 내 기기에서 여세요 (funnel은 쓰지 않습니다)"
fi
echo "   (API: http://127.0.0.1:$API_PORT/api/health)"
echo "⏹  끄려면 Ctrl+C"
echo "============================================================"
echo ""

# 더블클릭 실행(start.command)이 요청했을 때만 브라우저를 연다. open은 Mac 명령이라 없으면 넘어간다
if [ "${PROMETHEUS_OPEN_BROWSER:-0}" = 1 ] && command -v open >/dev/null 2>&1; then
  open "http://localhost:$WEB_PORT" || true
fi

# 두 서버가 살아 있는 동안 기다린다. Ctrl+C를 누르면 trap이 정리한다.
# 둘 중 하나가 혼자 멈추면 나머지도 끄고 실패로 끝낸다. (Mac 기본 bash 3.2에는 wait -n이 없어 1초마다 확인한다)
while kill -0 "$API_PID" 2>/dev/null && kill -0 "$WEB_PID" 2>/dev/null; do
  remember_pids  # 부모가 강제로 죽어도 자식을 끌 수 있게 계속 기억해 둔다 (#60)
  sleep 1
done
echo "❌ 서버 하나가 멈췄습니다. 나머지도 끕니다."
exit 1
