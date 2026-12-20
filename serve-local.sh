#!/usr/bin/env bash
# 설치된 모델만 쓴다. 포트를 다른 서버가 사용하면 Ollama가 바인딩에 실패하고 종료된다.
set -eu
: "${OLLAMA_BIN:?Ollama 실행 파일의 절대 경로가 필요합니다}"
: "${OLLAMA_MODELS:?설치된 모델 폴더의 절대 경로가 필요합니다}"
[[ -x "$OLLAMA_BIN" && -d "$OLLAMA_MODELS" ]] || exit 1
sandbox_home="$(mktemp -d)"
trap 'rm -rf "$sandbox_home"' EXIT
# 별도 환경에서 전경으로 실행한다. 요청 본문을 포함할 수 있는 서버 로그를 남기지 않는다.
env -i HOME="$sandbox_home" PATH="/usr/bin:/bin:/usr/sbin:/sbin" \
  OLLAMA_MODELS="$OLLAMA_MODELS" OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:21567 \
  "$OLLAMA_BIN" serve >/dev/null 2>&1
