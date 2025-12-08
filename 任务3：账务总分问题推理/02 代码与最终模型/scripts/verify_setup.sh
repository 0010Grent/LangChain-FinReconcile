#!/bin/bash

# 环境验证脚本
# 用途：检查项目部署前的环境配置是否正确

set -e  # 遇到错误立即退出

echo "=========================================="
echo "📋 财务智能体项目环境验证"
echo "=========================================="
echo ""

# 颜色定义
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 验证结果统计
ERRORS=0
WARNINGS=0

# 检查函数
check_pass() {
    echo -e "${GREEN}✅ $1${NC}"
}

check_fail() {
    echo -e "${RED}❌ $1${NC}"
    ERRORS=$((ERRORS + 1))
}

check_warn() {
    echo -e "${YELLOW}⚠️  $1${NC}"
    WARNINGS=$((WARNINGS + 1))
}

echo "🔍 1. 检查 Python 版本..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d ' ' -f 2)
    PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d '.' -f 1)
    PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d '.' -f 2)

    if [ "$PYTHON_MAJOR" -ge 3 ] && [ "$PYTHON_MINOR" -ge 8 ]; then
        check_pass "Python $PYTHON_VERSION (满足 ≥3.8 要求)"
    else
        check_fail "Python $PYTHON_VERSION (需要 ≥3.8)"
    fi
else
    check_fail "未找到 Python3，请先安装"
fi
echo ""

echo "🔍 2. 检查 Docker 环境..."
if command -v docker &> /dev/null; then
    DOCKER_VERSION=$(docker --version | cut -d ' ' -f 3 | tr -d ',')
    check_pass "Docker $DOCKER_VERSION 已安装"
else
    check_fail "未找到 Docker，请先安装 Docker"
fi

if command -v docker-compose &> /dev/null; then
    COMPOSE_VERSION=$(docker-compose --version | cut -d ' ' -f 4 | tr -d ',')
    check_pass "Docker Compose $COMPOSE_VERSION 已安装"
elif docker compose version &> /dev/null; then
    COMPOSE_VERSION=$(docker compose version --short)
    check_pass "Docker Compose $COMPOSE_VERSION 已安装 (Plugin)"
else
    check_fail "未找到 Docker Compose，请先安装"
fi
echo ""

echo "🔍 3. 检查数据库文件..."
if [ -f "data/financial_data.db" ]; then
    DB_SIZE=$(du -h data/financial_data.db | cut -f1)
    check_pass "数据库文件存在 (大小: $DB_SIZE)"
else
    check_fail "数据库文件不存在: data/financial_data.db"
    echo "   请阅读 data/README.md 获取数据库文件"
fi
echo ""

echo "🔍 4. 检查环境变量配置..."
if [ -f ".env" ]; then
    check_pass ".env 配置文件存在"

    # 检查关键配置项
    if grep -q "CHATGLM_API_KEY=" .env && ! grep -q "CHATGLM_API_KEY=$" .env && ! grep -q "CHATGLM_API_KEY=your_api_key" .env; then
        check_pass "ChatGLM API Key 已配置"
    else
        check_warn "ChatGLM API Key 未配置或使用默认值"
        echo "   系统将使用模拟AI模式（功能受限）"
    fi

    if grep -q "DATABASE_PATH=" .env; then
        DB_PATH=$(grep "DATABASE_PATH=" .env | cut -d '=' -f 2)
        check_pass "数据库路径配置: $DB_PATH"
    else
        check_warn "未配置 DATABASE_PATH，将使用默认值"
    fi
else
    check_fail ".env 配置文件不存在"
    echo "   请复制 .env.example 并配置："
    echo "   cp .env.example .env"
    echo "   nano .env  # 编辑配置"
fi
echo ""

echo "🔍 5. 检查 Docker 配置文件..."
if [ -f "docker-compose.yml" ]; then
    check_pass "docker-compose.yml 存在"
else
    check_fail "docker-compose.yml 不存在"
fi
echo ""

echo "🔍 6. 检查端口占用..."
check_port() {
    PORT=$1
    NAME=$2
    if lsof -Pi :$PORT -sTCP:LISTEN -t >/dev/null 2>&1; then
        check_warn "端口 $PORT ($NAME) 已被占用"
        echo "   请停止占用进程或修改 .env 中的端口配置"
    else
        check_pass "端口 $PORT ($NAME) 可用"
    fi
}

check_port 8000 "FastAPI后端"
check_port 8501 "Streamlit前端"
echo ""

echo "🔍 7. 检查依赖文件..."
if [ -f "requirements.txt" ]; then
    check_pass "requirements.txt 存在"
else
    check_warn "requirements.txt 不存在"
fi
echo ""

echo "🔍 8. 检查目录结构..."
for dir in src data logs docs scripts; do
    if [ -d "$dir" ]; then
        check_pass "目录 $dir/ 存在"
    else
        check_warn "目录 $dir/ 不存在"
    fi
done
echo ""

# 总结
echo "=========================================="
echo "📊 验证结果汇总"
echo "=========================================="

if [ $ERRORS -eq 0 ] && [ $WARNINGS -eq 0 ]; then
    echo -e "${GREEN}✅ 所有检查通过！环境配置正确${NC}"
    echo ""
    echo "🚀 可以开始部署："
    echo "   docker-compose up -d"
    echo ""
    exit 0
elif [ $ERRORS -eq 0 ]; then
    echo -e "${YELLOW}⚠️  有 $WARNINGS 个警告，但可以继续部署${NC}"
    echo ""
    echo "🚀 可以尝试部署："
    echo "   docker-compose up -d"
    echo ""
    exit 0
else
    echo -e "${RED}❌ 发现 $ERRORS 个错误，$WARNINGS 个警告${NC}"
    echo ""
    echo "📖 请先解决上述错误，然后重新运行验证："
    echo "   bash scripts/verify_setup.sh"
    echo ""
    exit 1
fi
