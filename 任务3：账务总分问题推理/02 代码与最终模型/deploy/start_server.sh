#!/bin/bash

# ====================================
# 财务智能体服务器启动脚本 (生产环境)
# 适用于：阿里云Linux + 宝塔面板
# Python版本：3.11+（使用虚拟环境）
# 最后更新：2025-11-13
# ====================================

set -e  # 遇到错误立即退出

# 🔧 自动检测项目根目录（无需硬编码路径）
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_DIR"

echo "=========================================="
echo "🚀 启动财务智能体服务（生产环境）"
echo "=========================================="
echo "📁 项目目录: $PROJECT_DIR"
echo ""

# ====================================
# 1. 环境变量配置
# ====================================
echo "🔧 加载环境变量..."
if [ -f ".env" ]; then
    set -a
    source .env
    set +a
    echo "✅ 环境变量已加载"
else
    echo "❌ 未找到.env文件，请复制.env.example并配置"
    echo "   cp .env.example .env"
    echo "   nano .env"
    exit 1
fi

# 🔧 禁用所有代理（避免LiteLLM初始化问题）
unset HTTP_PROXY HTTPS_PROXY SOCKS_PROXY ALL_PROXY
unset http_proxy https_proxy socks_proxy all_proxy
echo "✅ 已禁用代理环境变量"

# ====================================
# 2. Python虚拟环境激活
# ====================================
echo ""
echo "🐍 激活Python虚拟环境..."
VENV_PATH="$PROJECT_DIR/venv"

if [ ! -d "$VENV_PATH" ]; then
    echo "⚠️  虚拟环境不存在，正在创建..."
    python3 -m venv "$VENV_PATH"
    echo "✅ 虚拟环境已创建: $VENV_PATH"

    # 安装依赖
    echo "📦 安装项目依赖..."
    source "$VENV_PATH/bin/activate"
    pip install --upgrade pip
    pip install -r requirements.txt
    echo "✅ 依赖安装完成"
else
    source "$VENV_PATH/bin/activate"
    echo "✅ 虚拟环境已激活: $VENV_PATH"
fi

# ====================================
# 3. 验证关键文件
# ====================================
echo ""
echo "🔍 验证关键文件..."

# 检查数据库文件
if [ ! -f "data/financial_data.db" ]; then
    echo "❌ 未找到数据库文件: data/financial_data.db"
    echo "   请将数据库文件上传到 data/ 目录"
    echo "   参考: data/README.md"
    exit 1
fi

DB_SIZE=$(du -h data/financial_data.db | cut -f1)
echo "✅ 数据库文件存在 (大小: $DB_SIZE)"

# 检查Python包
if ! python -c "import fastapi" 2>/dev/null; then
    echo "❌ FastAPI未安装，请运行: pip install -r requirements.txt"
    exit 1
fi
echo "✅ Python依赖检查通过"

# ====================================
# 4. 创建日志目录
# ====================================
mkdir -p logs
echo "✅ 日志目录已准备: $PROJECT_DIR/logs"

# ====================================
# 5. 停止已有进程（如果存在）
# ====================================
echo ""
echo "🔄 检查并停止已有进程..."

# 停止后端进程
if [ -f "logs/backend.pid" ]; then
    BACKEND_PID=$(cat logs/backend.pid)
    if ps -p $BACKEND_PID > /dev/null 2>&1; then
        echo "⚠️  发现已运行的后端进程 (PID: $BACKEND_PID)，正在停止..."
        kill $BACKEND_PID
        sleep 2
        if ps -p $BACKEND_PID > /dev/null 2>&1; then
            kill -9 $BACKEND_PID
        fi
        rm -f logs/backend.pid
        echo "✅ 后端进程已停止"
    else
        rm -f logs/backend.pid
    fi
fi

# 停止前端进程
if [ -f "logs/frontend.pid" ]; then
    FRONTEND_PID=$(cat logs/frontend.pid)
    if ps -p $FRONTEND_PID > /dev/null 2>&1; then
        echo "⚠️  发现已运行的前端进程 (PID: $FRONTEND_PID)，正在停止..."
        kill $FRONTEND_PID
        sleep 2
        if ps -p $FRONTEND_PID > /dev/null 2>&1; then
            kill -9 $FRONTEND_PID
        fi
        rm -f logs/frontend.pid
        echo "✅ 前端进程已停止"
    else
        rm -f logs/frontend.pid
    fi
fi

# ====================================
# 6. 启动后端服务 (FastAPI)
# ====================================
echo ""
echo "🚀 启动后端服务 (FastAPI)..."

nohup python -m uvicorn src.api:app \
    --host ${HOST:-0.0.0.0} \
    --port ${BACKEND_PORT:-8000} \
    --workers 2 \
    > logs/backend.log 2>&1 &

BACKEND_PID=$!
echo $BACKEND_PID > logs/backend.pid
echo "✅ 后端服务已启动 (PID: $BACKEND_PID)"
echo "   监听地址: http://${HOST:-0.0.0.0}:${BACKEND_PORT:-8000}"
echo "   日志文件: logs/backend.log"

# 等待后端启动
echo "⏳ 等待后端服务启动..."
sleep 5

# 验证后端健康
if curl -s http://localhost:${BACKEND_PORT:-8000}/health > /dev/null; then
    echo "✅ 后端服务健康检查通过"
else
    echo "⚠️  后端服务可能未正常启动，请检查日志: logs/backend.log"
fi

# ====================================
# 7. 启动前端服务 (Streamlit)
# ====================================
echo ""
echo "🎨 启动前端服务 (Streamlit)..."

nohup streamlit run src/app.py \
    --server.port ${FRONTEND_PORT:-8501} \
    --server.address ${HOST:-0.0.0.0} \
    --server.headless true \
    > logs/frontend.log 2>&1 &

FRONTEND_PID=$!
echo $FRONTEND_PID > logs/frontend.pid
echo "✅ 前端服务已启动 (PID: $FRONTEND_PID)"
echo "   访问地址: http://<服务器IP>:${FRONTEND_PORT:-8501}"
echo "   日志文件: logs/frontend.log"

# ====================================
# 8. 显示启动摘要
# ====================================
echo ""
echo "=========================================="
echo "✅ 财务智能体服务启动完成！"
echo "=========================================="
echo ""
echo "📊 服务信息:"
echo "   后端API (FastAPI):    http://<服务器IP>:${BACKEND_PORT:-8000}"
echo "   前端界面 (Streamlit): http://<服务器IP>:${FRONTEND_PORT:-8501}"
echo "   健康检查:             http://<服务器IP>:${BACKEND_PORT:-8000}/health"
echo ""
echo "📁 进程管理:"
echo "   后端PID: $BACKEND_PID (保存在 logs/backend.pid)"
echo "   前端PID: $FRONTEND_PID (保存在 logs/frontend.pid)"
echo ""
echo "📝 日志查看:"
echo "   后端日志: tail -f logs/backend.log"
echo "   前端日志: tail -f logs/frontend.log"
echo ""
echo "🛑 停止服务:"
echo "   bash deploy/stop_server.sh"
echo ""
echo "=========================================="
