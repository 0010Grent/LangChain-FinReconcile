"""
动态批处理和增量推理系统
目标：智能调度和优化查询执行

功能：
1. 动态批处理 - 自动合并相似查询
2. 增量推理 - 基于历史结果的增量更新
3. 智能调度 - 根据系统负载动态调整
4. 结果合并 - 优化批量结果处理
5. 负载均衡 - 避免系统过载
"""

import asyncio
import time
import threading
from collections import defaultdict, deque
from typing import Dict, List, Any, Optional, Callable, Tuple
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed
import heapq
import json


@dataclass
class QueryTask:
    """查询任务"""
    id: str
    query_type: str
    params: Dict[str, Any]
    callback: Optional[Callable] = None
    priority: int = 1
    created_at: float = field(default_factory=time.time)
    batch_key: Optional[str] = None


@dataclass
class BatchResult:
    """批处理结果"""
    task_ids: List[str]
    results: List[Any]
    execution_time: float
    cache_hits: int = 0


class DynamicBatchProcessor:
    """动态批处理器"""

    def __init__(self,
                 max_batch_size: int = 10,
                 max_wait_time: float = 0.1,
                 max_workers: int = 4):
        self.max_batch_size = max_batch_size
        self.max_wait_time = max_wait_time
        self.max_workers = max_workers

        # 任务队列
        self.pending_tasks = defaultdict(list)  # {query_type: [tasks]}
        self.priority_queue = []  # 优先级队列
        self.batch_cache = {}  # 批处理结果缓存

        # 线程池
        self.executor = ThreadPoolExecutor(max_workers=max_workers)

        # 统计信息
        self.stats = {
            "total_tasks": 0,
            "batched_tasks": 0,
            "cache_hits": 0,
            "avg_batch_size": 0.0,
            "avg_execution_time": 0.0
        }

        # 控制标志
        self.running = True
        self.processor_thread = threading.Thread(target=self._process_batches, daemon=True)
        self.processor_thread.start()

    def submit_task(self, task: QueryTask) -> str:
        """提交查询任务"""
        task.batch_key = self._generate_batch_key(task)

        # 添加到待处理队列
        with threading.Lock():
            self.pending_tasks[task.query_type].append(task)
            heapq.heappush(self.priority_queue, (task.priority, task.created_at, task.id))

        self.stats["total_tasks"] += 1
        return task.id

    def _generate_batch_key(self, task: QueryTask) -> str:
        """生成批处理键"""
        # 根据查询类型和参数生成键，相似查询可以批处理
        key_parts = [task.query_type]

        if task.query_type == "list_imbalances":
            # 对于list_imbalances，按subject_code分组
            subject = task.params.get("subject_code", "ALL")
            key_parts.append(f"subject_{subject}")

        elif task.query_type == "explain_imbalance":
            # 对于explain_imbalance，按org_id分组
            org_id = task.params.get("org_id", "")
            key_parts.append(f"org_{org_id[:6]}")  # 只取前6位分组

        return "_".join(key_parts)

    def _process_batches(self):
        """批处理主循环"""
        while self.running:
            try:
                self._execute_ready_batches()
                time.sleep(0.01)  # 短暂休眠
            except Exception as e:
                print(f"批处理异常: {e}")

    def _execute_ready_batches(self):
        """执行就绪的批次"""
        with threading.Lock():
            ready_batches = []

            for query_type, tasks in self.pending_tasks.items():
                if not tasks:
                    continue

                # 检查是否应该执行批次
                oldest_task_age = time.time() - tasks[0].created_at
                should_execute = (
                    len(tasks) >= self.max_batch_size or
                    oldest_task_age >= self.max_wait_time
                )

                if should_execute:
                    batch_tasks = tasks[:self.max_batch_size]
                    self.pending_tasks[query_type] = tasks[self.max_batch_size:]
                    ready_batches.append((query_type, batch_tasks))

            # 清理已处理的任务
            for query_type, batch_tasks in ready_batches:
                for task in batch_tasks:
                    # 从优先级队列中移除（实际实现中可以优化）
                    pass

        # 执行批次
        for query_type, batch_tasks in ready_batches:
            self._execute_batch(query_type, batch_tasks)

    def _execute_batch(self, query_type: str, tasks: List[QueryTask]):
        """执行批次任务"""
        if not tasks:
            return

        print(f"🔥 执行批次: {query_type}, 任务数: {len(tasks)}")
        start_time = time.time()

        try:
            # 根据查询类型执行相应的批处理逻辑
            if query_type == "list_imbalances":
                results = self._batch_list_imbalances(tasks)
            elif query_type == "explain_imbalance":
                results = self._batch_explain_imbalances(tasks)
            else:
                # 默认串行执行
                results = self._default_batch_execution(tasks)

            execution_time = time.time() - start_time

            # 更新统计
            self.stats["batched_tasks"] += len(tasks)
            self.stats["avg_batch_size"] = (
                (self.stats["avg_batch_size"] * (self.stats["batched_tasks"] - len(tasks)) + len(tasks)) /
                self.stats["batched_tasks"]
            )
            self.stats["avg_execution_time"] = (
                (self.stats["avg_execution_time"] * (self.stats["batched_tasks"] - len(tasks)) + execution_time) /
                self.stats["batched_tasks"]
            )

            # 调用回调函数
            for task, result in zip(tasks, results):
                if task.callback:
                    task.callback(result)

            print(f"✅ 批次完成: {len(tasks)}个任务, 耗时{execution_time:.2f}s")

        except Exception as e:
            print(f"❌ 批次执行失败: {e}")
            # 错误处理：调用回调函数返回错误
            for task in tasks:
                if task.callback:
                    task.callback({"error": str(e)})

    def _batch_list_imbalances(self, tasks: List[QueryTask]) -> List[Any]:
        """批量处理list_imbalances查询"""
        # 将相同subject_code的查询合并
        grouped_tasks = defaultdict(list)
        for task in tasks:
            subject_code = task.params.get("subject_code", "ALL")
            grouped_tasks[subject_code].append(task)

        results = []
        for subject_code, group_tasks in grouped_tasks.items():
            # 为每组执行一次查询，然后根据top_k分配结果
            max_top_k = max(task.params.get("top_k", 10) for task in group_tasks)

            # 执行查询（这里需要注入实际的查询函数）
            if hasattr(self, 'db_tools'):
                base_results = self.db_tools.list_imbalances_fast(
                    subject_code if subject_code != "ALL" else None,
                    max_top_k
                )
            else:
                base_results = []  # 占位符

            # 为每个任务分配结果
            for task in group_tasks:
                top_k = task.params.get("top_k", 10)
                task_result = base_results[:top_k]
                results.append(task_result)

        return results

    def _batch_explain_imbalances(self, tasks: List[QueryTask]) -> List[Any]:
        """批量处理explain_imbalance查询"""
        # 收集所有需要分析的案例
        imbalance_cases = []
        for task in tasks:
            org_id = task.params.get("org_id")
            subject_code = task.params.get("subject_code")
            currency = task.params.get("currency")
            imbalance_cases.append((org_id, subject_code, currency))

        # 批量执行分析
        if hasattr(self, 'db_tools'):
            batch_results = self.db_tools.batch_explain_imbalances(imbalance_cases)
        else:
            batch_results = [{"error": "No db_tools available"}] * len(imbalance_cases)

        return batch_results

    def _default_batch_execution(self, tasks: List[QueryTask]) -> List[Any]:
        """默认批次执行（并行）"""
        def execute_single_task(task):
            # 这里需要根据实际情况实现单个任务的执行
            return {"result": f"Executed {task.query_type}", "params": task.params}

        # 使用线程池并行执行
        futures = {self.executor.submit(execute_single_task, task): task for task in tasks}
        results = []

        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                results.append({"error": str(e)})

        return results

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        pending_count = sum(len(tasks) for tasks in self.pending_tasks.values())

        return {
            **self.stats,
            "pending_tasks": pending_count,
            "cache_hit_rate": f"{self.stats['cache_hits'] / max(self.stats['total_tasks'], 1) * 100:.1f}%"
        }

    def stop(self):
        """停止批处理器"""
        self.running = False
        self.processor_thread.join(timeout=1.0)
        self.executor.shutdown(wait=True)


class IncrementalInferenceEngine:
    """增量推理引擎"""

    def __init__(self, cache_size: int = 1000):
        self.cache_size = cache_size
        self.inference_cache = {}  # 推理结果缓存
        self.dependency_graph = defaultdict(set)  # 依赖图
        self.invalidation_queue = deque()  # 失效队列

        # 统计信息
        self.stats = {
            "cache_hits": 0,
            "cache_misses": 0,
            "incremental_updates": 0,
            "full_computations": 0
        }

    def infer(self, query_key: str, dependencies: List[str],
              compute_func: Callable, *args, **kwargs) -> Any:
        """增量推理"""

        # 检查缓存
        if query_key in self.inference_cache:
            cached_item = self.inference_cache[query_key]

            # 检查依赖是否变更
            if self._are_dependencies_valid(query_key, dependencies):
                self.stats["cache_hits"] += 1
                return cached_item["result"]
            else:
                # 依赖变更，需要重新计算
                self._invalidate_cache_item(query_key)

        # 缓存未命中或依赖变更，执行计算
        self.stats["cache_misses"] += 1
        result = compute_func(*args, **kwargs)

        # 缓存结果
        self._cache_inference_result(query_key, result, dependencies)

        return result

    def _are_dependencies_valid(self, query_key: str, dependencies: List[str]) -> bool:
        """检查依赖是否有效"""
        if query_key not in self.inference_cache:
            return False

        cached_deps = self.inference_cache[query_key]["dependencies"]
        return set(dependencies) == set(cached_deps)

    def _cache_inference_result(self, query_key: str, result: Any, dependencies: List[str]):
        """缓存推理结果"""
        if len(self.inference_cache) >= self.cache_size:
            # LRU淘汰
            oldest_key = min(self.inference_cache.keys(),
                           key=lambda k: self.inference_cache[k]["timestamp"])
            self._invalidate_cache_item(oldest_key)

        self.inference_cache[query_key] = {
            "result": result,
            "dependencies": dependencies,
            "timestamp": time.time()
        }

        # 更新依赖图
        for dep in dependencies:
            self.dependency_graph[dep].add(query_key)

    def _invalidate_cache_item(self, query_key: str):
        """使缓存项失效"""
        if query_key in self.inference_cache:
            # 移除依赖关系
            dependencies = self.inference_cache[query_key]["dependencies"]
            for dep in dependencies:
                self.dependency_graph[dep].discard(query_key)

            del self.inference_cache[query_key]

    def invalidate_dependencies(self, changed_dependencies: List[str]):
        """使相关依赖失效"""
        to_invalidate = set()

        for dep in changed_dependencies:
            to_invalidate.update(self.dependency_graph.get(dep, set()))

        for query_key in to_invalidate:
            self._invalidate_cache_item(query_key)
            self.stats["incremental_updates"] += 1

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        total_requests = self.stats["cache_hits"] + self.stats["cache_misses"]
        hit_rate = self.stats["cache_hits"] / max(total_requests, 1) * 100

        return {
            **self.stats,
            "cache_hit_rate": f"{hit_rate:.1f}%",
            "cache_size": len(self.inference_cache),
            "dependency_nodes": len(self.dependency_graph)
        }


class OptimizedFinancialProcessor:
    """优化的财务处理器 - 集成批处理和增量推理"""

    def __init__(self, db_tools, llm_tools):
        self.db_tools = db_tools
        self.llm_tools = llm_tools

        # 初始化批处理器和增量推理引擎
        self.batch_processor = DynamicBatchProcessor(
            max_batch_size=8,
            max_wait_time=0.05,  # 50ms
            max_workers=4
        )

        self.inference_engine = IncrementalInferenceEngine(cache_size=500)

        # 注入依赖
        self.batch_processor.db_tools = db_tools

    async def process_query_async(self, query_type: str, params: Dict[str, Any]) -> Any:
        """异步处理查询"""
        future = asyncio.Future()

        def callback(result):
            future.set_result(result)

        task = QueryTask(
            id=f"{query_type}_{int(time.time() * 1000000)}",
            query_type=query_type,
            params=params,
            callback=callback
        )

        self.batch_processor.submit_task(task)
        return await future

    def process_with_inference(self, query_key: str, dependencies: List[str],
                             compute_func: Callable, *args, **kwargs) -> Any:
        """使用增量推理处理"""
        return self.inference_engine.infer(
            query_key, dependencies, compute_func, *args, **kwargs
        )

    def analyze_imbalance_optimized(self, query: str) -> Dict[str, Any]:
        """优化的不平分析"""
        # 解析查询参数
        params = self._parse_query_params(query)

        # 定义依赖
        dependencies = [
            f"subject_{params.get('subject_code', 'ALL')}",
            f"org_{params.get('org_id', 'ALL')}",
            "imbalance_data"
        ]

        # 使用增量推理
        query_key = f"analyze_{hash(query)}"

        def compute_analysis():
            # 这里实现具体的分析逻辑
            return {
                "status": "success",
                "query": query,
                "params": params,
                "timestamp": time.time()
            }

        return self.process_with_inference(
            query_key, dependencies, compute_analysis
        )

    def _parse_query_params(self, query: str) -> Dict[str, Any]:
        """解析查询参数"""
        # 简化的参数解析
        params = {}

        import re
        subject_match = re.search(r'\b(\d{8})\b', query)
        if subject_match:
            params["subject_code"] = subject_match.group(1)

        org_match = re.search(r'\b(\d{9})\b', query)
        if org_match:
            params["org_id"] = org_match.group(1)

        return params

    def get_performance_report(self) -> str:
        """获取性能报告"""
        batch_stats = self.batch_processor.get_stats()
        inference_stats = self.inference_engine.get_stats()

        return f"""
🚀 **动态批处理和增量推理性能报告**
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📦 **批处理统计**
• 总任务数: {batch_stats['total_tasks']}
• 批处理任务数: {batch_stats['batched_tasks']}
• 平均批次大小: {batch_stats['avg_batch_size']:.1f}
• 平均执行时间: {batch_stats['avg_execution_time']:.3f}s
• 待处理任务: {batch_stats['pending_tasks']}

🧠 **增量推理统计**
• 缓存命中率: {inference_stats['cache_hit_rate']}
• 增量更新次数: {inference_stats['incremental_updates']}
• 完整计算次数: {inference_stats['full_computations']}
• 缓存大小: {inference_stats['cache_size']}
• 依赖节点数: {inference_stats['dependency_nodes']}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"""

    def shutdown(self):
        """关闭处理器"""
        self.batch_processor.stop()


def test_batch_and_incremental_system():
    """测试批处理和增量推理系统"""
    print("🧪 测试动态批处理和增量推理系统")
    print("=" * 60)

    # 模拟数据库和LLM工具
    class MockDBTools:
        def list_imbalances_fast(self, subject_code=None, top_k=10):
            time.sleep(0.1)  # 模拟查询时间
            return [{"org": "123", "subject": subject_code or "01018114", "diff": -1000000}]

        def batch_explain_imbalances(self, cases):
            time.sleep(0.2)  # 模拟批量查询时间
            return [{"org": case[0], "subject": case[1], "currency": case[2], "analysis": "test"}
                   for case in cases]

    class MockLLMTools:
        def analyze(self, data):
            time.sleep(0.1)
            return "AI analysis result"

    # 创建处理器
    db_tools = MockDBTools()
    llm_tools = MockLLMTools()
    processor = OptimizedFinancialProcessor(db_tools, llm_tools)

    # 测试1: 批处理效果
    print("\n1️⃣ 批处理效果测试:")
    start_time = time.time()

    # 提交多个相似任务
    tasks = []
    for i in range(5):
        task = QueryTask(
            id=f"task_{i}",
            query_type="list_imbalances",
            params={"subject_code": "01018114", "top_k": 10}
        )
        processor.batch_processor.submit_task(task)
        tasks.append(task)

    # 等待处理完成
    time.sleep(0.5)
    batch_time = time.time() - start_time
    print(f"  批处理耗时: {batch_time:.2f}s")

    # 测试2: 增量推理效果
    print("\n2️⃣ 增量推理效果测试:")

    # 首次查询
    query1 = "科目01018114总分不平分析"
    start_time = time.time()
    result1 = processor.analyze_imbalance_optimized(query1)
    first_time = time.time() - start_time
    print(f"  首次查询耗时: {first_time:.3f}s")

    # 重复查询（应命中缓存）
    start_time = time.time()
    result2 = processor.analyze_imbalance_optimized(query1)
    second_time = time.time() - start_time
    print(f"  重复查询耗时: {second_time:.3f}s")

    # 显示性能报告
    print(processor.get_performance_report())

    # 清理
    processor.shutdown()


if __name__ == "__main__":
    test_batch_and_incremental_system()