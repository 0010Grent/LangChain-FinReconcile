#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单独导入bptvchh表数据
修复null值处理问题
"""

import duckdb
from pathlib import Path
import time
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def import_bptvchh():
    """导入bptvchh数据"""
    current_dir = Path(__file__).parent.parent
    db_path = current_dir / "data/financial_data.db"
    source_dir = current_dir / "data/20250602-20250610/d2_20250602-20250610_bptvchh"

    logger.info("📊 开始导入bptvchh数据...")
    logger.info(f"数据库: {db_path}")
    logger.info(f"源目录: {source_dir}")

    try:
        conn = duckdb.connect(str(db_path))

        # 获取导入前记录数
        before_count = conn.execute("SELECT COUNT(*) FROM bptvchh_table").fetchone()[0]
        logger.info(f"导入前记录数: {before_count:,}")

        start_time = time.time()

        # 按日期导入
        for date_dir in sorted(source_dir.iterdir()):
            if date_dir.is_dir():
                csv_files = list(date_dir.glob("*.csv"))
                if csv_files:
                    csv_file = csv_files[0]
                    logger.info(f"  导入文件: {csv_file.name}")

                    copy_sql = f"""
                        INSERT INTO bptvchh_table
                        SELECT * FROM read_csv_auto('{csv_file}',
                            header=false,
                            dateformat='%Y-%m-%d',
                            nullstr='null')
                    """
                    conn.execute(copy_sql)

        # 获取导入后记录数
        after_count = conn.execute("SELECT COUNT(*) FROM bptvchh_table").fetchone()[0]
        imported = after_count - before_count

        duration = time.time() - start_time

        logger.info(f"✅ bptvchh数据导入完成!")
        logger.info(f"  导入前: {before_count:,} 条记录")
        logger.info(f"  导入后: {after_count:,} 条记录")
        logger.info(f"  新增: {imported:,} 条记录")
        logger.info(f"  耗时: {duration:.2f} 秒")

        conn.close()
        return True

    except Exception as e:
        logger.error(f"❌ 导入失败: {e}")
        return False

if __name__ == "__main__":
    success = import_bptvchh()
    exit(0 if success else 1)
