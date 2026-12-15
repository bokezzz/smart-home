#!/usr/bin/env bash
set -euo pipefail

# 智能家居系统（v3.0 用电安全聚焦版）单机一键启动脚本
# 用法：
#   ./start.sh            # 默认以完整演示数据（seed_demo.sql）启动模拟器 + 后端 + 前端
#   ./start.sh --empty    # 以空白环境（seed_empty.sql）启动，支持从零建图演示
#   ./start.sh --reset    # 重置本地 smart_home.db 后再初始化启动

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

SEED_MODE="demo"
RESET_DB="0"

for arg in "$@"; do
  case "$arg" in
    --empty) SEED_MODE="empty" ;;
    --demo)  SEED_MODE="demo" ;;
    --reset) RESET_DB="1" ;;
    *) echo "未知参数: $arg（支持 --demo | --empty | --reset）"; exit 1 ;;
  esac
done

if [ "$RESET_DB" = "1" ]; then
  echo "[smart-home] 重置本地数据库 smart_home.db ..."
  rm -f "$ROOT_DIR/smart_home.db" "$ROOT_DIR/smart_home.db-shm" "$ROOT_DIR/smart_home.db-wal"
fi

export DEVICE_ADAPTER="${DEVICE_ADAPTER:-http_simulator}"
export SIMULATOR_BASE_URL="${SIMULATOR_BASE_URL:-http://127.0.0.1:8001}"
export BACKEND_BASE_URL="${BACKEND_BASE_URL:-http://127.0.0.1:8000}"
export INTERNAL_API_TOKEN="${INTERNAL_API_TOKEN:-dev-internal-token}"
export SEED_MODE="$SEED_MODE"

PIDS=()
cleanup() {
  echo ""
  echo "[smart-home] 正在停止全部服务..."
  for pid in "${PIDS[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

echo "[smart-home] 启动 M10 独立设备模拟器 (http://127.0.0.1:8001) ..."
python -m uvicorn simulator.main:app --host 0.0.0.0 --port 8001 &
PIDS+=("$!")

echo "[smart-home] 启动 FastAPI 后端服务 (http://127.0.0.1:8000, SEED_MODE=$SEED_MODE) ..."
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 &
PIDS+=("$!")

echo "[smart-home] 启动 React + Vite 前端工作台 (http://127.0.0.1:5173) ..."
npm --prefix "$ROOT_DIR/frontend" run dev &
PIDS+=("$!")

echo "[smart-home] 全部服务已启动，请打开浏览器访问 http://localhost:5173（按 Ctrl+C 一键停止）"
wait
