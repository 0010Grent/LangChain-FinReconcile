#!/bin/bash

# ====================================
# 财务智能体服务器停止脚本 (生产环境)
# 适用于：阿里云Linux + 宝塔面板
# 最后更新：2025-11-13
# ====================================

set -e  # 遇到错误立即退出

# 🔧 自动检测项目根目录
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_DIR"

echo "=========================================="
echo "🛑 停止财务智能体服务"
echo "=========================================="
echo "📁 项目目录: $PROJECT_DIR"
echo ""

# ====================================
# 1. 停止后端服务
# ====================================
echo "🔄 停止后端服务 (FastAPI)..."

if [ -f "logs/backend.pid" ]; then
    BACKEND_PID=$(cat logs/backend.pid)

    if ps -p $BACKEND_PID > /dev/null 2>&1; then
        echo "   发现后端进程 (PID: $BACKEND_PID)"
        kill $BACKEND_PID
        sleep 2

        # 如果进程仍然存在，强制停止
        if ps -p $BACKEND_PID > /dev/null 2>&1; then
            echo "   使用 kill -9 强制停止..."
            kill -9 $BACKEND_PID
        fi

        echo "✅ 后端服务已停止"
    else
        echo "⚠️  后端进程不存在 (PID: $BACKEND_PID)"
    fi

    rm -f logs/backend.pid
else
    echo "⚠️  未找到后端PID文件"
fi

# ====================================
# 2. 停止前端服务
# ====================================
echo ""
echo "🔄 停止前端服务 (Streamlit)..."

if [ -f "logs/frontend.pid" ]; then
    FRONTEND_PID=$(cat logs/frontend.pid)

    if ps -p $FRONTEND_PID > /dev/null 2>&1; then
        echo "   发现前端进程 (PID: $FRONTEND_PID)"
        kill $FRONTEND_PID
        sleep 2

        # 如果进程仍然存在，强制停止
        if ps -p $FRONTEND_PID > /dev/null 2>&1; then
            echo "   使用 kill -9 强制停止..."
            kill -9 $FRONTEND_PID
        fi

        echo "✅ 前端服务已停止"
    else
        echo "⚠️  前端进程不存在 (PID: $FRONTEND_PID)"
    fi

    rm -f logs/frontend.pid
else
    echo "⚠️  未找到前端PID文件"
fi

# ====================================
# 3. 清理端口占用（备用方案）
# ====================================
echo ""
echo "🔍 检查端口占用..."

# 检查端口8000
BACKEND_PORT=${BACKEND_PORT:-8000}
if lsof -ti:$BACKEND_PORT > /dev/null 2>&1; then
    echo "⚠️  端口 $BACKEND_PORT 仍被占用，强制释放..."
    lsof -ti:$BACKEND_PORT | xargs kill -9 2>/dev/null || true
    echo "✅ 端口 $BACKEND_PORT 已释放"
else
    echo "✅ 端口 $BACKEND_PORT 未占用"
fi

# 检查端口8501
FRONTEND_PORT=${FRONTEND_PORT:-8501}
if lsof -ti:$FRONTEND_PORT > /dev/null 2>&1; then
    echo "⚠️  端口 $FRONTEND_PORT 仍被占用，强制释放..."
    lsof -ti:$FRONTEND_PORT | xargs kill -9 2>/dev/null || true
    echo "✅ 端口 $FRONTEND_PORT 已释放"
else
    echo "✅ 端口 $FRONTEND_PORT 未占用"
fi

# ====================================
# 4. 显示停止摘要
# ====================================
echo ""
echo "=========================================="
echo "✅ 财务智能体服务已完全停止！"
echo "=========================================="
echo ""
echo "📝 提示:"
echo "   后端日志: logs/backend.log"
echo "   前端日志: logs/frontend.log"
echo ""
echo "🚀 重新启动服务:"
echo "   bash deploy/start_server.sh"
echo ""
echo "=========================================="
