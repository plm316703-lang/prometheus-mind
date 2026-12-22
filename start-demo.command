#!/usr/bin/env bash
# Mac에서 더블클릭: 시연용 기록(demo_data/)으로 API와 화면을 한 번에 켠다 (자세한 설명은 start.command)
exec "$(dirname "${BASH_SOURCE[0]}")/start.command" --demo
