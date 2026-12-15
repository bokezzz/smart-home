# Smart Home 本机一键启动脚本（Windows PowerShell 版本，与 start.sh 等价）
# 用法：
#   powershell -ExecutionPolicy Bypass -File start.ps1
#   $env:SEED_MODE = "empty"; .\start.ps1      # 空白环境
#   $env:SKIP_FRONTEND = "1"; .\start.ps1      # 仅启动后端与模拟器
param(
  [switch]$Empty,
  [switch]$Reset
)
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$BackendPort = if ($env:BACKEND_PORT) { $env:BACKEND_PORT } else { "8000" }
$SimPort = if ($env:SIM_PORT) { $env:SIM_PORT } else { "8001" }
$FrontendPort = if ($env:FRONTEND_PORT) { $env:FRONTEND_PORT } else { "5173" }

if ($Empty) { $env:SEED_MODE = "empty" }
if (-not $env:SEED_MODE) { $env:SEED_MODE = "demo" }
if ($Reset) {
  Write-Host "[smart-home] 重置本地数据库 smart_home.db ..."
  Remove-Item (Join-Path $Root "smart_home.db"), (Join-Path $Root "smart_home.db-shm"), (Join-Path $Root "smart_home.db-wal") -ErrorAction SilentlyContinue
}
if (-not $env:REQUIRE_AUTH) { $env:REQUIRE_AUTH = "true" }

# ---------- 1. Python 虚拟环境与依赖 ----------
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
  $Launcher = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
  Write-Host "[smart-home] 创建 Python 虚拟环境 .venv ..."
  if ($Launcher -eq "py") {
    & py -3 -m venv .venv
  } else {
    & python -m venv .venv
  }
}
if (-not (Test-Path $VenvPython)) {
  Write-Error "未找到 .venv 中的 Python，请先安装 Python 3.10+ 后重试"
  exit 1
}

$depsOk = $false
try {
  & $VenvPython -c "import fastapi, uvicorn, pydantic_settings, httpx" 2>$null
  $depsOk = ($LASTEXITCODE -eq 0)
} catch {
  $depsOk = $false
}
if (-not $depsOk) {
  Write-Host "[smart-home] 安装后端依赖 ..."
  & $VenvPython -m pip install -q -r backend/requirements.txt
}

# 内部令牌与 .env 保持一致（优先环境变量，其次 .env，最后开发默认值）
if (-not $env:INTERNAL_API_TOKEN) {
  try {
    $env:INTERNAL_API_TOKEN = (& $VenvPython -c "from backend.config import settings; print(settings.internal_api_token)" 2>$null | Select-Object -Last 1)
  } catch {
    $env:INTERNAL_API_TOKEN = $null
  }
}
if (-not $env:INTERNAL_API_TOKEN) { $env:INTERNAL_API_TOKEN = "dev-internal-token" }

if (-not $env:DEVICE_ADAPTER) { $env:DEVICE_ADAPTER = "http_simulator" }
if (-not $env:SIMULATOR_BASE_URL) { $env:SIMULATOR_BASE_URL = "http://127.0.0.1:$SimPort" }
if (-not $env:BACKEND_BASE_URL) { $env:BACKEND_BASE_URL = "http://127.0.0.1:$BackendPort" }
if (-not $env:SIM_REPORT_INTERVAL_SECONDS) { $env:SIM_REPORT_INTERVAL_SECONDS = "5" }
if (-not $env:SIM_REPORT_ENABLED) { $env:SIM_REPORT_ENABLED = "1" }

$Processes = @()
$BackendProc = $null
$SimProc = $null
$FrontendProc = $null

function Stop-All {
  Write-Host ""
  Write-Host "[smart-home] 正在停止后端 / 模拟器 / 前端 ..."
  foreach ($proc in @($FrontendProc, $SimProc, $BackendProc)) {
    if ($proc -and -not $proc.HasExited) {
      try { & taskkill /PID $proc.Id /T /F | Out-Null } catch { }
    }
  }
}

try {
  Write-Host "[smart-home] 启动后端  http://127.0.0.1:$BackendPort  (workers=1)"
  $BackendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList @("-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", $BackendPort, "--workers", "1") `
    -WorkingDirectory $Root -NoNewWindow -PassThru
  $Processes += $BackendProc

  Write-Host "[smart-home] 启动模拟器 http://127.0.0.1:$SimPort"
  $SimProc = Start-Process -FilePath $VenvPython `
    -ArgumentList @("-m", "uvicorn", "simulator.main:app", "--host", "0.0.0.0", "--port", $SimPort, "--workers", "1") `
    -WorkingDirectory $Root -NoNewWindow -PassThru
  $Processes += $SimProc

  if ($env:SKIP_FRONTEND -ne "1") {
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
      throw "未检测到 npm；请安装 Node.js 18+ 后重试，或设置 SKIP_FRONTEND=1 仅启动后端与模拟器"
    }
    if (-not (Test-Path (Join-Path $Root "frontend\node_modules"))) {
      Write-Host "[smart-home] 安装前端依赖 ..."
      Push-Location (Join-Path $Root "frontend")
      try { & npm install } finally { Pop-Location }
    }
    Write-Host "[smart-home] 启动前端  http://127.0.0.1:$FrontendPort"
    $env:VITE_API_TARGET = "http://127.0.0.1:$BackendPort"
    $FrontendProc = Start-Process -FilePath "npm.cmd" `
      -ArgumentList @("run", "dev", "--", "--host", "0.0.0.0", "--port", $FrontendPort) `
      -WorkingDirectory (Join-Path $Root "frontend") -NoNewWindow -PassThru
    $Processes += $FrontendProc
  } else {
    Write-Host "[smart-home] SKIP_FRONTEND=1：跳过前端启动"
  }

  Write-Host ""
  Write-Host "[smart-home] 启动完成："
  Write-Host "  后端    http://127.0.0.1:$BackendPort/api/health"
  Write-Host "  模拟器  http://127.0.0.1:$SimPort/sim/health"
  if ($env:SKIP_FRONTEND -ne "1") { Write-Host "  前端    http://127.0.0.1:$FrontendPort" }
  Write-Host "  登录账号 home / home123（种子数据，演示用）"
  Write-Host "  按 Ctrl+C 停止全部进程"
  Write-Host ""

  if ($Processes.Count -gt 0) {
    Wait-Process -Id ($Processes | ForEach-Object { $_.Id })
  }
} finally {
  Stop-All
}
