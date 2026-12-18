#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PY="${FDE_PYTHON:-python3}"
if [ ! -f "frontend/dist/index.html" ]; then
  echo "[蜂鸟] 首次构建前端资源..."
  npm --prefix frontend install --no-audit --no-fund
  npm --prefix frontend run build
fi
PORT="${FDE_PORT:-8812}"
echo "[蜂鸟] 启动江岸区蜂鸟创意 · 活动与空间布置智能工作台 -> http://127.0.0.1:${PORT}"
"$PY" serve.py
