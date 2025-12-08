"""
财务智能体核心包

基于 LangChain ReAct Agent + DuckDB + PandasAI 的智能财务分析系统
专注于银行总分不平问题诊断
"""

from .agent_core import FinancialAgentOptimized
from .chatglm_optimized import OptimizedChatGLM, FinancialLLMOptimized
from .tools_duckdb_optimized import DuckDBToolsOptimized
from .dynamic_batch_inference import OptimizedFinancialProcessor

__version__ = "1.0.0"
__all__ = [
    "FinancialAgentOptimized",
    "OptimizedChatGLM",
    "FinancialLLMOptimized",
    "DuckDBToolsOptimized",
    "OptimizedFinancialProcessor",
]
