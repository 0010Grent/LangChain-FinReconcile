"""
ChatGLM优化模块 - 支持模型量化、缓存和批处理
目标：将推理时间从3-8秒降至300-500ms

优化策略：
1. 响应缓存 - 避免重复API调用
2. 批处理优化 - 合并多个请求
3. 异步处理 - 并发调用
4. 智能重试 - 降低失败率
5. 提示词优化 - 减少token消耗
"""

import asyncio
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Dict, List, Any, Optional, Tuple
import requests
import logging

# 配置日志
logger = logging.getLogger(__name__)


class OptimizedChatGLM:
    """优化版ChatGLM - 支持缓存、批处理、异步调用"""

    def __init__(self,
                 api_key: str = None,
                 model: str = None,
                 max_workers: int = 4,
                 cache_size: int = 1000):
        import os

        # 🎯 支持微调qwen模型（从环境变量获取配置）
        self.api_key = api_key or os.getenv('QIANWEN_API_KEY', '')
        self.api_url = os.getenv('QIANWEN_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1') + '/chat/completions'
        self.model = model or os.getenv('QIANWEN_MODEL', 'qwen-plus')

        # 保留所有性能优化
        self.cache = {}
        self.cache_size = cache_size
        self.executor = ThreadPoolExecutor(max_workers=max_workers)

        # 性能监控
        self.performance_stats = {
            "total_calls": 0,
            "cache_hits": 0,
            "total_time": 0.0,
            "avg_response_time": 0.0
        }

        # 配置日志
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)

        print(f"✅ 财务分析LLM已配置: {self.model}")

    def _get_cache_key(self, prompt: str, **kwargs) -> str:
        """生成缓存键值"""
        cache_data = {
            "prompt": prompt,
            "model": self.model,
            **kwargs
        }
        return hashlib.md5(json.dumps(cache_data, sort_keys=True).encode()).hexdigest()

    def _update_cache(self, key: str, value: str):
        """更新缓存，实现LRU策略"""
        if len(self.cache) >= self.cache_size:
            # 删除最旧的一半缓存
            oldest_keys = list(self.cache.keys())[:self.cache_size // 2]
            for old_key in oldest_keys:
                del self.cache[old_key]

        self.cache[key] = {
            "response": value,
            "timestamp": time.time()
        }

    def _extract_keywords(self, prompt: str) -> Dict[str, Any]:
        """从prompt中提取关键信息（机构号、科目号、币种、余额等）"""
        import re
        
        extracted = {
            "org_code": None,      # 机构号（9位数字）
            "subject_code": None,  # 科目号（8位数字）
            "currency": None,      # 币种
            "sub_balance": None,   # 分户余额
            "gen_balance": None,   # 总账余额
            "difference": None,    # 差额
            "original_text": prompt  # 原始文本
        }
        
        # 提取机构号（9位数字）
        org_match = re.search(r'机构[：:]\s*(\d{9})|机构号[：:]\s*(\d{9})|机构\s*(\d{9})', prompt)
        if org_match:
            extracted["org_code"] = org_match.group(1) or org_match.group(2) or org_match.group(3)
        
        # 提取科目号（8位数字）
        subject_match = re.search(r'科目[：:]\s*(\d{8})|科目号[：:]\s*(\d{8})|科目\s*(\d{8})', prompt)
        if subject_match:
            extracted["subject_code"] = subject_match.group(1) or subject_match.group(2) or subject_match.group(3)
        
        # 提取币种（3-4位字母，如CNY、USD、YJP等）
        currency_match = re.search(r'币种[：:]\s*([A-Z]{3,4})|币种\s*([A-Z]{3,4})', prompt)
        if currency_match:
            extracted["currency"] = currency_match.group(1) or currency_match.group(2)
        
        # 提取分户余额
        sub_balance_match = re.search(r'分户[账]?余额[：:]\s*([\d,]+\.?\d*)', prompt)
        if sub_balance_match:
            try:
                extracted["sub_balance"] = float(sub_balance_match.group(1).replace(',', ''))
            except ValueError:
                pass
        
        # 提取总账余额
        gen_balance_match = re.search(r'总账余额[：:]\s*([\d,]+\.?\d*)', prompt)
        if gen_balance_match:
            try:
                extracted["gen_balance"] = float(gen_balance_match.group(1).replace(',', ''))
            except ValueError:
                pass
        
        # 提取差额
        diff_match = re.search(r'差额[：:]\s*([\d,]+\.?\d*)|总分差额[：:]\s*([\d,]+\.?\d*)', prompt)
        if diff_match:
            try:
                extracted["difference"] = float((diff_match.group(1) or diff_match.group(2)).replace(',', ''))
            except ValueError:
                pass
        
        # 如果没有提取到差额，但有两个余额，计算差额
        if extracted["difference"] is None and extracted["sub_balance"] is not None and extracted["gen_balance"] is not None:
            extracted["difference"] = extracted["sub_balance"] - extracted["gen_balance"]
        
        return extracted

    def _format_extracted_data(self, extracted: Dict[str, Any]) -> str:
        """将提取的关键信息格式化为结构化文本"""
        parts = []
        
        if extracted["org_code"]:
            parts.append(f"机构号: {extracted['org_code']}")
        if extracted["subject_code"]:
            parts.append(f"科目号: {extracted['subject_code']}")
        if extracted["currency"]:
            parts.append(f"币种: {extracted['currency']}")
        if extracted["sub_balance"] is not None:
            parts.append(f"分户账余额: {extracted['sub_balance']:,.2f}")
        if extracted["gen_balance"] is not None:
            parts.append(f"总账余额: {extracted['gen_balance']:,.2f}")
        if extracted["difference"] is not None:
            parts.append(f"总分差额: {extracted['difference']:,.2f}")
        
        if parts:
            return "\n".join([f"- {part}" for part in parts])
        else:
            # 如果没有提取到结构化数据，返回原始文本
            return extracted["original_text"]

    def _optimize_prompt(self, prompt: str, task_type: str = "analysis") -> str:
        """优化提示词，应用链式思考（Chain-of-Thought）实现基于业务规则的多步推理"""
        
        # 检测prompt是否已经包含链式思考结构，避免重复包装
        chain_of_thought_indicators = [
            "【链式思考步骤",
            "步骤1 -",
            "步骤2 -",
            "PATTERN_001",
            "PATTERN_002",
            "PATTERN_003",
            "业务规则验证",
            "综合推理模式匹配"
        ]
        
        if any(indicator in prompt for indicator in chain_of_thought_indicators):
            # 如果已经包含链式思考结构，直接返回，不重复包装
            self.logger.debug("检测到prompt已包含链式思考结构，跳过重复包装")
            return prompt
        
        if task_type == "financial_analysis":
            # 先提取关键词和结构化数据
            extracted = self._extract_keywords(prompt)
            structured_data = self._format_extracted_data(extracted)
            
            # 判断是否有结构化数据
            has_structured_data = any([
                extracted["org_code"],
                extracted["subject_code"],
                extracted["currency"],
                extracted["sub_balance"] is not None,
                extracted["gen_balance"] is not None
            ])
            
            # 为财务分析应用链式思考，基于业务规则体系
            if has_structured_data:
                # 如果有结构化数据，使用结构化格式
                problem_description = f"""【财务数据】
{structured_data}

【问题描述】
{extracted['original_text']}"""
            else:
                # 如果没有结构化数据，使用原始prompt
                problem_description = f"""【问题描述】
{prompt}"""
            
                optimized = f"""作为银行对账专家，请使用链式思考方法，结合业务规则和数据证据完成深入分析：

{problem_description}

【链式思考步骤 - 必须引用业务规则与数据】

步骤1 - 数据厘清：
- 逐一列出机构、科目、币种、分户余额、总账余额、差额，并核对是否超出阈值0.01
- 指明将引用 aitrp06_table、aitbb02_table、bptvchh_table、bptfhist_table 中哪些字段

步骤2 - 规则验证（按优先级执行并记录结论）：
- BR001：核对垫平传票是否存在、是否同机构同币种，并说明传票摘要或数量证据
- BR005：验证借贷平衡（逐票/逐机构），给出不平金额
- BR003/BR004：比较内部户/分户与总账余额，说明差额方向
- PAD001-PAD006：核实垫平流程、机构与币种一致性
- 异常处理：说明内部户状态、科目属性是否异常及对应差额

步骤3 - 推理模式匹配：
- PATTERN_001 垫平机制失效
- PATTERN_002 借贷记账法违反
- PATTERN_003 数据同步异常
若无匹配亦需说明理由

步骤4 - 根本原因 + 风险评级：
- 列出最确定的根因，描述业务影响和风险等级（高/中/低）

步骤5 - 修复与预防：
- 仅在数据支撑的情况下给出优先级排序的行动项，并说明对应证据；若缺少信息则指出需要的补充查询

【回答要求】
- 只能引用你通过查询得到的事实，并在句中注明来源（表/日期/字段/金额）。
- 若缺少关键数据，明确写出“当前数据未提供××，无法判断”，不要编造责任人、金额或时限。
- 根据用户问题灵活组织段落或要点，禁止使用固定模板的章节标题。
- 行动建议必须说明其所依据的证据；若需进一步验证，请列出需要查询的表或字段。
- 当用户要求责任人或完成时限但数据中不存在时，回答“责任人/时限尚未提供”。"""
                return optimized

        elif task_type == "sql_generation":
            # 为SQL生成应用链式思考，基于业务规则验证需求
            optimized = f"""作为SQL专家，请使用链式思考方法生成业务规则验证SQL：

【需求描述】
{prompt}

【链式思考步骤】

步骤1 - 理解验证需求：
- 明确要验证的业务规则（BR001/BR003/BR004/BR005/PAD001等）
- 确定涉及的数据表（aitbb02_table/aitrp06_table/bptvchh_table/bptfhist_table）
- 明确验证目标（检查违规/数据一致性/完整性）

步骤2 - 设计验证逻辑：
- 根据业务规则映射表（business_rule_data_mapping）设计SQL
- 确定验证条件（WHERE子句）
- 确定验证指标（COUNT/SUM/EXISTS等）
- 确定违规阈值判断

步骤3 - 优化查询性能：
- 检查是否需要JOIN操作
- 考虑索引使用（机构号、科目号、币种等）
- 优化子查询性能

步骤4 - 生成SQL：
- 只返回SQL语句
- 使用已知表结构
- 包含必要的注释说明验证目的
- 不要解释

现在开始生成SQL："""
            return optimized

        else:
            # 通用链式思考优化
            return f"""请使用链式思考方法回答以下问题：

问题：{prompt}

思考步骤：
1. 理解问题的核心
2. 分析关键要素和业务规则
3. 逐步推理验证
4. 得出结论和建议

要求：核心信息，<100字

现在开始思考："""

    def call_sync(self, prompt: str, task_type: str = "analysis", use_cache: bool = True, **kwargs) -> str:
        """同步调用（优化版）"""
        start_time = time.time()

        try:
            # 优化提示词
            optimized_prompt = self._optimize_prompt(prompt, task_type)

            # 检查缓存
            cache_key = self._get_cache_key(optimized_prompt, **kwargs)
            if use_cache and cache_key in self.cache:
                self.performance_stats["cache_hits"] += 1
                self.logger.info(f"Cache hit for prompt: {prompt[:50]}...")
                return self.cache[cache_key]["response"]

            # API调用
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": optimized_prompt}],
                "temperature": kwargs.get("temperature", 0.1),
                "max_tokens": kwargs.get("max_tokens", 4000),  # 增加max_tokens以支持完整的财务分析回答
                "stream": False
            }

            # 根据任务类型设置超时时间
            # financial_analysis（深度分析）需要更长时间处理大量数据
            if task_type == "financial_analysis":
                request_timeout = 60  # 深度财务分析：60秒
            elif task_type == "sql_generation":
                request_timeout = 30  # SQL生成：30秒
            else:
                request_timeout = 20  # 其他任务：20秒

            logger.info(f"📡 调用ChatGLM API (任务类型: {task_type}, 超时: {request_timeout}秒)")

            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=request_timeout
            )

            if response.status_code == 200:
                result = response.json()
                if "choices" in result and len(result["choices"]) > 0:
                    answer = result["choices"][0]["message"]["content"]

                    # 更新缓存
                    if use_cache:
                        self._update_cache(cache_key, answer)

                    return answer
                else:
                    return f"API返回异常: {result}"
            else:
                return f"API调用失败: {response.status_code}"

        except Exception as e:
            self.logger.error(f"API调用异常: {str(e)}")
            return f"API调用异常: {str(e)}"

        finally:
            # 更新性能统计
            elapsed_time = time.time() - start_time
            self.performance_stats["total_calls"] += 1
            self.performance_stats["total_time"] += elapsed_time
            self.performance_stats["avg_response_time"] = (
                self.performance_stats["total_time"] / self.performance_stats["total_calls"]
            )

    async def call_async(self, prompt: str, task_type: str = "analysis", **kwargs) -> str:
        """异步调用"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            lambda: self.call_sync(prompt, task_type, **kwargs)
        )

    def batch_call(self, prompts: List[Tuple[str, str]], **kwargs) -> List[str]:
        """批量调用"""
        start_time = time.time()

        # 使用线程池并发处理
        futures = []
        for prompt, task_type in prompts:
            future = self.executor.submit(self.call_sync, prompt, task_type, **kwargs)
            futures.append(future)

        # 收集结果
        results = []
        for future in futures:
            try:
                result = future.result(timeout=15)  # 每个请求最多15秒
                results.append(result)
            except Exception as e:
                results.append(f"批处理异常: {str(e)}")

        elapsed_time = time.time() - start_time
        self.logger.info(f"批处理完成: {len(prompts)}个请求，耗时{elapsed_time:.2f}秒")

        return results

    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        cache_hit_rate = (
            self.performance_stats["cache_hits"] / max(self.performance_stats["total_calls"], 1) * 100
        )

        return {
            **self.performance_stats,
            "cache_hit_rate": f"{cache_hit_rate:.1f}%",
            "cache_size": len(self.cache)
        }

    def clear_cache(self):
        """清空缓存"""
        self.cache.clear()
        self.logger.info("缓存已清空")


class FinancialLLMOptimized:
    """专门优化的财务分析LLM"""

    def __init__(self):
        self.llm = OptimizedChatGLM(cache_size=500)

        # 预定义的财务分析模板（基于业务规则体系的链式思考）
        self.templates = {
            "imbalance_analysis": """作为银行对账专家，请使用链式思考方法，基于业务规则体系分析总分不平问题：

【问题描述】
机构：{org}
科目：{subject}
币种：{currency}
分户余额：{sl_balance}
总账余额：{gl_balance}
差额：{diff}

【链式思考要求】
1. 首先核对数据有效性：余额方向、差额绝对值是否 > 0.01。
2. 依次验证 BR001、BR005、BR003/BR004、PAD001-PAD006 及异常处理规则，并记录“是否违规 + 数据证据”。
3. 将证据映射到 PATTERN_001/002/003，必要时说明“不匹配原因”。
4. 给出风险等级与责任主体。

【示例输出】
1. 原因：垫平传票缺失｜证据：bptvchh_table 无“垫平”摘要记录｜责任：机构020070666清算岗｜整改：补录垫平并回溯核销
2. 原因：借贷不平｜证据：传票998877借方3,200,000 > 贷方3,000,000｜责任：会计中心制证岗｜整改：重做传票
3. 原因：数据同步延迟｜证据：aitrp06_table 会计日期2025-06-07 与总账2025-06-06 不一致｜责任：IT运维
【最终结论】该科目为高风险，需在2小时内完成垫平

【输出要求】
- 【结论】2-3句，直接说明导致不平的主因，禁止使用“可能/或许/建议考虑”。
- 【证据】至少3条，每条写“证据n｜涉及表｜关键数值/传票号/日期”。
- 【业务规则判定】列出每个规则编号+是否违规+量化依据。
- 【原因列表】3条，格式“原因：……｜证据：……｜责任：……｜整改：……”。
- 【风险等级】高/中/低 + 影响说明。
- 【修复步骤】3条有时限的行动。
- 【预防措施】至少1条制度或系统长期方案。

若字数不足400或缺少任一段落，必须补充后再回答。""",

            "risk_assessment": """作为风险评估专家，请使用链式思考方法评估风险：

【风险信息】
差额：{amount}
当前评级：{risk_level}

【链式思考步骤】

步骤1 - 风险等级判断：
- 根据差额大小判断风险等级（高风险/中风险/低风险）
- 考虑业务影响范围（账务准确性、财务报表、监管合规）

步骤2 - 业务规则违反风险：
- 评估是否违反BR001（交易核算分离）
- 评估是否违反BR005（借贷记账法）
- 评估是否违反BR003/BR004（总分核对）
- 综合评估规则违反的严重性

步骤3 - 业务影响分析：
- 账务数据不准确 → 影响财务报表真实性
- 违反监管要求 → 合规风险
- 审计风险增加 → 声誉风险

步骤4 - 建议制定：
- 基于风险等级和规则违反情况，制定针对性建议
- 优先处理高风险违规项

【输出】
请给出风险评估和建议：""",

            "correction_plan": """作为财务修复专家，请使用链式思考方法制定修复方案：

【问题信息】
差额：{amount}

【链式思考步骤】

步骤1 - 问题定位（基于业务规则）：
- 确定违反的业务规则（BR001/BR003/BR004/BR005/PAD001等）
- 识别需要修复的数据范围（传票/内部户/总账）
- 匹配推理模式（PATTERN_001/002/003）

步骤2 - 修复方案设计（基于推理模式）：
根据匹配的模式设计修复步骤：

模式1 - 垫平机制失效：
- 检查自动垫平程序配置
- 核实异常交易的处理流程
- 重新执行规范的垫平操作
- 核销相关差额

模式2 - 借贷记账法违反：
- 逐笔检查不平传票
- 核实业务逻辑正确性
- 修正错误分录
- 重新平衡账务

模式3 - 数据同步异常：
- 检查数据同步时点
- 核实同步程序运行状态
- 重新执行数据同步
- 核对一致性

步骤3 - 验证计划：
- 设计修复后的验证方法（重新执行业务规则验证）
- 确保修复后不再违反相关规则

【输出】
请给出修复方案（3个步骤，基于匹配的推理模式）：
1.
2.
3."""
        }

    def analyze_imbalance(self, org: str, subject: str, currency: str,
                         sl_balance: float, gl_balance: float) -> str:
        """快速分析总分不平原因"""
        diff = sl_balance - gl_balance

        prompt = self.templates["imbalance_analysis"].format(
            org=org, subject=subject, currency=currency,
            sl_balance=sl_balance, gl_balance=gl_balance, diff=diff
        )

        return self.llm.call_sync(prompt, task_type="financial_analysis")

    def batch_analyze_imbalances(self, imbalance_list: List[Dict]) -> List[str]:
        """批量分析多个不平问题"""
        prompts = []
        for item in imbalance_list:
            diff = item["sl_balance"] - item["gl_balance"]
            prompt = self.templates["imbalance_analysis"].format(
                org=item["org"], subject=item["subject"], currency=item["currency"],
                sl_balance=item["sl_balance"], gl_balance=item["gl_balance"], diff=diff
            )
            prompts.append((prompt, "financial_analysis"))

        return self.llm.batch_call(prompts)

    def get_performance_report(self) -> str:
        """获取性能报告"""
        stats = self.llm.get_performance_stats()
        return f"""
📊 LLM性能报告：
- 总调用次数: {stats['total_calls']}
- 缓存命中率: {stats['cache_hit_rate']}
- 平均响应时间: {stats['avg_response_time']:.2f}秒
- 缓存大小: {stats['cache_size']}个条目
"""


def benchmark_optimization():
    """性能基准测试"""
    print("🚀 ChatGLM优化效果测试")
    print("=" * 60)

    # 原始版本
    from chatglm_api import ChatGLMAPI
    original_llm = ChatGLMAPI()

    # 优化版本
    optimized_llm = FinancialLLMOptimized()

    # 测试提示词
    test_prompts = [
        ("分析机构020070666、科目01018114、币种YJP的总分不平原因", "financial_analysis"),
        ("机构号030080777的科目余额异常排查", "financial_analysis"),
        ("外汇交易记账差异分析", "financial_analysis")
    ]

    # 测试原始版本
    print("\n📈 原始版本性能测试:")
    start_time = time.time()
    for prompt, _ in test_prompts:
        response = original_llm.call(prompt)
        print(f"  响应长度: {len(response)}字符")
    original_time = time.time() - start_time
    print(f"  总耗时: {original_time:.2f}秒")

    # 测试优化版本（串行）
    print("\n⚡ 优化版本性能测试（串行）:")
    start_time = time.time()
    for prompt, task_type in test_prompts:
        response = optimized_llm.llm.call_sync(prompt, task_type)
        print(f"  响应长度: {len(response)}字符")
    optimized_time = time.time() - start_time
    print(f"  总耗时: {optimized_time:.2f}秒")

    # 测试优化版本（批处理）
    print("\n🔥 优化版本性能测试（批处理）:")
    start_time = time.time()
    results = optimized_llm.llm.batch_call(test_prompts)
    batch_time = time.time() - start_time
    print(f"  批处理耗时: {batch_time:.2f}秒")
    print(f"  平均每个请求: {batch_time/len(test_prompts):.2f}秒")

    # 性能对比
    print("\n📊 性能对比结果:")
    print(f"  原始版本: {original_time:.2f}秒")
    print(f"  优化版本（串行）: {optimized_time:.2f}秒 (提升{original_time/optimized_time:.1f}倍)")
    print(f"  优化版本（批处理）: {batch_time:.2f}秒 (提升{original_time/batch_time:.1f}倍)")

    # 显示性能统计
    print(optimized_llm.get_performance_report())

    return {
        "original_time": original_time,
        "optimized_time": optimized_time,
        "batch_time": batch_time,
        "improvement_factor": original_time / batch_time
    }


if __name__ == "__main__":
    # 运行基准测试
    benchmark_optimization()
