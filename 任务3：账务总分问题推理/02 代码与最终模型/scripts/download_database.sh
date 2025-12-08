#!/bin/bash
##############################################
# 财务智能体数据库下载脚本
# 用途：下载financial_data.db数据库文件（2.0GB）
##############################################

set -e  # 遇到错误立即退出

echo "======================================================"
echo "  财务智能体 - 数据库下载工具"
echo "======================================================"
echo ""

# 检查data目录是否存在
if [ ! -d "../data" ]; then
    echo "📁 创建data目录..."
    mkdir -p ../data
fi

# 检查数据库是否已存在
if [ -f "../data/financial_data.db" ]; then
    echo "⚠️  数据库文件已存在: data/financial_data.db"
    read -p "是否覆盖？(y/n): " choice
    if [ "$choice" != "y" ]; then
        echo "❌ 取消下载"
        exit 0
    fi
fi

echo ""
echo "📥 数据库下载方式："
echo ""
echo "由于数据库文件较大（2.0GB），请选择以下方式之一："
echo ""
echo "方式1: 阿里云OSS（推荐，国内访问快）"
echo "   链接：[待配置]"
echo "   下载后放置到: data/financial_data.db"
echo ""
echo "方式2: 百度网盘"
echo "   链接：[待配置]"
echo "   提取码：[待配置]"
echo "   下载后放置到: data/financial_data.db"
echo ""
echo "方式3: GitHub Releases"
echo "   访问：https://github.com/[your-repo]/releases"
echo "   下载: financial_data.db"
echo "   放置到: data/financial_data.db"
echo ""
echo "方式4: 自动下载（需要配置云存储URL）"
echo ""

read -p "是否使用自动下载？(需要先配置URL) (y/n): " auto_choice

if [ "$auto_choice" = "y" ]; then
    # 配置你的云存储下载URL
    DATABASE_URL="https://your-cloud-storage-url/financial_data.db"

    if [ "$DATABASE_URL" = "https://your-cloud-storage-url/financial_data.db" ]; then
        echo "❌ 错误：尚未配置下载URL"
        echo "请编辑此脚本，将DATABASE_URL修改为实际的下载地址"
        exit 1
    fi

    echo "📥 开始下载..."
    echo "URL: $DATABASE_URL"

    # 使用wget或curl下载
    if command -v wget &> /dev/null; then
        wget -O ../data/financial_data.db "$DATABASE_URL" --progress=bar:force
    elif command -v curl &> /dev/null; then
        curl -L -o ../data/financial_data.db "$DATABASE_URL" --progress-bar
    else
        echo "❌ 错误：未找到wget或curl命令"
        echo "请手动下载数据库文件"
        exit 1
    fi

    # 验证文件大小
    if [ -f "../data/financial_data.db" ]; then
        FILE_SIZE=$(du -h ../data/financial_data.db | cut -f1)
        echo "✅ 下载完成！文件大小: $FILE_SIZE"

        # 简单验证（检查文件大小是否合理）
        FILE_SIZE_BYTES=$(stat -f%z ../data/financial_data.db 2>/dev/null || stat -c%s ../data/financial_data.db)
        if [ "$FILE_SIZE_BYTES" -lt 1000000000 ]; then
            echo "⚠️  警告：文件大小异常（小于1GB），可能下载不完整"
        fi
    else
        echo "❌ 下载失败"
        exit 1
    fi
else
    echo ""
    echo "请手动下载数据库文件，并放置到以下位置："
    echo "  $(pwd)/../data/financial_data.db"
    echo ""
    echo "下载完成后，运行以下命令验证："
    echo "  bash scripts/verify_database.sh"
fi

echo ""
echo "======================================================"
echo "✅ 数据库准备完成"
echo "======================================================"
echo ""
echo "下一步："
echo "  1. 配置环境变量: cp .env.example .env"
echo "  2. 编辑.env文件，添加ChatGLM API Key"
echo "  3. 启动应用: docker-compose -f docker-compose.dev.yml up -d"
echo ""
