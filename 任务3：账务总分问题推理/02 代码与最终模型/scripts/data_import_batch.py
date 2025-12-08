#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
财务数据批量导入脚本
支持2025-06-02到2025-06-10时间段的财务数据导入到现有数据库
作者: Claude Code
日期: 2025-11-11
"""

import os
import sys
import duckdb
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import logging
from typing import Dict, List, Tuple
import time

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/data_import.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class FinancialDataImporter:
    """财务数据导入器"""

    def __init__(self, db_path: str, source_dir: str):
        self.db_path = db_path
        self.source_dir = Path(source_dir)
        self.conn = None
        self.import_stats = {
            'aitrp06_table': 0,
            'bptfhist_table': 0,
            'aitbb02_table': 0,
            'bptvchh_table': 0
        }

        # 表结构定义（基于现有数据库分析）
        self.table_schemas = {
            'aitrp06_table': [
                '机构号 VARCHAR',
                '科目号 VARCHAR',
                '币种 VARCHAR',
                '分户账余额 DOUBLE',
                '总账余额 DOUBLE',
                '总分差额 DOUBLE',
                '分区键 BIGINT'
            ],
            'bptfhist_table': [
                '会计日期 DATE',
                '原交易日志号冲正 BIGINT',
                '日志号序号 BIGINT',
                '账号 VARCHAR',
                '传票号 VARCHAR',
                '请求方系统流水号 VARCHAR',
                '借贷方标识 VARCHAR',
                '记账账号 VARCHAR',
                '交易币种 VARCHAR',
                '交易金额 DOUBLE',
                '字段11 VARCHAR',
                '字段12 VARCHAR',
                '字段13 BIGINT',
                '字段14 VARCHAR',
                '分区键 BIGINT'
            ],
            'aitbb02_table': [
                '会计日期 DATE',
                '账号 VARCHAR',
                '机构号 DECIMAL(9,0)',
                '科目号 VARCHAR',
                '币种 VARCHAR',
                '分户账余额 DECIMAL(18,2)',
                '总账余额 DECIMAL(18,2)',
                '分区键 BIGINT'
            ],
            'bptvchh_table': [
                '借贷方标志 VARCHAR',
                '红蓝字标志 VARCHAR',
                '交易日期 DATE',
                '原交易日期 DATE',
                '金额 DOUBLE',
                '会计日期 DATE',
                '交易时间 BIGINT',
                '原传票号 VARCHAR',
                '传票号 VARCHAR',
                '传票套内序列号 BIGINT',
                '字段11 VARCHAR',
                '字段12 VARCHAR',
                '字段13 VARCHAR',
                '字段14 VARCHAR',
                '分区键 BIGINT'
            ]
        }

    def connect_db(self):
        """连接数据库"""
        try:
            self.conn = duckdb.connect(self.db_path)
            logger.info(f"✅ 成功连接数据库: {self.db_path}")
            return True
        except Exception as e:
            logger.error(f"❌ 数据库连接失败: {e}")
            return False

    def close_db(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
            logger.info("🔒 数据库连接已关闭")

    def get_table_count(self, table_name: str) -> int:
        """获取表的记录数"""
        try:
            result = self.conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
            return result[0] if result else 0
        except Exception as e:
            logger.error(f"❌ 获取表{table_name}记录数失败: {e}")
            return 0

    def import_aitrp06_data(self) -> bool:
        """导入aitrp06数据"""
        logger.info("📊 开始导入aitrp06数据...")

        csv_file = self.source_dir / "d4_20250602-20250610_aitrp06.csv"
        if not csv_file.exists():
            logger.error(f"❌ 文件不存在: {csv_file}")
            return False

        try:
            start_time = time.time()
            before_count = self.get_table_count('aitrp06_table')

            # 使用DuckDB的COPY命令直接导入
            copy_sql = f"""
                INSERT INTO aitrp06_table
                SELECT * FROM read_csv_auto('{csv_file}',
                    header=false,
                    columns={{'机构号': 'VARCHAR', '科目号': 'VARCHAR', '币种': 'VARCHAR',
                            '分户账余额': 'DOUBLE', '总账余额': 'DOUBLE', '总分差额': 'DOUBLE',
                            '分区键': 'BIGINT'}})
            """
            self.conn.execute(copy_sql)

            after_count = self.get_table_count('aitrp06_table')
            imported = after_count - before_count
            self.import_stats['aitrp06_table'] = imported

            duration = time.time() - start_time
            logger.info(f"✅ aitrp06数据导入完成: {imported:,}条记录, 耗时{duration:.2f}秒")
            return True

        except Exception as e:
            logger.error(f"❌ aitrp06数据导入失败: {e}")
            return False

    def import_bptfhist_data(self) -> bool:
        """导入bptfhist数据"""
        logger.info("📊 开始导入bptfhist数据...")

        csv_file = self.source_dir / "d3_20250602-20250610_bptfhist.csv"
        if not csv_file.exists():
            logger.error(f"❌ 文件不存在: {csv_file}")
            return False

        try:
            start_time = time.time()
            before_count = self.get_table_count('bptfhist_table')

            # 由于有表头，设置header=true
            copy_sql = f"""
                INSERT INTO bptfhist_table
                SELECT * FROM read_csv_auto('{csv_file}',
                    header=true,
                    dateformat='%Y-%m-%d')
            """
            self.conn.execute(copy_sql)

            after_count = self.get_table_count('bptfhist_table')
            imported = after_count - before_count
            self.import_stats['bptfhist_table'] = imported

            duration = time.time() - start_time
            logger.info(f"✅ bptfhist数据导入完成: {imported:,}条记录, 耗时{duration:.2f}秒")
            return True

        except Exception as e:
            logger.error(f"❌ bptfhist数据导入失败: {e}")
            return False

    def import_aitbb02_data(self) -> bool:
        """导入aitbb02数据（按日期分批）"""
        logger.info("📊 开始导入aitbb02数据...")

        d1_dir = self.source_dir / "d1_20250602-20250610_aitbb02"
        if not d1_dir.exists():
            logger.error(f"❌ 目录不存在: {d1_dir}")
            return False

        try:
            start_time = time.time()
            before_count = self.get_table_count('aitbb02_table')
            total_imported = 0

            # 按日期导入
            for date_dir in sorted(d1_dir.iterdir()):
                if date_dir.is_dir():
                    csv_files = list(date_dir.glob("*.csv"))
                    if csv_files:
                        csv_file = csv_files[0]  # 取第一个CSV文件
                        logger.info(f"  导入文件: {csv_file.name}")

                        copy_sql = f"""
                            INSERT INTO aitbb02_table
                            SELECT * FROM read_csv_auto('{csv_file}',
                                header=false,
                                columns={{'会计日期': 'DATE', '账号': 'VARCHAR', '机构号': 'DECIMAL(9,0)',
                                        '科目号': 'VARCHAR', '币种': 'VARCHAR', '分户账余额': 'DECIMAL(18,2)',
                                        '总账余额': 'DECIMAL(18,2)', '分区键': 'BIGINT'}},
                                dateformat='%Y-%m-%d')
                        """
                        self.conn.execute(copy_sql)

            after_count = self.get_table_count('aitbb02_table')
            imported = after_count - before_count
            self.import_stats['aitbb02_table'] = imported

            duration = time.time() - start_time
            logger.info(f"✅ aitbb02数据导入完成: {imported:,}条记录, 耗时{duration:.2f}秒")
            return True

        except Exception as e:
            logger.error(f"❌ aitbb02数据导入失败: {e}")
            return False

    def import_bptvchh_data(self) -> bool:
        """导入bptvchh数据（按日期分批）"""
        logger.info("📊 开始导入bptvchh数据...")

        d2_dir = self.source_dir / "d2_20250602-20250610_bptvchh"
        if not d2_dir.exists():
            logger.error(f"❌ 目录不存在: {d2_dir}")
            return False

        try:
            start_time = time.time()
            before_count = self.get_table_count('bptvchh_table')

            # 按日期导入
            for date_dir in sorted(d2_dir.iterdir()):
                if date_dir.is_dir():
                    csv_files = list(date_dir.glob("*.csv"))
                    if csv_files:
                        csv_file = csv_files[0]  # 取第一个CSV文件
                        logger.info(f"  导入文件: {csv_file.name}")

                        copy_sql = f"""
                            INSERT INTO bptvchh_table
                            SELECT * FROM read_csv_auto('{csv_file}',
                                header=false,
                                dateformat='%Y-%m-%d',
                                nullstr='null')
                        """
                        self.conn.execute(copy_sql)

            after_count = self.get_table_count('bptvchh_table')
            imported = after_count - before_count
            self.import_stats['bptvchh_table'] = imported

            duration = time.time() - start_time
            logger.info(f"✅ bptvchh数据导入完成: {imported:,}条记录, 耗时{duration:.2f}秒")
            return True

        except Exception as e:
            logger.error(f"❌ bptvchh数据导入失败: {e}")
            return False

    def run_import(self) -> bool:
        """执行完整的数据导入流程"""
        logger.info("🚀 开始批量数据导入...")
        start_time = time.time()

        if not self.connect_db():
            return False

        try:
            # 记录导入前的状态
            logger.info("📋 导入前数据统计:")
            for table in self.import_stats.keys():
                count = self.get_table_count(table)
                logger.info(f"  {table}: {count:,} 条记录")

            success_count = 0

            # 依次导入各个数据集
            if self.import_aitrp06_data():
                success_count += 1

            if self.import_bptfhist_data():
                success_count += 1

            if self.import_aitbb02_data():
                success_count += 1

            if self.import_bptvchh_data():
                success_count += 1

            # 输出导入结果统计
            total_duration = time.time() - start_time
            total_imported = sum(self.import_stats.values())

            logger.info("📈 导入完成统计:")
            logger.info(f"  成功导入表数: {success_count}/4")
            logger.info(f"  总导入记录数: {total_imported:,}")
            logger.info(f"  总耗时: {total_duration:.2f}秒")

            for table, count in self.import_stats.items():
                if count > 0:
                    logger.info(f"  {table}: +{count:,} 条记录")

            return success_count == 4

        finally:
            self.close_db()

    def create_backup(self) -> str:
        """创建数据库备份"""
        backup_dir = Path("data/backups")
        backup_dir.mkdir(exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_dir / f"financial_data_backup_{timestamp}.db"

        try:
            import shutil
            shutil.copy2(self.db_path, backup_path)
            logger.info(f"📦 数据库备份完成: {backup_path}")
            return str(backup_path)
        except Exception as e:
            logger.error(f"❌ 备份失败: {e}")
            return ""

def main():
    """主函数"""
    # 设置路径
    current_dir = Path(__file__).parent.parent
    db_path = current_dir / "data/financial_data.db"
    source_dir = current_dir / "data/20250602-20250610"

    # 确保日志目录存在
    log_dir = current_dir / "logs"
    log_dir.mkdir(exist_ok=True)

    logger.info("=" * 60)
    logger.info("财务数据批量导入工具启动")
    logger.info(f"数据库路径: {db_path}")
    logger.info(f"源数据目录: {source_dir}")
    logger.info("=" * 60)

    # 检查文件存在性
    if not db_path.exists():
        logger.error(f"❌ 数据库文件不存在: {db_path}")
        sys.exit(1)

    if not source_dir.exists():
        logger.error(f"❌ 源数据目录不存在: {source_dir}")
        sys.exit(1)

    # 创建导入器并执行导入
    importer = FinancialDataImporter(str(db_path), str(source_dir))

    # 可选：创建备份
    backup_path = importer.create_backup()
    if backup_path:
        logger.info(f"💾 建议先备份数据库，备份文件: {backup_path}")

    # 执行导入
    success = importer.run_import()

    if success:
        logger.info("🎉 所有数据导入成功！")
        sys.exit(0)
    else:
        logger.error("💥 数据导入失败，请查看错误日志")
        sys.exit(1)

if __name__ == "__main__":
    main()