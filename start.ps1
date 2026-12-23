# ============================================================
# Windows에서 API와 화면을 한 번에 켜는 파일 (Mac·Linux는 run.sh)
# 보통은 직접 실행하지 않고 아래 두 파일을 더블클릭한다.
#   start.cmd       내 계정으로 실행 (기록은 MySQL)
#   start-demo.cmd  시연용 기록으로 실행 (demo_data)
#
# 큰 흐름
#   1. 프로그램·포트 확인 → 2. 의존성 설치 → 3. 로그인용 MySQL 켜기(Docker)
#   → 4. 기록 폴더 정하기 → 5. API와 화면 켜기 → 6. 브라우저 열기
#   → 7. Ctrl+C를 누르거나 창을 닫으면 여기서 켠 서버 두 개만 끈다 (MySQL은 켜 둔다)
# ============================================================
param(
    [switch]$Demo,       # 시연용 기록으로 실행
    [switch]$Reset,      # 시연 기록을 묻지 않고 처음 상태로 되돌림
    [switch]$Keep,       # 시연 기록을 묻지 않고 이어 씀
    [switch]$NoBrowser   # 브라우저를 열지 않음
)

$ErrorActionPreference = "Stop"   # 오류가 나면 멈춘다
[Console]::OutputEncoding = [Text.Encoding]::UTF8   # 한글이 깨지지 않게
$root = $PSScriptRoot             # 이 파일이 있는 폴더 = 저장소 맨 위
Set-Location $root

# 포트는 보통 바꿀 일이 없다. 다른 포트로 시험할 때만 환경 변수로 바꾼다 (run.sh와 같은 이름)
$apiPort = if ($env:PROMETHEUS_API_PORT) { [int]$env:PROMETHEUS_API_PORT } else { 8000 }
$webPort = if ($env:PROMETHEUS_WEB_PORT) { [int]$env:PROMETHEUS_WEB_PORT } else { 5173 }
$servers = @()                    # 여기서 켠 프로세스. 끌 때 이것만 끈다

# 외부 프로그램이 실패(종료 코드가 0이 아님)하면 멈춘다
function Assert-Success($what) {
    if ($LASTEXITCODE -ne 0) { throw "$what 에 실패했습니다. 위의 메시지를 확인하세요." }
}

# 주소가 응답할 때까지 기다린다 (최대 60초). 서버가 먼저 죽으면 바로 멈춘다
function Wait-Ready($name, $process, $url) {
    for ($i = 0; $i -lt 120; $i++) {
        if ($process.HasExited) { throw "$name 서버가 시작하지 못했습니다. 위의 메시지를 확인하세요." }
        try {
            Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 2 | Out-Null
            return
        } catch { Start-Sleep -Milliseconds 500 }
    }
    throw "$name 서버가 60초 안에 준비되지 않았습니다."
}

try {
    # --- 1. 프로그램·포트 확인 ---
    foreach ($name in "uv", "node", "npm.cmd") {
        if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "$name 이(가) 없습니다. 먼저 설치하세요." }
    }
    foreach ($port in $apiPort, $webPort) {
        # 이미 켜진 서버에 붙으면 엉뚱한 기록이 보일 수 있으므로 멈춘다
        if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
            throw "${port}번 포트를 다른 프로그램이 쓰고 있습니다. 이미 켜 둔 창이 있으면 먼저 닫으세요."
        }
    }

    # --- 2. 의존성 설치 (이미 설치돼 있으면 금방 끝난다) ---
    Write-Host "[1/4] 필요한 프로그램 확인"
    uv sync --quiet
    Assert-Success "Python 의존성 설치(uv sync)"
    $installed = "web/node_modules/.package-lock.json"   # npm ci가 끝까지 끝나야 생기는 파일
    if (-not (Test-Path $installed) -or (Get-Item "web/package-lock.json").LastWriteTime -gt (Get-Item $installed).LastWriteTime) {
        npm.cmd --prefix web ci
        Assert-Success "화면 의존성 설치(npm ci)"
    }

    # --- 3. 로그인용 MySQL. 꺼져 있으면 로그인과 학습 기록을 쓸 수 없다 (시연은 SQLite라 괜찮다) ---
    Write-Host "[2/4] 로그인용 MySQL 켜기"
    $dbReady = $false
    if (Get-Command docker -ErrorAction SilentlyContinue) {
        $ErrorActionPreference = "Continue"   # docker는 진행 상황도 오류 통로로 내보내므로 여기서는 멈추지 않는다
        docker compose up -d --wait db
        $dbReady = $LASTEXITCODE -eq 0
        $ErrorActionPreference = "Stop"
    }

    # --- 4. 기록 폴더 정하기 ---
    if ($Demo) {
        $data = if ($env:PROMETHEUS_DEMO_DATA_DIR) { $env:PROMETHEUS_DEMO_DATA_DIR } else { Join-Path $root "demo_data" }
        New-Item -ItemType Directory -Force $data | Out-Null
        $records = Join-Path $data "records.json"
        if ((Test-Path $records) -and -not $Reset -and -not $Keep) {
            $Reset = (Read-Host "시연 기록을 처음 상태로 되돌릴까요? (y = 되돌리기, 그냥 Enter = 이어 쓰기)") -eq "y"
        }
        if ($Reset) {
            # 지우지 않고 previous 폴더로 옮긴다 (바로 전 시연 기록 한 벌만 남는다)
            $previous = Join-Path $data "previous"
            New-Item -ItemType Directory -Force $previous | Out-Null
            foreach ($file in "records.json", "attempts.json", "demo.db") {
                $old = Join-Path $data $file
                if (Test-Path $old) { Move-Item -Force $old (Join-Path $previous $file) }
            }
        }
        if (-not (Test-Path $records)) {
            Copy-Item "demo/records.json" $records
            Copy-Item "demo/attempts.json" (Join-Path $data "attempts.json")  # 단원 시도 (성장 화면에 보인다)
        }
        $env:PROMETHEUS_DATA_DIR = $data      # 이 창에서 켠 서버에만 적용된다. .env는 바뀌지 않는다
        # 시연은 실제 계정이 있는 MySQL 대신 시연 폴더의 SQLite 파일을 쓴다 (0024)
        $env:PROMETHEUS_DATABASE_URL = "sqlite:///" + ((Resolve-Path $data).Path -replace "\\", "/") + "/demo.db"
        uv run --no-sync python -m prometheus_mind.demo $data
        Assert-Success "시연 DB 준비"
    }

    # --- 5. 서버 켜기 (API가 준비된 뒤에 화면) ---
    Write-Host "[3/4] API 켜기"
    $env:PROMETHEUS_API_PORT = "$apiPort"     # 화면의 /api 요청이 이 포트로 간다 (web/vite.config.ts)
    $env:PROMETHEUS_ENV = "development"  # 로컬 API에서 개발용 메일 출력을 허용한다
    $api = Start-Process uv -PassThru -NoNewWindow -ArgumentList "run --no-sync uvicorn prometheus_mind.api:app --host 127.0.0.1 --port $apiPort"
    $servers += $api
    Wait-Ready "API" $api "http://127.0.0.1:$apiPort/api/health"

    Write-Host "[4/4] 화면 켜기"
    node web/scripts/copy-pyodide.mjs         # npm run dev가 먼저 하는 일 (Python 실행기 파일 복사)
    Assert-Success "Python 실행기 파일 복사"
    $web = Start-Process node -PassThru -NoNewWindow -WorkingDirectory (Join-Path $root "web") -ArgumentList "node_modules/vite/bin/vite.js --port $webPort --strictPort"
    $servers += $web
    Wait-Ready "화면" $web "http://localhost:$webPort/"

    # --- 6. 안내와 브라우저 열기 ---
    Write-Host ""
    Write-Host "준비 완료: http://localhost:$webPort" -ForegroundColor Green
    Write-Host $(if ($Demo) { "기록: 시연용 ($data)" } else { "기록: MySQL의 내 계정" })
    if (-not $dbReady -and -not $Demo) { Write-Host "MySQL이 꺼져 있어 로그인과 기록 저장이 안 됩니다. Docker Desktop을 켠 뒤 다시 실행하세요." -ForegroundColor Yellow }
    Write-Host "끄려면 Ctrl+C를 누르거나 이 창을 닫으세요."
    if (-not $NoBrowser) { Start-Process "http://localhost:$webPort" }

    # 둘 중 하나가 멈추면 나머지도 끈다
    while (-not $api.HasExited -and -not $web.HasExited) { Start-Sleep -Seconds 1 }
    throw "서버 하나가 멈췄습니다. 나머지도 끕니다."
} catch {
    Write-Host "오류: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
} finally {
    # --- 7. 여기서 켠 서버와 그 자식만 끈다 ---
    $ErrorActionPreference = "SilentlyContinue"
    foreach ($server in $servers) {
        if (-not $server.HasExited) { taskkill /PID $server.Id /T /F 2>$null | Out-Null }
    }
}
