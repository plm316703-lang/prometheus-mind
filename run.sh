#!/usr/bin/env bash
# ============================================================
# 한 줄 실행: ./run.sh          (내 기록: local_data/ 폴더)
#            ./run.sh --demo   (시연용 가짜 기록: demo_data/ 폴더, 실행할 때마다 처음 상태로 되돌림)
# API 서버(FastAPI, 8000번)와 화면 서버(Vite, 5173번)를 함께 켠다.
# Ctrl+C를 누르면 두 서버를 모두 끈다.
# ============================================================

set -euo pipefail  # 오류가 나면 멈추고, 없는 변수를 쓰면 멈춘다

# 스크립트가 있는 폴더(저장소 맨 위)로 이동한다. 어디서 실행해도 같은 결과가 나오게.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

# --- 0. 옵션 읽기 ---------------------------------------------
DEMO=0
case "${1:-}" in
  "") ;;                       # 옵션 없음: 평소 실행
  --demo) DEMO=1 ;;            # 시연용 데이터로 실행
  -h|--help)
    echo "사용법: ./run.sh [--demo]"
    echo "  (옵션 없음)  local_data/ 폴더에 기록을 저장하며 실행"
    echo "  --demo       demo/records.json을 demo_data/로 복사해 시연용으로 실행 (매번 처음 상태로 되돌림)"
    exit 0 ;;
  *) echo "❌ 모르는 옵션입니다: $1  (./run.sh --help 참고)"; exit 1 ;;
esac

# --- 1. 필요한 프로그램이 있는지 확인 ---------------------------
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

# --- 2. 기록을 저장할 폴더 정하기 -------------------------------
# 개인 기록 폴더(my_data/)는 기본값으로 쓰지 않는다. 아래 두 폴더는 .gitignore에 있어 커밋되지 않는다.
if [ "$DEMO" = 1 ]; then
  # 시연: 원본(demo/records.json)은 그대로 두고 사본으로 실행한다. 다시 실행하면 사본을 원본으로 덮어써 처음 상태가 된다.
  PROMETHEUS_DATA_DIR="$ROOT/demo_data"
  mkdir -p "$PROMETHEUS_DATA_DIR"
  cp "$ROOT/demo/records.json" "$PROMETHEUS_DATA_DIR/records.json"
  echo "🎬 시연 모드: demo/records.json을 새로 복사했습니다"
elif [ -z "${PROMETHEUS_DATA_DIR:-}" ]; then
  # 따로 지정하지 않으면 저장소 안의 local_data/ 를 쓴다
  PROMETHEUS_DATA_DIR="$ROOT/local_data"
fi
mkdir -p "$PROMETHEUS_DATA_DIR"
export PROMETHEUS_DATA_DIR

# --- 3. 의존성 설치 (처음 한 번, 또는 빠져 있을 때) ---------------
echo "📦 Python 의존성 확인 (uv sync)"
uv sync
if [ ! -d web/node_modules ]; then
  echo "📦 화면 의존성 설치 (npm ci)"
  (cd web && npm ci)
fi

# --- 4. Ctrl+C로 두 서버를 함께 끄기 ------------------------------
PIDS=()  # 켠 서버들의 프로세스 번호를 담아 둔다

# 프로세스와 그 자식·손자까지 모두 끈다 (npm → sh → node(vite)처럼 여러 단계로 실행되기 때문)
kill_tree() {
  local pid="$1" child
  for child in $(pgrep -P "$pid" 2>/dev/null); do
    kill_tree "$child"
  done
  kill -TERM "$pid" 2>/dev/null || true
}

cleanup() {
  trap - INT TERM EXIT  # 정리 중에 다시 불리지 않게 한다
  echo ""
  echo "🛑 서버를 끕니다..."
  # ${PIDS[@]+...}: 배열이 비어 있어도 Mac 기본 bash(3.2)에서 오류가 나지 않게 하는 방법
  for pid in ${PIDS[@]+"${PIDS[@]}"}; do
    kill_tree "$pid"
  done
  wait 2>/dev/null || true  # 모두 끝날 때까지 기다린다
  echo "끝났습니다."
}
trap cleanup INT TERM EXIT

# --- 5. 두 서버 켜기 (백그라운드) ----------------------------------
uv run uvicorn prometheus_mind.api:app --host 127.0.0.1 --port 8000 &
PIDS+=($!)
# Codespaces 안에서는 모든 주소(0.0.0.0)에서 받게 해서 포트 전달(5173)이 확실히 닿게 한다. 내 컴퓨터에서는 localhost만.
VITE_ARGS=()
if [ "${CODESPACES:-}" = "true" ]; then
  VITE_ARGS=(--host 0.0.0.0)
fi
(cd web && exec npm run dev -- ${VITE_ARGS[@]+"${VITE_ARGS[@]}"}) &
PIDS+=($!)

echo ""
echo "============================================================"
echo "📁 기록 저장 폴더: $PROMETHEUS_DATA_DIR"
if [ "${CODESPACES:-}" = "true" ]; then
  echo "🌐 아래 '포트(PORTS)' 탭에서 5173번(화면)의 지구본 아이콘을 눌러 여세요"
else
  echo "🌐 브라우저에서 여세요: http://localhost:5173"
fi
echo "   (API: http://127.0.0.1:8000/api/health)"
echo "⏹  끄려면 Ctrl+C"
echo "============================================================"
echo ""

# 서버가 끝날 때까지 기다린다. Ctrl+C를 누르면 cleanup이 두 서버를 끈다.
# (둘 중 하나가 오류로 멈춰도 나머지는 Ctrl+C로 끈다. Mac 기본 bash 3.2에는 wait -n이 없다.)
wait || true
