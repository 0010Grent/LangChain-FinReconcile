#!/bin/bash
# 财务数据批量导入Shell脚本
# 使用DuckDB CLI工具进行数据导入
# 作者: Claude Code
# 日期: 2025-11-11

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 路径配置
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
DB_PATH="$PROJECT_DIR/data/financial_data.db"
SOURCE_DIR="$PROJECT_DIR/data/20250602-20250610"
LOG_FILE="$PROJECT_DIR/logs/data_import_$(date +%Y%m%d_%H%M%S).log"

# 确保日志目录存在
mkdir -p "$(dirname "$LOG_FILE")"

# 日志函数
log() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')]${NC} $1" | tee -a "$LOG_FILE"
}

log_error() {
    echo -e "${RED}[$(date +'%Y-%m-%d %H:%M:%S')] ERROR:${NC} $1" | tee -a "$LOG_FILE"
}

log_warning() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] WARNING:${NC} $1" | tee -a "$LOG_FILE"
}

# 检查依赖
check_dependencies() {
    log "检查依赖工具..."

    if ! command -v python3 &> /dev/null; then
        log_error "python3 未安装"
        exit 1
    fi

    log "✅ 依赖检查通过"
}

# 检查文件存在性
check_files() {
    log "检查必要文件..."

    if [ ! -f "$DB_PATH" ]; then
        log_error "数据库文件不存在: $DB_PATH"
        exit 1
    fi

    if [ ! -d "$SOURCE_DIR" ]; then
        log_error "源数据目录不存在: $SOURCE_DIR"
        exit 1
    fi

    log "✅ 文件检查通过"
}

# 创建数据库备份
backup_database() {
    log "创建数据库备份..."

    BACKUP_DIR="$PROJECT_DIR/data/backups"
    mkdir -p "$BACKUP_DIR"

    BACKUP_FILE="$BACKUP_DIR/financial_data_backup_$(date +%Y%m%d_%H%M%S).db"
    cp "$DB_PATH" "$BACKUP_FILE"

    log "✅ 备份完成: $BACKUP_FILE"
}

# 获取表记录数
get_table_count() {
    python3 -c "
import duckdb
conn = duckdb.connect('$DB_PATH', read_only=True)
count = conn.execute('SELECT COUNT(*) FROM $1').fetchone()[0]
print(count)
conn.close()
"
}

# 执行Python导入脚本
run_python_import() {
    log "========================================"
    log "开始执行数据导入..."
    log "数据库: $DB_PATH"
    log "源目录: $SOURCE_DIR"
    log "========================================"

    cd "$PROJECT_DIR"
    python3 scripts/data_import_batch.py 2>&1 | tee -a "$LOG_FILE"

    if [ $? -eq 0 ]; then
        log "🎉 数据导入成功完成！"
        return 0
    else
        log_error "💥 数据导入失败，请查看日志: $LOG_FILE"
        return 1
    fi
}

# 主函数
main() {
    echo "========================================"
    echo "  财务数据批量导入工具"
    echo "========================================"
    echo ""

    # 执行检查
    check_dependencies
    check_files

    # 询问是否备份
    read -p "是否创建数据库备份? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        backup_database
    fi

    # 执行导入
    run_python_import

    if [ $? -eq 0 ]; then
        echo ""
        log "✅ 所有操作完成！"
        log "📝 完整日志: $LOG_FILE"
        exit 0
    else
        log_error "❌ 导入过程中出现错误"
        exit 1
    fi
}

# 执行主函数
main