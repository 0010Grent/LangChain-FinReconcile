#!/bin/bash
# 财务智能体本地启动脚本 - Conda环境版本
# 用法: ./start_local.sh

echo "================================================"
echo "🚀 财务智能体 - 本地启动脚本"
echo "================================================"

# 项目根目录
PROJECT_DIR="/Users/mac/Desktop/agent/03"
cd "$PROJECT_DIR"

# 加载.env变量（如果存在）
if [ -f ".env" ]; then
    export $(grep -v '^#' .env | xargs)
fi

# 清理代理环境变量，避免LLM/PandasAI走SOCKS
unset HTTP_PROXY HTTPS_PROXY SOCKS_PROXY ALL_PROXY
unset http_proxy https_proxy socks_proxy all_proxy

# Conda环境
CONDA_ENV="account"
CONDA_PATH="/opt/anaconda3"

# 检查conda环境是否存在
if [ ! -d "$CONDA_PATH/envs/$CONDA_ENV" ]; then
    echo "❌ Conda环境 '$CONDA_ENV' 不存在"
    echo "💡 请先创建环境: conda create -n $CONDA_ENV python=3.11"
    exit 1
fi

echo "✅ 使用Conda环境: $CONDA_ENV (Python 3.11.14)"

# 检查必要文件
if [ ! -f ".env" ]; then
    echo "❌ 未找到 .env 文件"
    echo "💡 请先配置: cp .env.example .env 并填入API密钥"
    exit 1
fi

if [ ! -f "data/financial_data.db" ]; then
    echo "❌ 未找到数据库文件: data/financial_data.db"
    exit 1
fi

echo "✅ 配置文件检查完成"

# 激活conda环境
source "$CONDA_PATH/etc/profile.d/conda.sh"
conda activate $CONDA_ENV

# 检查关键依赖
echo ""
echo "📦 检查依赖包..."
PYTHON_BIN="$CONDA_PATH/envs/$CONDA_ENV/bin/python"

$PYTHON_BIN -c "import fastapi; import streamlit; import langchain; import pandasai; import duckdb" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "❌ 缺少必要的依赖包"
    echo "💡 请安装依赖: pip install -r requirements.txt"
    exit 1
fi

echo "✅ 所有依赖已安装"

# 清理旧进程
echo ""
echo "🧹 清理旧进程..."
pkill -f "uvicorn.*src.api:app" 2>/dev/null
pkill -f "streamlit run src/app.py" 2>/dev/null
sleep 2

# 启动后端服务
echo ""
echo "================================================"
echo "🔧 启动后端服务 (FastAPI)..."
echo "================================================"

cd "$PROJECT_DIR"
nohup $PYTHON_BIN -m uvicorn src.api:app --host 0.0.0.0 --port 8000 --reload > logs/backend.log 2>&1 &
BACKEND_PID=$!

echo "✅ 后端服务已启动 (PID: $BACKEND_PID)"
echo "📝 日志文件: logs/backend.log"
echo "🌐 API地址: http://localhost:8000"

# 等待后端启动
echo ""
echo "⏳ 等待后端服务启动..."
for i in {1..30}; do
    curl -s http://localhost:8000/health > /dev/null 2>&1
    if [ $? -eq 0 ]; then
        echo "✅ 后端服务已就绪"
        break
    fi
    echo -n "."
    sleep 1
done

# 启动前端服务
echo ""
echo "================================================"
echo "🎨 启动前端服务 (Streamlit)..."
echo "================================================"

cd "$PROJECT_DIR"
nohup $CONDA_PATH/envs/$CONDA_ENV/bin/streamlit run src/app.py --server.port 8501 --server.address localhost > logs/frontend.log 2>&1 &
FRONTEND_PID=$!

echo "✅ 前端服务已启动 (PID: $FRONTEND_PID)"
echo "📝 日志文件: logs/frontend.log"
echo "🌐 前端地址: http://localhost:8501"

# 保存进程ID
echo "$BACKEND_PID" > logs/backend.pid
echo "$FRONTEND_PID" > logs/frontend.pid

# 显示启动完成信息
echo ""
echo "================================================"
echo "🎉 财务智能体启动完成！"
echo "================================================"
echo ""
echo "📍 访问地址:"
echo "   前端界面: http://localhost:8501"
echo "   后端API:  http://localhost:8000"
echo "   API文档:  http://localhost:8000/docs"
echo ""
echo "📊 系统架构:"
echo "   前端: Streamlit (端口 8501)"
echo "   后端: FastAPI (端口 8000)"
echo "   智能体: LangChain ReAct Agent"
echo "   数据库: DuckDB (2GB, 59,143条记录)"
echo "   LLM: 阿里云千问 qwen-plus"
echo ""
echo "📝 日志文件:"
echo "   后端: tail -f logs/backend.log"
echo "   前端: tail -f logs/frontend.log"
echo ""
echo "🛑 停止服务:"
echo "   ./stop_local.sh"
echo ""
echo "================================================"

# 等待用户查看
sleep 3
