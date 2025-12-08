#!/bin/bash
# ============================================================
# 财枢智擎 FinAxis Engine - 本地启动脚本
# ============================================================

set -e

echo "🚀 启动财枢智擎 FinAxis Engine..."

# 检查Python版本
python_version=$(python3 --version 2>&1 | cut -d' ' -f2 | cut -d'.' -f1,2)
if [[ "$python_version" < "3.11" ]]; then
    echo "❌ 错误: 需要Python 3.11+，当前版本: $python_version"
    exit 1
fi

# 检查.env文件
if [ ! -f ".env" ]; then
    echo "⚠️  未找到.env文件，正在从模板创建..."
    cp .env.example .env
    echo "📝 请编辑 .env 文件并填入您的API密钥"
    exit 1
fi

# 检查数据库文件
if [ ! -f "data/financial_data.db" ]; then
    echo "⚠️  警告: 未找到数据库文件 data/financial_data.db"
    echo "📥 请将数据库文件放置到 data/ 目录"
fi

# 启动后端API服务
echo "📡 启动FastAPI后端服务 (端口8000)..."
cd "任务3：账务总分问题推理/02 代码与最终模型/code"
uvicorn src.api:app --host 0.0.0.0 --port 8000 &
API_PID=$!
cd ../../..

# 等待API启动
sleep 3

# 启动前端服务
echo "🖥️  启动Streamlit前端服务 (端口8501)..."
cd "任务3：账务总分问题推理/02 代码与最终模型/code"
streamlit run src/app.py --server.port 8501 &
FRONTEND_PID=$!
cd ../../..

echo ""
echo "✅ 服务启动完成!"
echo "========================================"
echo "📊 前端界面: http://localhost:8501"
echo "📡 API文档:  http://localhost:8000/docs"
echo "========================================"
echo ""
echo "按 Ctrl+C 停止所有服务"

# 等待退出信号
trap "kill $API_PID $FRONTEND_PID 2>/dev/null; exit" SIGINT SIGTERM
wait
