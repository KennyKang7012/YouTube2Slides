#!/bin/bash

# YouTube 影片懶人觀看術 - 啟動腳本 (Linux/macOS)
cd "$(dirname "$0")" || exit 1

echo "===================================="
echo "  YouTube 影片懶人觀看術"
echo "===================================="
echo ""

# 檢查 uv
if ! command -v uv &> /dev/null; then
    echo "[錯誤] 找不到 uv，請先安裝 uv"
    echo "安裝方式: curl -LsSf https://astral.sh/uv/install.sh | sh"
    exit 1
fi

# Python 版本提示（實際版本由 uv 依 .python-version 決定）
echo "[資訊] 後端建議 Python 3.11.x（backend/.python-version：$(cat backend/.python-version 2>/dev/null || echo 3.11)；實測 3.11.12）"

# 檢查 Node.js
if ! command -v node &> /dev/null; then
    echo "[錯誤] 找不到 Node.js，請先安裝 Node.js"
    echo "下載地址: https://nodejs.org/"
    exit 1
fi

# 檢查 ffmpeg（必要）
if ! command -v ffmpeg &> /dev/null; then
    echo "[錯誤] 找不到 ffmpeg，影片處理需要它"
    echo "macOS: brew install ffmpeg"
    echo "Ubuntu/Debian: sudo apt install ffmpeg"
    exit 1
fi
echo "[資訊] $(ffmpeg -version 2>/dev/null | head -n 1)"
echo "[建議] 使用近期 full build（實測 8.1.1-full_build；需含 libmp3lame）"

# 初始化 / 同步後端環境
cd backend || exit 1
if [ ! -d ".venv" ]; then
    echo "[提示] 首次運行，正在初始化後端環境..."
    uv venv || exit 1
fi
echo "[設定] 同步後端依賴..."
uv sync || { echo "[錯誤] uv sync 失敗"; exit 1; }
cd ..

# 檢查前端依賴
if [ ! -d "frontend/node_modules" ]; then
    echo "[提示] 首次運行，正在安裝前端依賴..."
    cd frontend || exit 1
    npm install || { echo "[錯誤] npm install 失敗"; exit 1; }
    cd ..
fi

echo ""
echo "===================================="
echo "  啟動服務中..."
echo "===================================="
echo ""

# 啟動後端 (背景執行)
echo "[啟動] 後端服務器 (Port 8000)"
cd backend
uv run uvicorn app:app --reload --host 0.0.0.0 --port 8000 > ../backend.log 2>&1 &
BACKEND_PID=$!
cd ..

# 等待後端啟動
sleep 3

# 啟動前端 (背景執行)
echo "[啟動] 前端服務器 (Port 3000)"
cd frontend
npm start > ../frontend.log 2>&1 &
FRONTEND_PID=$!
cd ..

echo ""
echo "===================================="
echo "  所有服務已啟動！"
echo "===================================="
echo ""
echo "後端服務: http://localhost:8000"
echo "前端服務: http://localhost:3000"
echo ""
echo "後端日誌: backend.log"
echo "前端日誌: frontend.log"
echo ""
echo "按 Ctrl+C 停止所有服務"
echo ""

# 捕捉中斷信號
trap "echo ''; echo '正在停止服務...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo '服務已停止'; exit 0" INT TERM

# 等待進程
wait
