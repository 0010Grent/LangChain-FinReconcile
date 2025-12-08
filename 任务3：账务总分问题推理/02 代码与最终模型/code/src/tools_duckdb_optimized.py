"""
DuckDB工具优化版 - 高性能查询和缓存
目标：将数据库查询时间从秒级降至100ms以内

优化策略：
1. 预编译SQL查询
2. 结果缓存和增量更新
3. 查询计划优化
4. 批量操作
5. 索引优化
"""

import duckdb
import json
import time
from functools import lru_cache
from typing import List, Dict, Optional, Any, Tuple
from pathlib import Path
import hashlib


class DuckDBToolsOptimized:
    """DuckDB查询工具类 - 性能优化版"""

    def __init__(self, db_path: str = "financial_data.db",
                 enable_cache: bool = True,
                 cache_size: int = 1000,
                 read_only: bool = True):
        """初始化优化版数据库工具"""

        db_path_obj = Path(db_path)
        if not db_path_obj.exists():
            if read_only:
                raise FileNotFoundError(f"数据库文件不存在: {db_path}")
            db_path_obj.parent.mkdir(parents=True, exist_ok=True)

        self.db_path = db_path
        self.enable_cache = enable_cache
        self.cache = {} if enable_cache else None
        self.cache_size = cache_size
        self.read_only = read_only

        # 性能监控
        self.performance_stats = {
            "total_queries": 0,
            "cache_hits": 0,
            "avg_query_time": 0.0,
            "total_query_time": 0.0
        }

        # 创建数据库连接（使用连接池）
        self.connection = duckdb.connect(db_path, read_only=read_only)

        # 优化数据库配置
        self._optimize_database_settings()

        # 创建索引和视图
        self._ensure_optimized_structures()

        # 预编译常用查询
        self._prepare_compiled_queries()

        print("✅ DuckDB优化工具初始化完成")

    def _optimize_database_settings(self):
        """优化数据库设置"""
        try:
            # 设置内存限制和并行度
            self.connection.execute("SET memory_limit = '4GB'")
            self.connection.execute("SET threads = 4")
            self.connection.execute("SET enable_progress_bar = false")

            # 启用查询优化器 - 兼容不同DuckDB版本
            try:
                self.connection.execute("SET enable_optimizer = true")
            except Exception:
                # 新版DuckDB可能使用不同参数名
                try:
                    self.connection.execute("SET optimizer_enable = true")
                except Exception:
                    print("ℹ️ 查询优化器参数跳过（版本兼容性）")

            # 🔧 DuckDB版本兼容性修复 - profiling设置
            try:
                # 新版本DuckDB使用no_output格式
                self.connection.execute("SET enable_profiling = no_output")
            except Exception:
                # 旧版本兼容
                try:
                    self.connection.execute("SET enable_profiling = false")
                except Exception:
                    # 如果都失败，使用disable命令
                    try:
                        self.connection.execute("SET profiling_output_type = no_output")
                    except Exception:
                        print("ℹ️ Profiling设置跳过（版本兼容性）")

            print("✅ 数据库设置优化完成")
        except Exception as e:
            print(f"⚠️ 数据库设置优化失败: {e}")
            print("ℹ️ 数据库优化失败不影响PandasAI功能")

    def _ensure_optimized_structures(self):
        """创建优化的索引和视图"""
        try:
            if self.read_only:
                print("📖 数据库为只读模式，跳过索引创建")
                return

            # 检查是否为只读模式
            try:
                # 尝试创建临时表以检测权限
                self.connection.execute("CREATE TEMP TABLE test_write AS SELECT 1")
                self.connection.execute("DROP TABLE test_write")

                # 有写权限，创建索引
                print("🔧 创建性能优化索引...")

                # 为aitrp06_table创建复合索引
                self.connection.execute("""
                    CREATE INDEX IF NOT EXISTS idx_aitrp06_compound
                    ON aitrp06_table(机构号, 科目号, 币种, 总分差额)
                """)

                # 为aitbb02_table创建复合索引
                self.connection.execute("""
                    CREATE INDEX IF NOT EXISTS idx_aitbb02_compound
                    ON aitbb02_table(机构号, 科目号, 币种)
                """)

                # 为bptvchh_table创建索引
                self.connection.execute("""
                    CREATE INDEX IF NOT EXISTS idx_bptvchh_org_subject
                    ON bptvchh_table(账务机构号, 科目号, 会计日期)
                """)

                print("✅ 索引创建完成")

            except Exception:
                print("📖 数据库为只读模式，跳过索引创建")

        except Exception as e:
            print(f"⚠️ 索引创建失败: {e}")

    def _prepare_compiled_queries(self):
        """预编译常用查询"""
        self.compiled_queries = {
            "list_imbalances_all": """
                SELECT 机构号, 科目号, 币种, 分户账余额, 总账余额, 总分差额,
                       ABS(总分差额) as abs_diff
                FROM aitrp06_table
                WHERE ABS(总分差额) > 0.01
                ORDER BY ABS(总分差额) DESC
                LIMIT ?
            """,

            "list_imbalances_by_subject": """
                SELECT 机构号, 科目号, 币种, 分户账余额, 总账余额, 总分差额,
                       ABS(总分差额) as abs_diff
                FROM aitrp06_table
                WHERE ABS(总分差额) > 0.01 AND 科目号 = ?
                ORDER BY ABS(总分差额) DESC
                LIMIT ?
            """,

            "get_balance_details": """
                SELECT 机构号, 科目号, 币种, 分户账余额, 总账余额, 总分差额
                FROM aitrp06_table
                WHERE 机构号 = ? AND 科目号 = ? AND 币种 = ?
            """,

            "count_imbalances": """
                SELECT COUNT(*) as total_count,
                       SUM(ABS(总分差额)) as total_abs_diff,
                       AVG(ABS(总分差额)) as avg_abs_diff,
                       MAX(ABS(总分差额)) as max_abs_diff
                FROM aitrp06_table
                WHERE ABS(总分差额) > 0.01
            """,

            "get_voucher_summary": """
                SELECT COUNT(*) as voucher_count,
                       SUM(CASE WHEN 借贷方标志 = 'D' THEN 金额 ELSE 0 END) as debit_total,
                       SUM(CASE WHEN 借贷方标志 = 'C' THEN 金额 ELSE 0 END) as credit_total
                FROM bptvchh_table
                WHERE 账务机构号 = ? AND 科目号 = ? AND 货币符 = ?
                LIMIT 1000
            """
        }

        # 预编译准备语句
        for name, sql in self.compiled_queries.items():
            try:
                # DuckDB会自动缓存查询计划
                self.connection.execute(f"PREPARE {name} AS {sql}")
            except Exception as e:
                print(f"⚠️ 预编译查询 {name} 失败: {e}")

    def _get_cache_key(self, method_name: str, *args, **kwargs) -> str:
        """生成缓存键"""
        cache_data = {
            "method": method_name,
            "args": args,
            "kwargs": kwargs
        }
        return hashlib.md5(json.dumps(cache_data, sort_keys=True, default=str).encode()).hexdigest()

    def _cache_result(self, key: str, result: Any):
        """缓存查询结果"""
        if not self.enable_cache:
            return

        if len(self.cache) >= self.cache_size:
            # 删除最旧的一半缓存
            oldest_keys = list(self.cache.keys())[:self.cache_size // 2]
            for old_key in oldest_keys:
                del self.cache[old_key]

        self.cache[key] = {
            "result": result,
            "timestamp": time.time()
        }

    def _get_cached_result(self, key: str, max_age: int = 300) -> Optional[Any]:
        """获取缓存结果"""
        if not self.enable_cache or key not in self.cache:
            return None

        cached_item = self.cache[key]
        if time.time() - cached_item["timestamp"] > max_age:
            del self.cache[key]
            return None

        self.performance_stats["cache_hits"] += 1
        return cached_item["result"]

    def list_imbalances_fast(self, subject_code: Optional[str] = None, top_k: int = 10) -> List[Dict]:
        """快速列出不平科目（优化版）"""
        start_time = time.time()

        # 检查缓存
        cache_key = self._get_cache_key("list_imbalances", subject_code, top_k)
        cached_result = self._get_cached_result(cache_key)
        if cached_result is not None:
            return cached_result

        try:
            if subject_code:
                # 使用预编译查询
                df = self.connection.execute(
                    "EXECUTE list_imbalances_by_subject",
                    [subject_code, top_k]
                ).df()
            else:
                # 使用预编译查询
                df = self.connection.execute(
                    "EXECUTE list_imbalances_all",
                    [top_k]
                ).df()

            result = df.to_dict('records') if not df.empty else []

            # 缓存结果
            self._cache_result(cache_key, result)

            return result

        except Exception as e:
            print(f"查询失败: {e}")
            return []
        finally:
            # 更新性能统计
            query_time = time.time() - start_time
            self.performance_stats["total_queries"] += 1
            self.performance_stats["total_query_time"] += query_time
            self.performance_stats["avg_query_time"] = (
                self.performance_stats["total_query_time"] /
                self.performance_stats["total_queries"]
            )

    def get_imbalance_stats_fast(self) -> Dict[str, Any]:
        """快速获取不平科目统计（优化版）"""
        cache_key = self._get_cache_key("get_imbalance_stats")
        cached_result = self._get_cached_result(cache_key, max_age=600)  # 10分钟缓存
        if cached_result is not None:
            return cached_result

        try:
            # 使用预编译查询
            result = self.connection.execute("EXECUTE count_imbalances").fetchone()

            stats = {
                "total_imbalances": result[0],
                "total_abs_difference": float(result[1]),
                "avg_abs_difference": float(result[2]),
                "max_abs_difference": float(result[3])
            }

            # 缓存结果
            self._cache_result(cache_key, stats)

            return stats

        except Exception as e:
            print(f"统计查询失败: {e}")
            return {}

    def explain_imbalance_fast(self, org_id: str, subject_code: str, currency: str) -> Dict[str, Any]:
        """快速分析具体不平原因（优化版）"""
        start_time = time.time()

        # 检查缓存
        cache_key = self._get_cache_key("explain_imbalance", org_id, subject_code, currency)
        cached_result = self._get_cached_result(cache_key)
        if cached_result is not None:
            return cached_result

        try:
            # 使用预编译查询获取基本信息
            balance_result = self.connection.execute(
                "EXECUTE get_balance_details",
                [org_id, subject_code, currency]
            ).fetchone()

            if not balance_result:
                return {"error": f"未找到 {org_id}/{subject_code}/{currency} 的数据"}

            # 获取传票汇总信息
            voucher_summary = self.connection.execute(
                "EXECUTE get_voucher_summary",
                [int(org_id), subject_code, self._map_currency_to_code(currency)]
            ).fetchone()

            # 构建分析结果
            sl_balance = float(balance_result[3])
            gl_balance = float(balance_result[4])
            diff = float(balance_result[5])

            result = {
                "compare": {
                    "机构号": org_id,
                    "科目号": subject_code,
                    "币种": currency,
                    "分户账余额": sl_balance,
                    "总账余额": gl_balance,
                    "总分差额": diff,
                    "f_balance_mismatch": abs(diff) > 0.01,
                    "f_large_amount": abs(diff) > 10000
                },
                "score": {
                    "f_missing_detail_data": voucher_summary[0] == 0 if voucher_summary else True,
                    "f_sl_zero_gl_nonzero": abs(sl_balance) < 0.01 and abs(gl_balance) > 0.01,
                    "f_sl_nonzero_gl_zero": abs(sl_balance) > 0.01 and abs(gl_balance) < 0.01,
                    "f_opposite_signs": sl_balance * gl_balance < 0,
                    "f_large_amount": abs(diff) > 10000,
                    "account_type": self._determine_account_type(subject_code)
                },
                "voucher_stats": {
                    "count": voucher_summary[0] if voucher_summary else 0,
                    "debit_total": float(voucher_summary[1]) if voucher_summary else 0.0,
                    "credit_total": float(voucher_summary[2]) if voucher_summary else 0.0
                } if voucher_summary else {},
                "query_time": time.time() - start_time
            }

            # 缓存结果
            self._cache_result(cache_key, result)

            return result

        except Exception as e:
            return {"error": f"分析失败: {str(e)}"}

    def batch_explain_imbalances(self, imbalance_list: List[Tuple[str, str, str]]) -> List[Dict[str, Any]]:
        """批量分析多个不平问题"""
        print(f"🔥 批量分析 {len(imbalance_list)} 个不平问题")
        start_time = time.time()

        results = []
        cache_hits = 0

        for org_id, subject_code, currency in imbalance_list:
            # 检查缓存
            cache_key = self._get_cache_key("explain_imbalance", org_id, subject_code, currency)
            cached_result = self._get_cached_result(cache_key)

            if cached_result is not None:
                cache_hits += 1
                results.append(cached_result)
            else:
                result = self.explain_imbalance_fast(org_id, subject_code, currency)
                results.append(result)

        batch_time = time.time() - start_time
        print(f"✅ 批量分析完成: {batch_time:.2f}s, 缓存命中: {cache_hits}/{len(imbalance_list)}")

        return results

    def _map_currency_to_code(self, currency: str) -> str:
        """映射币种代码"""
        mapping = {
            "YCN": "615", "DUS": "084", "YJP": "239",
            "DHK": "434", "DAU": "603", "REU": "978"
        }
        return mapping.get(currency, currency)

    def _determine_account_type(self, subject_code: str) -> str:
        """确定科目类型"""
        if subject_code.startswith("1"):
            return "ASSET"
        elif subject_code.startswith("2"):
            return "LIABILITY"
        elif subject_code.startswith("3"):
            return "EQUITY"
        elif subject_code.startswith("4"):
            return "REVENUE"
        elif subject_code.startswith("5"):
            return "EXPENSE"
        else:
            return "OTHER"

    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        cache_hit_rate = (
            self.performance_stats["cache_hits"] /
            max(self.performance_stats["total_queries"], 1) * 100
        )

        return {
            **self.performance_stats,
            "cache_hit_rate": f"{cache_hit_rate:.1f}%",
            "cache_size": len(self.cache) if self.cache else 0
        }

    def clear_cache(self):
        """清空缓存"""
        if self.cache:
            self.cache.clear()
            print("🗑️ 查询缓存已清空")

    # 保持与原版兼容的接口
    def list_imbalances(self, subject_code: Optional[str] = None, top_k: int = 10) -> List[Dict]:
        """兼容接口：列出不平科目"""
        return self.list_imbalances_fast(subject_code, top_k)

    def explain_imbalance(self, org_id: str, subject_code: str, currency: str) -> Dict[str, Any]:
        """兼容接口：分析不平原因"""
        return self.explain_imbalance_fast(org_id, subject_code, currency)

    def get_vouchers(self, org_id: str, subject_code: str, currency: str) -> List[Dict]:
        """获取传票明细（保持原接口）"""
        try:
            currency_code = self._map_currency_to_code(currency)

            sql = """
                SELECT 借贷方标志, 红蓝字标志, 交易日期, 金额, 会计日期,
                       传票号, 账号, 科目号, 货币符
                FROM bptvchh_table
                WHERE 账务机构号 = ? AND 科目号 = ? AND 货币符 = ?
                ORDER BY 会计日期 DESC, 传票号
                LIMIT 100
            """

            df = self.connection.execute(sql, [int(org_id), subject_code, currency_code]).df()
            return df.to_dict('records') if not df.empty else []

        except Exception as e:
            print(f"传票查询失败: {e}")
            return []

    def get_txns(self, org_id: str, subject_code: str, currency: str) -> List[Dict]:
        """获取交易明细（保持原接口）"""
        try:
            currency_code = self._map_currency_to_code(currency)

            sql = """
                SELECT 会计日期, 账号, 借贷方标识, 记账账号,
                       交易币种, 交易金额, 当前余额, 传票号
                FROM bptfhist_table
                WHERE 账号 LIKE ? AND 交易币种 = ?
                ORDER BY 会计日期 DESC
                LIMIT 50
            """

            account_pattern = f"{org_id}%{subject_code}%"
            df = self.connection.execute(sql, [account_pattern, currency_code]).df()
            return df.to_dict('records') if not df.empty else []

        except Exception as e:
            print(f"交易查询失败: {e}")
            return []


def benchmark_database_performance():
    """数据库性能基准测试"""
    print("🚀 DuckDB工具性能基准测试")
    print("=" * 60)

    # 创建原版和优化版工具
    try:
        from tools_duckdb import DuckDBTools
        original_tools = DuckDBTools("financial_data.db")
        print("✅ 原版DuckDB工具加载成功")
    except:
        print("⚠️ 原版DuckDB工具加载失败，仅测试优化版")
        original_tools = None

    optimized_tools = DuckDBToolsOptimized("financial_data.db")
    print("✅ 优化版DuckDB工具加载成功")

    # 测试查询
    test_cases = [
        ("list_imbalances", (), {"top_k": 10}),
        ("list_imbalances", (), {"subject_code": "01018114", "top_k": 5}),
        ("explain_imbalance", ("020070666", "01018114", "YJP"), {}),
        ("explain_imbalance", ("030080777", "01018114", "YCN"), {}),
    ]

    # 测试原版性能
    if original_tools:
        print("\n📈 原版DuckDB工具性能测试:")
        start_time = time.time()
        for i, (method, args, kwargs) in enumerate(test_cases, 1):
            print(f"  测试 {i}/{len(test_cases)}: {method}")
            result = getattr(original_tools, method)(*args, **kwargs)
            print(f"    结果: {len(result) if isinstance(result, list) else 'dict'}")
        original_time = time.time() - start_time
        print(f"  原版总耗时: {original_time:.2f}秒")

    # 测试优化版性能
    print("\n⚡ 优化版DuckDB工具性能测试:")
    start_time = time.time()
    for i, (method, args, kwargs) in enumerate(test_cases, 1):
        print(f"  测试 {i}/{len(test_cases)}: {method}")
        method_name = method + "_fast" if hasattr(optimized_tools, method + "_fast") else method
        result = getattr(optimized_tools, method_name)(*args, **kwargs)
        print(f"    结果: {len(result) if isinstance(result, list) else 'dict'}")
    optimized_time = time.time() - start_time
    print(f"  优化版总耗时: {optimized_time:.2f}秒")

    # 测试缓存效果
    print("\n🔥 缓存效果测试:")
    start_time = time.time()
    for _ in range(3):  # 重复查询3次
        optimized_tools.list_imbalances_fast(top_k=10)
        optimized_tools.explain_imbalance_fast("020070666", "01018114", "YJP")
    cache_time = time.time() - start_time
    print(f"  缓存测试耗时: {cache_time:.2f}秒")

    # 性能对比
    print("\n📊 性能对比结果:")
    if original_tools:
        print(f"  原版工具: {original_time:.2f}秒")
        print(f"  优化版工具: {optimized_time:.2f}秒 (提升{original_time/optimized_time:.1f}倍)")
        print(f"  缓存效果: {cache_time:.2f}秒 (提升{optimized_time/cache_time:.1f}倍)")
    else:
        print(f"  优化版工具: {optimized_time:.2f}秒")
        print(f"  缓存效果: {cache_time:.2f}秒")

    # 显示性能统计
    stats = optimized_tools.get_performance_stats()
    print(f"\n📊 优化版工具性能统计:")
    print(f"  总查询次数: {stats['total_queries']}")
    print(f"  缓存命中率: {stats['cache_hit_rate']}")
    print(f"  平均查询时间: {stats['avg_query_time']:.3f}秒")


if __name__ == "__main__":
    # 运行基准测试
    benchmark_database_performance()
