#!/usr/bin/env bash
# Smart Home 本机一键启动脚本（归属：组员 1）
# 依次拉起：FastAPI 后端(8000, 单 worker) → 独立设备模拟器(8001) → Vite 前端(5173)
#
# 用法：
#   bash start.sh                 # 默认完整演示数据
#   bash start.sh --empty         # 空白环境（从零建图）
#   bash start.sh --reset         # 先重置本地 smart_home.db 再启动
#   SEED_MODE=empty bash start.sh # 等价于 --empty
#   SKIP_FRONTEND=1 bash start.sh # 只启动后端与模拟器
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

BACKEND_PORT="${BACKEND_PORT:-8000}"
SIM_PORT="${SIM_PORT:-8001}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

SEED_MODE="${SEED_MODE:-demo}"
RESET_DB="0"
for arg in "$@"; do
  case "$arg" in
    --empty) SEED_MODE="empty" ;;
    --demo)  SEED_MODE="demo" ;;
    --reset) RESET_DB="1" ;;
    *) echo "[smart-home] 未知参数: $arg（支持 --demo | --empty | --reset）" >&2; exit 1 ;;
  esac
done
export SEED_MODE

if [ "$RESET_DB" = "1" ]; then
  echo "[smart-home] 重置本地数据库 smart_home.db ..."
  rm -f smart_home.db smart_home.db-shm smart_home.db-wal
fi

# ---------- 1. Python 虚拟环境与依赖 ----------
if [ ! -d .venv ]; then
  echo "[smart-home] 创建 Python 虚拟环境 .venv ..."
  "${PYTHON:-python3}" -m venv .venv
fi

if [ -x .venv/bin/python ]; then
  PY=.venv/bin/python
elif [ -x .venv/Scripts/python.exe ]; then
  PY=.venv/Scripts/python.exe
else
  echo "[smart-home] 未找到 .venv 中的 Python，请先安装 Python 3.10+ 后重试" >&2
  exit 1
fi

if ! "$PY" -c "import fastapi, uvicorn, pydantic_settings, httpx" >/dev/null 2>&1; then
  echo "[smart-home] 安装后端依赖 ..."
  "$PY" -m pip install -q -r backend/requirements.txt
fi

# 内部令牌与 .env 保持一致（优先环境变量，其次 .env，最后开发默认值）
if [ -z "${INTERNAL_API_TOKEN:-}" ]; then
  INTERNAL_API_TOKEN="$("$PY" -c "from backend.config import settings; print(settings.internal_api_token)" 2>/dev/null || true)"
fi
export INTERNAL_API_TOKEN="${INTERNAL_API_TOKEN:-dev-internal-token}"

# 本机联调固定走独立模拟器进程；如要使用 Mock 网关可显式 export DEVICE_ADAPTER=mock
export DEVICE_ADAPTER="${DEVICE_ADAPTER:-http_simulator}"
export SIMULATOR_BASE_URL="${SIMULATOR_BASE_URL:-http://127.0.0.1:${SIM_PORT}}"
export BACKEND_BASE_URL="${BACKEND_BASE_URL:-http://127.0.0.1:${BACKEND_PORT}}"
export SIM_REPORT_INTERVAL_SECONDS="${SIM_REPORT_INTERVAL_SECONDS:-5}"
export SIM_REPORT_ENABLED="${SIM_REPORT_ENABLED:-1}"
export REQUIRE_AUTH="${REQUIRE_AUTH:-true}"

# ---------- 2. 后端与模拟器 ----------
BACKEND_PID=""
SIM_PID=""
FRONTEND_PID=""

cleanup() {
  trap - EXIT INT TERM
  echo
  echo "[smart-home] 正在停止后端 / 模拟器 / 前端 ..."
  for pid in "$FRONTEND_PID" "$SIM_PID" "$BACKEND_PID"; do
    if [ -n "$pid" ]; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[smart-home] 启动后端  http://127.0.0.1:${BACKEND_PORT}  (workers=1)"
"$PY" -m uvicorn backend.main:app --host 0.0.0.0 --port "$BACKEND_PORT" --workers 1 &
BACKEND_PID=$!

echo "[smart-home] 启动模拟器 http://127.0.0.1:${SIM_PORT}"
"$PY" -m uvicorn simulator.main:app --host 0.0.0.0 --port "$SIM_PORT" --workers 1 &
SIM_PID=$!

# ---------- 3. 前端 ----------
if [ "${SKIP_FRONTEND:-0}" != "1" ]; then
  if ! command -v npm >/dev/null 2>&1; then
    echo "[smart-home] 未检测到 npm；可安装 Node.js 18+ 后重试，或使用 SKIP_FRONTEND=1 仅启动后端与模拟器" >&2
    exit 1
  fi
  if [ ! -d frontend/node_modules ]; then
    echo "[smart-home] 安装前端依赖 ..."
    (cd frontend && npm install)
  fi
  echo "[smart-home] 启动前端  http://127.0.0.1:${FRONTEND_PORT}"
  (
    cd frontend
    VITE_API_TARGET="http://127.0.0.1:${BACKEND_PORT}" \
      npm run dev -- --host 0.0.0.0 --port "$FRONTEND_PORT"
  ) &
  FRONTEND_PID=$!
else
  echo "[smart-home] SKIP_FRONTEND=1：跳过前端启动"
fi

cat <<EOF

[smart-home] 启动完成：
  后端    http://127.0.0.1:${BACKEND_PORT}/api/health
  模拟器  http://127.0.0.1:${SIM_PORT}/sim/health
  前端    http://127.0.0.1:${FRONTEND_PORT}
  登录账号 home / home123（种子数据，演示用）
  按 Ctrl+C 停止全部进程

EOF

wait
