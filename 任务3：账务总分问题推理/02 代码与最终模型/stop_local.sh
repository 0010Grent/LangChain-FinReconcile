#!/bin/bash
# 财务智能体停止脚本

echo "================================================"
echo "🛑 停止财务智能体服务"
echo "================================================"

PROJECT_DIR="/Users/mac/Desktop/agent/03"
cd "$PROJECT_DIR"

# 从PID文件停止服务
if [ -f "logs/backend.pid" ]; then
    BACKEND_PID=$(cat logs/backend.pid)
    if ps -p $BACKEND_PID > /dev/null 2>&1; then
        echo "🛑 停止后端服务 (PID: $BACKEND_PID)..."
        kill $BACKEND_PID
        rm logs/backend.pid
    fi
fi

if [ -f "logs/frontend.pid" ]; then
    FRONTEND_PID=$(cat logs/frontend.pid)
    if ps -p $FRONTEND_PID > /dev/null 2>&1; then
        echo "🛑 停止前端服务 (PID: $FRONTEND_PID)..."
        kill $FRONTEND_PID
        rm logs/frontend.pid
    fi
fi

# 确保所有相关进程都被清理
echo "🧹 清理所有相关进程..."
pkill -f "uvicorn.*src.api:app" 2>/dev/null
pkill -f "streamlit run src/app.py" 2>/dev/null

sleep 2

echo "✅ 所有服务已停止"
echo "================================================"
