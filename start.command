#!/usr/bin/env bash
# ============================================================
# Mac에서 더블클릭: 내 기록으로 API와 화면을 한 번에 켠다 (Windows는 start.cmd)
#   start.command       내 기록 (local_data/)
#   start-demo.command  시연용 기록 (demo_data/). 이 파일을 --demo로 부른다
#
# 큰 흐름: 로그인용 MySQL 켜기(Docker) → (시연이면) 되돌릴지 묻기 → run.sh가 API·화면을 켜고 브라우저를 연다
# 끌 때는 Ctrl+C. run.sh가 자기가 켠 서버만 끈다 (MySQL은 켜 둔다)
# ============================================================
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1   # 어디서 열어도 저장소 폴더에서 실행한다

# Homebrew와 uv가 보통 설치되는 폴더. 더블클릭으로 열 때 못 찾는 경우에 대비해 뒤에 더한다
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin"

# 1. MySQL. 실패해도 로그인 말고는 쓸 수 있으므로 계속한다
if ! docker compose up -d --wait db; then
  echo "⚠️  MySQL을 켜지 못해 로그인은 안 됩니다. Docker Desktop을 켠 뒤 다시 실행하세요."
fi

# 2. 시연이면 처음 상태로 되돌릴지 묻는다. 되돌리기 전 기록은 previous 폴더에 한 벌 남긴다
options=()
if [ "${1:-}" = "--demo" ]; then
  options=(--demo)
  if [ -f demo_data/records.json ]; then
    read -r -p "시연 기록을 처음 상태로 되돌릴까요? (y = 되돌리기, 그냥 Enter = 이어 쓰기) " answer
    if [ "$answer" = y ]; then
      rm -rf demo_data/previous
      if ! mkdir -p demo_data/previous || ! cp demo_data/*.json demo_data/previous/; then
        echo "❌ 이전 시연 기록을 옮겨 두지 못해 멈춥니다."
        exit 1
      fi
      options=(--demo-reset)
    fi
  fi
fi

# 3. API·화면 켜기. 준비가 끝나면 run.sh가 브라우저를 연다
# ${options[@]+...}: 옵션이 없을 때도 Mac 기본 bash(3.2)에서 안전하게 넘기는 쓰기 방법
PROMETHEUS_OPEN_BROWSER=1 ./run.sh ${options[@]+"${options[@]}"}
