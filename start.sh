#!/usr/bin/env bash
set -uo pipefail

# ── FinLens 财报智析 ── 一键启动脚本 ────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
FRONTEND_DIR="$SCRIPT_DIR/frontend"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "============================================"
echo "  FinLens - Startup"
echo "============================================"
echo ""

# ── 检查 Python ─────────────────────────────────────────────────────────────────────

PYTHON=""
for cmd in python3 python; do
  if command -v "$cmd" &>/dev/null; then
    PYTHON="$cmd"
    break
  fi
done
if [ -z "$PYTHON" ]; then
  echo -e "${RED}[Error] Python not found. Please install Python 3.11+${NC}"
  exit 1
fi
echo "  Python: $($PYTHON --version 2>&1)"

# ── 检查 pip ────────────────────────────────────────────────────────────────────────

PIP=""
for cmd in pip3 pip; do
  if command -v "$cmd" &>/dev/null; then
    PIP="$cmd"
    break
  fi
done
if [ -z "$PIP" ]; then
  # fallback to python -m pip
  if $PYTHON -m pip --version &>/dev/null; then
    PIP="$PYTHON -m pip"
  fi
fi
if [ -z "$PIP" ]; then
  echo -e "${RED}[Error] pip not found. Please install pip first.${NC}"
  exit 1
fi
echo "  pip: $PIP"

# ── 检查 Node.js ────────────────────────────────────────────────────────────────────

if ! command -v node &>/dev/null; then
  echo -e "${RED}[Error] Node.js not found. Please install Node.js 18+${NC}"
  exit 1
fi
if ! command -v npm &>/dev/null; then
  echo -e "${RED}[Error] npm not found. Please install Node.js 18+${NC}"
  exit 1
fi
echo "  Node: $(node --version)"
echo "  npm:  $(npm --version)"
echo ""

# ── 检查配置 ────────────────────────────────────────────────────────────────────────

if [ ! -f "$BACKEND_DIR/config.json" ] && [ -z "${DEEPSEEK_API_KEY:-}" ]; then
  echo -e "${RED}[Error] Please create backend/config.json or set DEEPSEEK_API_KEY${NC}"
  echo 'Format: {"api_key": "sk-your-key", "model": "deepseek-v4-pro", "base_url": "https://api.deepseek.com"}'
  exit 1
fi

# ── 安装 Python 依赖 ────────────────────────────────────────────────────────────────

echo "[1/4] Installing Python dependencies..."
cd "$BACKEND_DIR"
if $PIP install -r requirements.txt; then
  echo -e "${GREEN}  Done.${NC}"
else
  echo -e "${RED}[Error] pip install failed. Check the output above.${NC}"
  echo "Press Enter to exit..."
  read -r
  exit 1
fi

# ── 安装 Node.js 依赖 ───────────────────────────────────────────────────────────────

echo "[2/4] Installing Node.js dependencies..."
cd "$FRONTEND_DIR"
if npm install; then
  echo -e "${GREEN}  Done.${NC}"
else
  echo -e "${RED}[Error] npm install failed. Check the output above.${NC}"
  echo "Press Enter to exit..."
  read -r
  exit 1
fi

# ── 清理函数 ────────────────────────────────────────────────────────────────────────

cleanup() {
  echo ""
  echo "Shutting down..."
  if [ -n "${BACKEND_PID:-}" ]; then
    kill "$BACKEND_PID" 2>/dev/null
    wait "$BACKEND_PID" 2>/dev/null
  fi
  if [ -n "${FRONTEND_PID:-}" ]; then
    kill "$FRONTEND_PID" 2>/dev/null
    wait "$FRONTEND_PID" 2>/dev/null
  fi
  echo "All services stopped."
  exit 0
}
trap cleanup INT TERM

# ── 启动后端 ────────────────────────────────────────────────────────────────────────

echo "[3/4] Starting backend on port 8000..."
cd "$BACKEND_DIR"
$PYTHON -m uvicorn main:app --reload --port 8000 &
BACKEND_PID=$!
echo -e "${GREEN}  Backend PID: $BACKEND_PID${NC}"

# ── 启动前端 ────────────────────────────────────────────────────────────────────────

echo "[4/4] Starting frontend on port 3000..."
cd "$FRONTEND_DIR"
npm run dev &
FRONTEND_PID=$!
echo -e "${GREEN}  Frontend PID: $FRONTEND_PID${NC}"

# ── 等待服务就绪 ────────────────────────────────────────────────────────────────────

echo ""
echo "Waiting for services to be ready..."
sleep 4

# ── 打开浏览器 ──────────────────────────────────────────────────────────────────────

echo ""
echo "Opening browser..."
cmd //c start http://localhost:3000 2>/dev/null || true

echo ""
echo "============================================"
echo "  FinLens is running!"
echo "  Frontend : http://localhost:3000"
echo "  Backend  : http://localhost:8000"
echo "  API Docs : http://localhost:8000/docs"
echo "  Press Ctrl+C to stop all services"
echo "============================================"

wait
