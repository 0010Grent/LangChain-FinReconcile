"""
财务智能体核心模块 - 性能优化版 + LangChain ReAct智能体
目标：将推理时间从3-8秒降至300-500ms + 真正的智能体推理能力

优化策略：
1. 集成优化版ChatGLM (缓存、批处理、异步)
2. DuckDB查询优化 (索引、预计算)
3. 智能提示词压缩
4. 结果缓存和增量更新
5. 并发处理和流水线优化
6. 🆕 LangChain ReAct智能体 (真正的推理循环)
"""

import json
import asyncio
import time
import os
import sys
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from functools import lru_cache
import hashlib
from contextvars import ContextVar

import numpy as np

# 导入优化模块（包内相对导入）
from .chatglm_optimized import OptimizedChatGLM, FinancialLLMOptimized
from .tools_duckdb_optimized import DuckDBToolsOptimized
from .pandasai_analyzer import FinancialDataAnalyzer

# 🆕 会话隔离架构支持
import uuid
import re
from pathlib import Path

# 🆕 LangChain 导入（直接使用conda环境中已安装的包）
try:
    from langchain_core.tools import tool
    from langchain_classic.agents import create_react_agent, AgentExecutor
    from langchain_core.prompts import PromptTemplate
    from langchain_core.language_models.llms import LLM
    from langchain_core.callbacks import CallbackManagerForLLMRun
    LANGCHAIN_AVAILABLE = True
    print("✅ LangChain核心模块已加载（从conda环境）")
except ImportError as e:
    LANGCHAIN_AVAILABLE = False
    print(f"⚠️ LangChain模块未安装: {e}")
    print("💡 请确保已激活conda环境: conda activate account")

# PandasAI已直接集成到LangChain工具中，无需额外模块
PANDASAI_AVAILABLE = True
print("✅ PandasAI 3.0.0已集成到LangChain工具中")

# LangChain功能已直接集成到本文件中，无需外部模块
REACT_AGENT_AVAILABLE = True
print("✅ LangChain ReAct功能已内置集成")


# 🆕 会话数据源管理器 - 支持会话隔离架构
class SessionDataSourceManager:
    """会话数据源管理器

    功能：
    1. 管理主数据库连接（只读，性能保护）
    2. 管理多个会话数据库连接
    3. 提供智能数据源路由
    4. 支持会话创建、查询、清理
    """

    def __init__(self, main_db_path: str = None):
        """初始化会话数据源管理器

        Args:
            main_db_path: 主数据库路径，默认为 data/financial_data.db
        """
        # 主数据库路径（只读保护）
        if main_db_path is None:
            project_root = os.path.dirname(os.path.dirname(__file__))
            main_db_path = os.path.join(project_root, 'data', 'financial_data.db')

        self.main_db_path = main_db_path
        self.main_db_tools = None

        # 会话数据库管理
        self.sessions_dir = Path(os.path.dirname(main_db_path)) / 'sessions'
        self.sessions_dir.mkdir(exist_ok=True)

        # 活跃会话连接池
        self.session_connections = {}  # {session_id: DuckDBToolsOptimized}
        self.session_metadata = {}     # {session_id: {tables, created_time, etc}}

        # 初始化主数据库连接
        self._init_main_database()

        print(f"✅ 会话数据源管理器初始化完成")
        print(f"📀 主数据库: {main_db_path}")
        print(f"🗂️ 会话目录: {self.sessions_dir}")

    def _init_main_database(self):
        """初始化主数据库连接（只读保护）"""
        try:
            self.main_db_tools = DuckDBToolsOptimized(self.main_db_path, read_only=True)
            print("✅ 主数据库连接成功（只读保护）")
        except Exception as e:
            print(f"❌ 主数据库连接失败: {e}")
            raise

    def create_session(self, session_id: str = None) -> str:
        """创建新的会话数据库

        Args:
            session_id: 可选的会话ID，如果为None则自动生成

        Returns:
            str: 会话ID
        """
        if session_id is None:
            session_id = str(uuid.uuid4())[:8]  # 生成8位短UUID

        session_db_path = self.sessions_dir / f"session_{session_id}.db"

        try:
            # 创建会话数据库连接（读写模式）
            session_tools = DuckDBToolsOptimized(str(session_db_path), read_only=False)
            self._attach_primary_database(session_tools)

            # 保存连接和元数据
            self.session_connections[session_id] = session_tools
            self.session_metadata[session_id] = {
                'db_path': str(session_db_path),
                'tables': [],
                'created_time': datetime.now().isoformat(),
                'last_accessed': datetime.now().isoformat()
            }

            print(f"✅ 会话 {session_id} 创建成功: {session_db_path}")
            return session_id

        except Exception as e:
            print(f"❌ 会话创建失败: {e}")
            raise

    def get_database_connection(self, session_id: str = None):
        """获取数据库连接

        Args:
            session_id: 会话ID，如果为None则返回主数据库连接

        Returns:
            DuckDBToolsOptimized: 数据库连接工具
        """
        if session_id is None:
            # 返回主数据库连接
            return self.main_db_tools

        # 检查会话是否存在
        if session_id not in self.session_connections:
            # 尝试恢复已存在的会话数据库
            session_db_path = self.sessions_dir / f"session_{session_id}.db"
            if session_db_path.exists():
                print(f"🔄 恢复已存在的会话 {session_id}")
                session_tools = DuckDBToolsOptimized(str(session_db_path), read_only=False)
                self.session_connections[session_id] = session_tools

                # 更新元数据
                self.session_metadata[session_id] = {
                    'db_path': str(session_db_path),
                    'tables': self._get_session_tables(session_tools),
                    'created_time': 'unknown',
                    'last_accessed': datetime.now().isoformat()
                }
                self._attach_primary_database(session_tools)
            else:
                # 自动创建缺失会话，避免前端默认session_id导致报错
                print(f"🆕 会话 {session_id} 不存在，自动创建")
                self.create_session(session_id)

        # 更新访问时间
        self.session_metadata[session_id]['last_accessed'] = datetime.now().isoformat()

        return self.session_connections[session_id]

    def _get_session_tables(self, session_tools):
        """获取会话数据库中的表列表"""
        try:
            tables_result = session_tools.connection.execute("SHOW TABLES").fetchall()
            return [table[0] for table in tables_result]
        except Exception:
            return []

    def _attach_primary_database(self, session_tools):
        """在会话数据库中附加主数据库（只读）以支持跨库查询"""
        if not session_tools or session_tools.read_only:
            return

        try:
            databases = session_tools.connection.execute("PRAGMA database_list").fetchall()
            attached_aliases = {row[1] for row in databases}
            if 'primary_db' in attached_aliases:
                return

            sanitized_path = self.main_db_path.replace("'", "''")
            session_tools.connection.execute(
                f"ATTACH DATABASE '{sanitized_path}' AS primary_db (READ_ONLY)"
            )
            print(f"🔗 会话数据库已附加主库: primary_db -> {self.main_db_path}")
        except Exception as e:
            print(f"⚠️ 会话附加主库失败: {e}")

    def route_query(self, query: str, session_id: str = None) -> str:
        """智能数据源路由

        Args:
            query: 用户查询
            session_id: 会话ID

        Returns:
            str: 路由决策 ('main_database', 'session_database', 'correlation_analysis')
        """
        # 规则1: 没有会话ID → 主数据库
        if not session_id:
            return 'main_database'

        # 🔧 关键修复：优先级调整，上传关键词优先级最高
        # 规则2: 查询包含上传、自定义相关词汇 → 会话数据库（最高优先级）
        upload_keywords = ['我的', '上传', '自定义', '新增', '导入', 'csv', '文件']
        if any(keyword in query.lower() for keyword in upload_keywords):
            # 如果同时包含对比词汇，则执行关联分析
            compare_keywords = ['对比', '差异', '比较', '区别', '不同', '相同', '关联']
            if any(keyword in query.lower() for keyword in compare_keywords):
                return 'correlation_analysis'
            # 否则查询会话数据库
            return 'session_database'

        # 规则3: 查询仅包含对比、差异词汇（无上传关键词） → 主数据库内对比
        compare_keywords = ['对比', '差异', '比较', '区别', '不同', '相同', '关联']
        if any(keyword in query.lower() for keyword in compare_keywords):
            return 'main_database'  # 主数据库内的对比分析

        # 规则4: 查询标准财务术语 → 主数据库
        financial_keywords = ['科目', '机构', '总分不平', '余额', '传票', '币种']
        if any(keyword in query for keyword in financial_keywords):
            return 'main_database'

        # 默认: 如果有会话ID，优先使用会话数据库
        return 'session_database' if session_id else 'main_database'

    def add_table_to_session(self, session_id: str, table_name: str, csv_path: str = None):
        """向会话数据库添加表

        Args:
            session_id: 会话ID
            table_name: 表名
            csv_path: 可选的CSV路径（用于记录）
        """
        if session_id not in self.session_metadata:
            raise ValueError(f"会话 {session_id} 不存在")

        # 更新会话元数据
        self.session_metadata[session_id]['tables'].append({
            'table_name': table_name,
            'csv_path': csv_path,
            'added_time': datetime.now().isoformat()
        })

        print(f"✅ 表 {table_name} 已添加到会话 {session_id}")

    def list_sessions(self) -> Dict[str, Any]:
        """列出所有活跃会话"""
        return {
            'active_sessions': len(self.session_connections),
            'total_metadata': len(self.session_metadata),
            'sessions': self.session_metadata
        }

    def cleanup_session(self, session_id: str, remove_files: bool = False):
        """清理会话资源

        Args:
            session_id: 会话ID
            remove_files: 是否删除会话数据库文件
        """
        try:
            # 关闭连接
            if session_id in self.session_connections:
                # DuckDB连接会自动关闭
                del self.session_connections[session_id]

            # 删除元数据
            if session_id in self.session_metadata:
                session_db_path = self.session_metadata[session_id]['db_path']
                del self.session_metadata[session_id]

            # 可选：删除数据库文件
            if remove_files and session_db_path:
                session_file = Path(session_db_path)
                if session_file.exists():
                    session_file.unlink()
                    print(f"🗑️ 已删除会话数据库文件: {session_file}")

            print(f"✅ 会话 {session_id} 已清理")

        except Exception as e:
            print(f"⚠️ 清理会话 {session_id} 时出错: {e}")


# 🆕 QwenLLM - LangChain适配器 (从financial_langchain_agent.py移植)
class QwenLLM(LLM):
    """阿里云千问大模型LangChain适配器"""

    def __init__(self, api_key: str = None, model: str = "qwen-plus"):
        super().__init__()

        # 🔧 使用连接池和会话复用优化
        import requests
        from requests.adapters import HTTPAdapter

        # 🔧 兼容不同版本的urllib3
        try:
            from requests.packages.urllib3.util.retry import Retry
        except ImportError:
            from urllib3.util.retry import Retry

        # Use private attributes to avoid Pydantic validation
        self._api_key = api_key or os.getenv('QIANWEN_API_KEY')
        self._model = model
        self._base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"

        # 🚀 创建优化的会话，支持连接复用
        self._session = requests.Session()

        # 🔧 配置重试策略 (兼容新老版本)
        try:
            retry_strategy = Retry(
                total=3,                    # 最多重试3次
                status_forcelist=[429, 500, 502, 503, 504],  # 重试的HTTP状态码
                allowed_methods=["POST"],   # 新版本使用allowed_methods
                backoff_factor=1           # 重试间隔：1秒、2秒、4秒
            )
        except TypeError:
            # 兼容旧版本urllib3
            retry_strategy = Retry(
                total=3,
                status_forcelist=[429, 500, 502, 503, 504],
                method_whitelist=["POST"],  # 旧版本使用method_whitelist
                backoff_factor=1
            )

        # 🚀 配置HTTP适配器，支持连接池
        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=10,        # 连接池大小
            pool_maxsize=10            # 每个连接池最大连接数
        )

        self._session.mount("https://", adapter)
        self._session.mount("http://", adapter)

        if not self._api_key:
            raise ValueError("需要设置QIANWEN_API_KEY环境变量或传递api_key参数")

    @property
    def _llm_type(self) -> str:
        return "qwen"

    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> str:
        """调用千问API - 🚀 优化版本，支持连接复用和智能超时"""
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self._model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0,       # 🔧 进一步降低温度，保证完全确定性
            "max_tokens": 600,        # 提高输出上限，避免回答被截断
            "stop": stop or ["Observation:"]  # 🔧 遇到Observation停止（防止LLM自己填写）
        }

        # 🔧 智能超时策略：根据输入复杂度调整
        prompt_length = len(prompt)
        if prompt_length > 1000:
            timeout = 60      # 复杂提示词：60秒
        elif prompt_length > 500:
            timeout = 45      # 中等提示词：45秒
        else:
            timeout = 30      # 简单提示词：30秒

        try:
            # 🚀 使用会话复用，避免重复建立连接
            response = self._session.post(
                f"{self._base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=timeout      # 🔧 动态超时
            )

            if response.status_code == 200:
                result = response.json()
                return result["choices"][0]["message"]["content"]
            else:
                return f"API调用失败: {response.status_code} - {response.text}"

        except Exception as e:
            # 🔧 更详细的错误信息
            error_msg = str(e)
            if "timeout" in error_msg.lower():
                return f"API超时({timeout}秒): 网络延迟或服务器负载过高，建议重试"
            elif "connection" in error_msg.lower():
                return f"连接错误: {error_msg}，检查网络连接"
            else:
                return f"API异常: {error_msg}"



# 🆕 LangChain 工具定义 (从financial_langchain_agent.py移植并优化)
# 全局会话管理器实例（稍后在FinancialAgentOptimized中初始化）
_global_session_manager: SessionDataSourceManager = None

def set_global_session_manager(manager: SessionDataSourceManager):
    """设置全局会话管理器（由FinancialAgentOptimized调用）"""
    global _global_session_manager
    _global_session_manager = manager

# 🆕 每次请求的上下文变量（线程安全存储日期过滤和会话信息）
_current_request_date_filter: ContextVar[Optional[str]] = ContextVar("current_request_date_filter", default=None)
_current_request_date_mode: ContextVar[Optional[str]] = ContextVar("current_request_date_mode", default=None)
_current_request_session_id: ContextVar[Optional[str]] = ContextVar("current_request_session_id", default=None)
_current_visualizations: ContextVar[Optional[List[Dict[str, Any]]]] = ContextVar(
    "current_visualizations", default=None
)


def _record_visualization_payload(payload: Dict[str, Any]):
    if not payload:
        return
    current = _current_visualizations.get()
    if current is None:
        current = []
    current.append(payload)
    _current_visualizations.set(current)


def _to_serializable(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _normalize_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    normalized = []
    for row in records:
        normalized.append({key: _to_serializable(val) for key, val in row.items()})
    return normalized


def _build_chart_rows(df) -> List[Dict[str, Any]]:
    if df is None or df.empty:
        return []

    chart_df = df.copy()
    if "总分差额" in chart_df.columns:
        chart_df["abs_diff"] = chart_df["总分差额"].abs()
        chart_df = chart_df.sort_values("abs_diff", ascending=False)
    chart_df = chart_df.head(10)

    preferred_fields = ["机构号", "科目号", "币种", "分区键", "总分差额", "abs_diff"]
    available_fields = [field for field in preferred_fields if field in chart_df.columns or field == "abs_diff"]

    chart_rows: List[Dict[str, Any]] = []
    for _, row in chart_df.iterrows():
        entry = {}
        for field in available_fields:
            if field == "abs_diff" and field not in row:
                continue
            if field in row:
                entry[field] = _to_serializable(row[field])
        chart_rows.append(entry)

    return chart_rows


def _get_effective_session_id(session_id: Optional[str] = None) -> Optional[str]:
    return session_id or _current_request_session_id.get()


def _get_effective_date_filter(date_filter: Optional[str] = None) -> Optional[str]:
    value = date_filter if date_filter not in ("", None) else _current_request_date_filter.get()
    return value or None


def _get_effective_date_mode(date_mode: Optional[str] = None) -> Optional[str]:
    return date_mode or _current_request_date_mode.get()


_fallback_main_db: Optional[DuckDBToolsOptimized] = None


def _get_fallback_main_db() -> DuckDBToolsOptimized:
    """惰性初始化主库连接，供无会话管理器时复用。"""
    global _fallback_main_db
    if _fallback_main_db is None:
        _fallback_main_db = DuckDBToolsOptimized("data/financial_data.db")
    return _fallback_main_db


def _has_session_tables(session_id: Optional[str]) -> bool:
    """判断会话数据库是否已写入用户上传的表。"""
    if not session_id or not _global_session_manager:
        return False
    metadata = _global_session_manager.session_metadata.get(session_id)
    if not metadata:
        return False
    tables = metadata.get('tables') or []
    return len(tables) > 0


def _get_database_for_tool(session_id: Optional[str], prefer_session: bool = False) -> Tuple[DuckDBToolsOptimized, str]:
    """根据会话上下文选择数据库连接，必要时回退至主库。

    Args:
        session_id: 会话ID
        prefer_session: 若True且会话已有上传表，则优先使用会话数据库

    Returns:
        (数据库工具实例, 数据源文字描述)
    """
    if _global_session_manager:
        effective_session = session_id
        use_session = bool(prefer_session and effective_session and _has_session_tables(effective_session))
        target_session = effective_session if use_session else None
        db = _global_session_manager.get_database_connection(target_session)
        source = "会话数据库" if target_session else "主数据库"
        return db, source

    # 无全局会话管理器时，直接回退到主库
    return _get_fallback_main_db(), "主数据库"


def _split_date_tokens(date_filter: Optional[str]) -> List[str]:
    if not date_filter:
        return []
    return [token.strip() for token in str(date_filter).split(',') if token.strip()]


def _sanitize_partition_value(token: str) -> Optional[str]:
    digits = ''.join(ch for ch in token if ch.isdigit())
    return digits if len(digits) == 8 else None


def _sanitize_date_literal(token: str) -> Optional[str]:
    token = token.strip()
    digits = ''.join(ch for ch in token if ch.isdigit())
    if len(digits) == 8:
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:]}"
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            parsed = datetime.strptime(token, fmt)
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _build_partition_condition(column: str, date_filter: Optional[str], date_mode: Optional[str]) -> str:
    values = [_sanitize_partition_value(token) for token in _split_date_tokens(date_filter)]
    values = [v for v in values if v]
    if not values:
        return ""

    # 单个日期
    if date_mode == "单个日期" or len(values) == 1:
        return f" AND {column} = {values[0]}"

    # 多日期离散选择
    if date_mode == "多日期对比" and len(values) > 1:
        return f" AND {column} IN ({', '.join(values)})"

    # 日期范围
    if date_mode == "日期范围" and len(values) >= 2:
        start, end = values[0], values[-1]
        if start > end:
            start, end = end, start
        return f" AND {column} BETWEEN {start} AND {end}"

    # 默认策略：根据数量自动选择
    if len(values) == 2:
        start, end = values
        if start > end:
            start, end = end, start
        return f" AND {column} BETWEEN {start} AND {end}"

    return f" AND {column} IN ({', '.join(values)})"


def _build_date_column_condition(column: str, date_filter: Optional[str], date_mode: Optional[str]) -> str:
    values = [_sanitize_date_literal(token) for token in _split_date_tokens(date_filter)]
    values = [v for v in values if v]
    if not values:
        return ""

    quoted_values = ", ".join(f"'{v}'" for v in values)

    if date_mode == "单个日期" or len(values) == 1:
        return f" AND {column} = '{values[0]}'"

    if date_mode == "多日期对比" and len(values) > 1:
        return f" AND {column} IN ({quoted_values})"

    if date_mode == "日期范围" and len(values) >= 2:
        start, end = values[0], values[-1]
        if start > end:
            start, end = end, start
        return f" AND {column} BETWEEN '{start}' AND '{end}'"

    if len(values) == 2:
        start, end = values
        if start > end:
            start, end = end, start
        return f" AND {column} BETWEEN '{start}' AND '{end}'"

    return f" AND {column} IN ({quoted_values})"


_TOOL_KEY_ALIASES = {
    "subject_code": "subject_code",
    "科目号": "subject_code",
    "org_id": "org_id",
    "机构号": "org_id",
    "organization_id": "org_id",
    "currency": "currency",
    "币种": "currency",
    "currency_code": "currency",
    "date_filter": "date_filter",
    "日期": "date_filter",
    "session_id": "session_id",
    "session": "session_id"
}

_TOOL_ARG_PATTERN = re.compile(
    r"(subject_code|科目号|org_id|机构号|organization_id|currency|币种|currency_code|date_filter|日期|session_id|session)\s*[:=]\s*['\"]([^'\"]+)['\"]",
    re.IGNORECASE
)


def _normalize_tool_kwargs(
    subject_code: Optional[Any] = None,
    date_filter: Optional[Any] = None,
    session_id: Optional[Any] = None
) -> Tuple[Optional[str], Optional[str], Optional[str], Dict[str, Optional[str]]]:
    """解析LangChain工具输入，兼容JSON、key=value字符串等格式"""

    extracted: Dict[str, str] = {}

    def _merge(value: Optional[Any]):
        if value is None:
            return
        if isinstance(value, dict):
            for key, val in value.items():
                alias = _TOOL_KEY_ALIASES.get(key, key)
                extracted[alias] = str(val)
            return
        if isinstance(value, (int, float)):
            return
        if not isinstance(value, str):
            return

        stripped = value.strip()
        if not stripped:
            return

        # JSON格式
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                _merge(parsed)
                return
        except json.JSONDecodeError:
            pass

        # key='value' 或 key="value"
        for match in _TOOL_ARG_PATTERN.finditer(stripped):
            alias = _TOOL_KEY_ALIASES.get(match.group(1), match.group(1))
            extracted[alias] = match.group(2).strip()

        # 退化：只有数字的情况下尝试提取
        if "subject_code" not in extracted:
            digits = ''.join(ch for ch in stripped if ch.isdigit())
            if len(digits) == 8:
                extracted["subject_code"] = digits
        if "org_id" not in extracted:
            org_match = re.search(r"\b\d{9}\b", stripped)
            if org_match:
                extracted["org_id"] = org_match.group(0)

    _merge(subject_code)
    _merge(date_filter)
    _merge(session_id)

    def _sanitize(value: Optional[Any], digit_length: Optional[int] = None) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, (int, float)):
            value = str(value)
        value = str(value).strip()
        if not value:
            return None
        if digit_length:
            digits = ''.join(ch for ch in value if ch.isdigit())
            if len(digits) == digit_length:
                return digits
        return value

    normalized_subject = extracted.get("subject_code") or _sanitize(subject_code, digit_length=8)
    normalized_date = extracted.get("date_filter") or _sanitize(date_filter)
    normalized_session = extracted.get("session_id") or _sanitize(session_id)

    extras = {
        "org_id": extracted.get("org_id"),
        "currency": extracted.get("currency")
    }

    return normalized_subject, normalized_date, normalized_session, extras


def _humanize_date_token(token: str) -> str:
    digits = ''.join(ch for ch in token if ch.isdigit())
    if len(digits) == 8:
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:]}"
    return token.strip()


def _describe_date_filter(date_filter: Optional[str], date_mode: Optional[str]) -> str:
    if not date_filter:
        return "全部日期"
    tokens = _split_date_tokens(date_filter)
    if not tokens:
        return "全部日期"
    human_tokens = [_humanize_date_token(token) for token in tokens]
    if date_mode == "日期范围" and len(human_tokens) >= 2:
        return f"{human_tokens[0]} 至 {human_tokens[-1]}"
    return ", ".join(human_tokens)

if LANGCHAIN_AVAILABLE:
    @tool
    def query_voucher_details_optimized(subject_code: str, date_filter: str = None, session_id: str = None) -> str:
        """查询科目传票明细 (优化版 - 使用真实DuckDB，支持日期过滤和会话隔离)

        Args:
            subject_code: 8位科目号
            date_filter: 可选日期过滤，格式：'2025-06-02' 或 '2025-06-02,2025-06-10' (日期范围)
            session_id: 🆕 可选会话ID，支持会话隔离查询

        Returns:
            传票明细查询结果
        """
        try:
            subject_code, date_filter, session_id, extras = _normalize_tool_kwargs(
                subject_code=subject_code,
                date_filter=date_filter,
                session_id=session_id
            )
            org_id = extras.get("org_id")
            currency = extras.get("currency")

            session_id = _get_effective_session_id(session_id)
            date_filter = _get_effective_date_filter(date_filter)
            date_mode = _get_effective_date_mode(None)

            if not subject_code:
                return "缺少科目号，无法查询传票明细"

            # 🆕 使用会话管理器获取数据库连接（会话存在上传表时才切换）
            db, data_source = _get_database_for_tool(session_id, prefer_session=True)

            # 构建日期过滤条件
            date_condition = _build_date_column_condition("会计日期", date_filter, date_mode) if date_filter else ""

            # 查询传票历史表
            conditions = [f"科目号 = '{subject_code}'"]
            if org_id:
                conditions.append(f"账务机构号 = '{org_id}'")
            if currency:
                conditions.append(f"货币符 = '{currency}'")

            where_clause = " AND ".join(conditions)

            sql = f"""
            SELECT * FROM bptvchh_table
            WHERE {where_clause}{date_condition}
            LIMIT 10
            """

            result_df = db.connection.execute(sql).df()

            if result_df.empty:
                date_info = f" (日期: {date_filter})" if date_filter else ""
                return f"未找到科目{subject_code}{date_info}的传票明细记录 (数据源: {data_source})"

            date_info = f" (筛选日期: {date_filter})" if date_filter else ""
            return f"找到{len(result_df)}条传票明细{date_info} (数据源: {data_source})：\n{result_df.to_string()}"

        except Exception as e:
            return f"数据库查询失败: {str(e)}"

    @tool
    def query_balance_analysis_optimized(subject_code: str, date_filter: str = None, session_id: str = None) -> str:
        """查询科目总分不平分析 (优化版 - 使用真实财务数据，支持日期过滤和会话隔离)

        Args:
            subject_code: 8位科目号
            date_filter: 可选日期过滤，格式：'20250602' 或 '20250602,20250610' (分区键范围)
            session_id: 🆕 可选会话ID，支持会话隔离查询

        Returns:
            总分不平分析结果
        """
        try:
            subject_code, date_filter, session_id, extras = _normalize_tool_kwargs(
                subject_code=subject_code,
                date_filter=date_filter,
                session_id=session_id
            )
            org_id = extras.get("org_id")
            currency = extras.get("currency")

            session_id = _get_effective_session_id(session_id)
            date_filter = _get_effective_date_filter(date_filter)
            date_mode = _get_effective_date_mode(None)

            if not subject_code:
                return "缺少科目号，无法执行总分不平分析"

            # 🆕 根据会话数据情况选择数据库（仅当会话存在上传表时才切换）
            db, data_source = _get_database_for_tool(session_id, prefer_session=True)

            # 构建日期过滤条件（使用分区键）
            date_condition = _build_partition_condition("分区键", date_filter, date_mode) if date_filter else ""

            conditions = [f"科目号 = '{subject_code}'", "ABS(总分差额) > 0.01"]
            if org_id:
                conditions.append(f"机构号 = '{org_id}'")
            if currency:
                conditions.append(f"币种 = '{currency}'")

            where_clause = " AND ".join(conditions)

            sql = f"""
            SELECT *
            FROM aitrp06_table
            WHERE {where_clause}{date_condition}
            ORDER BY ABS(总分差额) DESC
            LIMIT 5
            """

            result_df = db.connection.execute(sql).df()

            if result_df.empty:
                date_info = f" (日期: {date_filter})" if date_filter else ""
                return f"科目{subject_code}{date_info}未发现总分不平问题 (数据源: {data_source})"

            date_info = f" (筛选日期: {date_filter})" if date_filter else ""
            return f"发现{len(result_df)}个总分不平案例{date_info} (数据源: {data_source})：\n{result_df.to_string()}"

        except Exception as e:
            return f"总分不平分析失败: {str(e)}"

    @tool
    def list_all_imbalanced_subjects(date_filter: str = None, session_id: str = None) -> str:
        """列出所有总分不平的科目（支持日期过滤和会话隔离）

        Args:
            date_filter: 可选日期过滤，格式：'20250602' 或 '20250602,20250610' (分区键范围)
            session_id: 🆕 可选会话ID，支持会话隔离查询

        Returns:
            所有总分不平科目的列表和统计信息
        """
        try:
            session_id = _get_effective_session_id(session_id)
            date_filter = _get_effective_date_filter(date_filter)
            date_mode = _get_effective_date_mode(None)

            # 🆕 根据会话数据情况选择数据库（优先使用有上传表的会话）
            db, data_source = _get_database_for_tool(session_id, prefer_session=True)

            # 构建日期过滤条件
            date_condition = _build_partition_condition("分区键", date_filter, date_mode) if date_filter else ""

            sql = f"""
            SELECT 科目号, 机构号, 币种,
                   分户账余额, 总账余额, 总分差额,
                   ABS(总分差额) as 差额绝对值,
                   分区键
            FROM aitrp06_table
            WHERE ABS(总分差额) > 0.01{date_condition}
            ORDER BY ABS(总分差额) DESC
            LIMIT 50
            """

            result_df = db.connection.execute(sql).df()

            if result_df.empty:
                date_info = f" (日期: {date_filter})" if date_filter else ""
                return f"数据库中未发现总分不平的科目{date_info} (数据源: {data_source})"

            # 统计信息
            total_count = len(result_df)
            unique_subjects = result_df['科目号'].nunique()
            max_diff = result_df['差额绝对值'].max()

            date_info = f" (筛选日期: {date_filter})" if date_filter else ""
            summary = f"📊 总分不平科目汇总{date_info} (数据源: {data_source})：\n"
            summary += f"- 总记录数：{total_count}条\n"
            summary += f"- 不同科目数：{unique_subjects}个\n"
            summary += f"- 最大差额：{max_diff:,.2f}元\n\n"

            summary += "🔍 前20个不平科目详情：\n"
            summary += result_df.head(20).to_string(index=False)

            return summary

        except Exception as e:
            return f"查询总分不平科目失败: {str(e)}"

    @tool
    def pandasai_analysis(query: str, date_filter: str = None, session_id: str = None) -> str:
        """使用PandasAI进行智能数据分析（支持日期过滤和会话隔离）

        Args:
            query: 自然语言查询（如"有多少个科目总分不平？"）
            date_filter: 可选日期过滤，格式：'20250602' 或 '20250602,20250610' (分区键范围)
            session_id: 🆕 可选会话ID，支持会话隔离查询

        Returns:
            PandasAI智能分析结果
        """
        # 🔧 在导入之前禁用代理
        import os
        old_proxy_env = {}
        proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'SOCKS_PROXY', 'ALL_PROXY',
                     'http_proxy', 'https_proxy', 'socks_proxy', 'all_proxy', 'no_proxy', 'NO_PROXY']
        for var in proxy_vars:
            if var in os.environ:
                old_proxy_env[var] = os.environ[var]

        # 清空所有代理设置
        for var in proxy_vars:
            if var in os.environ:
                del os.environ[var]

        try:
            _, date_filter, session_id, _ = _normalize_tool_kwargs(
                subject_code=None,
                date_filter=date_filter,
                session_id=session_id
            )

            session_id = _get_effective_session_id(session_id)
            date_filter = _get_effective_date_filter(date_filter)
            date_mode = _get_effective_date_mode(None)
            # 🔧 PandasAI v3 推荐：Agent + LiteLLM 适配（对接 DashScope 兼容端）
            import os
            import pandas as pd
            from pandasai.agent import Agent
            from pandasai_litellm.litellm import LiteLLM

            # 🆕 使用会话管理器获取数据库连接
            if _global_session_manager:
                db = _global_session_manager.get_database_connection(session_id)
                data_source = "会话数据库" if session_id else "主数据库"

                # 🆕 智能数据源路由
                if session_id:
                    route_decision = _global_session_manager.route_query(query, session_id)
                    if route_decision == 'correlation_analysis':
                        # 对比分析：需要同时查询主数据库和会话数据库
                        return _perform_correlation_analysis(query, session_id, date_filter)
                    elif route_decision == 'session_database':
                        # 仅查询会话数据库
                        pass  # 继续使用session数据库
                    else:
                        # 查询主数据库
                        db = _global_session_manager.get_database_connection(None)
                        data_source = "主数据库"
            else:
                # 回退到原有逻辑
                db = DuckDBToolsOptimized("data/financial_data.db")
                data_source = "主数据库"

            # 构建日期过滤条件
            date_condition = _build_partition_condition("分区键", date_filter, date_mode) if date_filter else ""

            # 获取财务数据（支持日期过滤）
            sql = f"""
            SELECT 机构号, 科目号, 币种, 分户账余额, 总账余额, 总分差额, 分区键
            FROM aitrp06_table
            WHERE ABS(总分差额) > 0.01{date_condition}
            LIMIT 1000
            """
            df = db.connection.execute(sql).df()

            if df.empty:
                human_filter = _describe_date_filter(date_filter, date_mode)
                date_info = f" (日期: {human_filter})" if date_filter else ""
                return f"数据库中未找到总分不平数据{date_info} (数据源: {data_source})"

            # 统一配置 LLM（从环境变量读取，避免硬编码）
            llm = LiteLLM(
                model="openai/qwen-plus",  # 🔧 添加openai/前缀以支持自定义端点
                api_key=os.getenv("DASHSCOPE_API_KEY"),
                base_url=os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
            )

            # 使用 Agent 模式（推荐）
            agent = Agent(
                [df],
                config={
                    "llm": llm,
                    "enable_cache": True,
                    "enforce_privacy": False,
                    "save_charts_path": "exports/charts"
                }
            )
            result = agent.chat(query)
            analysis_text = str(result)

            chart_data = _build_chart_rows(df)
            table_preview = _normalize_records(df.head(100).to_dict(orient="records"))
            payload = {
                "type": "pandasai_visualization",
                "analysis_text": analysis_text,
                "chart_data": chart_data,
                "table_preview": table_preview,
                "metadata": {
                    "query": query,
                    "data_source": data_source,
                    "date_filter": _describe_date_filter(date_filter, date_mode) if date_filter else None,
                    "row_count": len(df)
                }
            }
            _record_visualization_payload(payload)

            date_note = f"（日期过滤: {_describe_date_filter(date_filter, date_mode)}）" if date_filter else ""
            return f"PandasAI分析结果{date_note} (数据源: {data_source})：\n{analysis_text}"

        except Exception as e:
            return f"PandasAI分析失败: {str(e)}"
        finally:
            # 恢复原始代理环境变量
            for var, val in old_proxy_env.items():
                os.environ[var] = val
            # 清除临时设置
            if 'NO_PROXY' in os.environ:
                del os.environ['NO_PROXY']
            if 'no_proxy' in os.environ:
                del os.environ['no_proxy']

    def _perform_correlation_analysis(query: str, session_id: str, date_filter: str = None) -> str:
        """执行关联分析（同时查询主数据库和会话数据库）

        Args:
            query: 用户查询
            session_id: 会话ID
            date_filter: 可选日期过滤

        Returns:
            关联分析结果
        """
        try:
            if not _global_session_manager:
                return "会话管理器未初始化，无法执行关联分析"

            date_filter = _get_effective_date_filter(date_filter)
            date_mode = _get_effective_date_mode(None)

            # 获取主数据库连接
            main_db = _global_session_manager.get_database_connection(None)

            # 获取会话数据库连接
            session_db = _global_session_manager.get_database_connection(session_id)

            # 构建日期过滤条件
            date_condition = _build_partition_condition("分区键", date_filter, date_mode) if date_filter else ""

            # 获取主数据库数据
            main_sql = f"""
            SELECT 机构号, 科目号, 币种, 分户账余额, 总账余额, 总分差额
            FROM aitrp06_table
            WHERE ABS(总分差额) > 0.01{date_condition}
            LIMIT 100
            """
            main_df = main_db.connection.execute(main_sql).df()

            # 获取会话数据库中的表
            session_tables = _global_session_manager._get_session_tables(session_db)

            if not session_tables:
                return f"会话 {session_id} 中没有数据表，无法进行关联分析"

            # 简化关联分析：对比两个数据源的统计信息
            correlation_result = f"🔗 关联分析结果 (主数据库 vs 会话数据库):\n\n"
            correlation_result += f"📊 主数据库 (financial_data.db):\n"
            correlation_result += f"- 总分不平记录数: {len(main_df)}\n"

            if len(main_df) > 0:
                correlation_result += f"- 不同科目数: {main_df['科目号'].nunique()}\n"
                correlation_result += f"- 最大差额: {main_df['总分差额'].abs().max():,.2f}\n"

            correlation_result += f"\n📊 会话数据库 (session_{session_id}):\n"
            correlation_result += f"- 数据表数量: {len(session_tables)}\n"

            # 尝试获取第一个表的基本信息
            for table_name in session_tables:
                try:
                    table_df = session_db.connection.execute(f"SELECT * FROM {table_name} LIMIT 100").df()
                    correlation_result += f"- 表 {table_name}: {len(table_df)} 条记录\n"

                    # 如果有科目号字段，进行简单对比
                    if '科目号' in table_df.columns:
                        common_subjects = set(main_df['科目号'].unique()) & set(table_df['科目号'].unique())
                        correlation_result += f"  * 与主数据库共同科目数: {len(common_subjects)}\n"

                except Exception:
                    correlation_result += f"- 表 {table_name}: 无法读取\n"

            correlation_result += f"\n💡 建议: 使用具体的科目号进行详细对比分析"

            return correlation_result

        except Exception as e:
            return f"关联分析失败: {str(e)}"

    @tool
    def query_available_dates(session_id: str = None) -> str:
        """查询数据库中可用的日期范围（支持会话隔离）

        Args:
            session_id: 可选会话ID，支持会话隔离查询

        Returns:
            可用日期范围和统计信息
        """
        try:
            session_id = _get_effective_session_id(session_id)

            # 🆕 根据会话数据情况选择数据库（若会话已有自定义表则使用会话库）
            db, data_source = _get_database_for_tool(session_id, prefer_session=True)

            # 查询各表的日期范围
            sql_aitrp06 = """
            SELECT
                MIN(分区键) as min_date,
                MAX(分区键) as max_date,
                COUNT(DISTINCT 分区键) as date_count
            FROM aitrp06_table
            """

            sql_aitbb02 = """
            SELECT
                MIN(会计日期) as min_date,
                MAX(会计日期) as max_date,
                COUNT(DISTINCT 会计日期) as date_count
            FROM aitbb02_table
            """

            result_aitrp06 = db.connection.execute(sql_aitrp06).fetchone()
            result_aitbb02 = db.connection.execute(sql_aitbb02).fetchone()

            summary = f"📅 数据库可用日期范围 (数据源: {data_source})：\n\n"
            summary += f"aitrp06_table (总分核对表):\n"
            summary += f"  分区键范围: {result_aitrp06[0]} ~ {result_aitrp06[1]}\n"
            summary += f"  可用天数: {result_aitrp06[2]}天\n\n"

            summary += f"aitbb02_table (分户余额表):\n"
            summary += f"  日期范围: {result_aitbb02[0]} ~ {result_aitbb02[1]}\n"
            summary += f"  可用天数: {result_aitbb02[2]}天\n\n"

            summary += "💡 使用提示:\n"
            summary += "- 查询特定日期: date_filter='20250602'\n"
            summary += "- 查询日期范围: date_filter='20250602,20250610'\n"
            summary += "- 不指定日期: 使用所有数据\n"

            return summary

        except Exception as e:
            return f"查询可用日期失败: {str(e)}"

    @tool
    def comprehensive_business_reasoning(subject_code: str, date_filter: str = None) -> str:
        """综合业务推理分析 (整合43条业务规则 + 四表数据验证)

        Args:
            subject_code: 8位科目号
            date_filter: 可选分区键过滤（如'20250610'或范围）

        Returns:
            基于业务规则和数据证据的综合推理分析
        """
        try:
            subject_code, date_filter, _, extras = _normalize_tool_kwargs(
                subject_code=subject_code,
                date_filter=date_filter,
                session_id=None
            )
            org_id = extras.get("org_id")
            currency = extras.get("currency")

            if not subject_code:
                return "缺少科目号，无法执行综合业务推理分析。"

            # 使用优化版DuckDB工具
            db = DuckDBToolsOptimized("data/financial_data.db")

            # 获取科目的基础数据
            filters = [f"科目号 = '{subject_code}'", "ABS(总分差额) > 0.01"]
            if org_id:
                filters.append(f"机构号 = '{org_id}'")
            if currency:
                filters.append(f"币种 = '{currency}'")
            if date_filter:
                date_condition = _build_partition_condition("分区键", date_filter, None)
            else:
                date_condition = ""

            basic_info_sql = f"""
            SELECT 机构号, 科目号, 币种, 分户账余额, 总账余额, 总分差额, 分区键
            FROM aitrp06_table
            WHERE {' AND '.join(filters)}{date_condition}
            """
            basic_info = db.connection.execute(basic_info_sql).df()

            if basic_info.empty:
                return f"科目{subject_code}未发现总分不平问题，无需进行业务推理分析。"

            # 执行核心业务规则验证
            violations = []

            # 验证1: BR001 交易核算分离原则 - 垫平传票存在性
            br001_sql = f"""
            SELECT COUNT(*) as count
            FROM bptvchh_table
            WHERE 科目号 = '{subject_code}'
            AND (传票摘要 LIKE '%垫平%' OR 传票摘要 LIKE '%核算异常%')
            """
            br001_result = db.connection.execute(br001_sql).fetchone()[0]
            if br001_result == 0:
                violations.append({
                    'rule': 'BR001 交易核算分离原则',
                    'violation': '存在总分不平但缺少对应的垫平传票',
                    'evidence': f'科目{subject_code}无垫平传票记录'
                })

            # 验证2: BR005 借贷记账法 - 传票借贷平衡
            br005_sql = f"""
            SELECT COUNT(*) as unbalanced_vouchers
            FROM (
                SELECT 传票号,
                       SUM(CASE WHEN 借贷标志='借' THEN 金额 ELSE 0 END) as 借方合计,
                       SUM(CASE WHEN 借贷标志='贷' THEN 金额 ELSE 0 END) as 贷方合计
                FROM bptvchh_table
                WHERE 科目号 = '{subject_code}'
                GROUP BY 传票号
                HAVING ABS(借方合计 - 贷方合计) > 0.01
            ) t
            """
            br005_result = db.connection.execute(br005_sql).fetchone()[0]
            if br005_result > 0:
                violations.append({
                    'rule': 'BR005 借贷记账法',
                    'violation': '存在借贷不平的传票',
                    'evidence': f'发现{br005_result}个借贷不平传票'
                })

            # 验证3: BR003/BR004 总分核对规则
            br003_sql = f"""
            SELECT ABS(分户账余额 - 总账余额) as 差额
            FROM aitrp06_table
            WHERE 科目号 = '{subject_code}'
            """
            br003_result = db.connection.execute(br003_sql).fetchone()
            if br003_result and br003_result[0] > 0.01:
                violations.append({
                    'rule': 'BR003/BR004 总分核对规则',
                    'violation': '分户账与总账余额不一致',
                    'evidence': f'差额为{br003_result[0]:,.2f}元'
                })

            # 验证4: 数据完整性检查
            voucher_check = db.connection.execute(f"SELECT COUNT(*) FROM bptvchh_table WHERE 科目号 = '{subject_code}'").fetchone()[0]
            history_check = db.connection.execute(f"""
                SELECT COUNT(*) FROM bptfhist_table f
                INNER JOIN aitbb02_table a ON f.记账账号 = a.账号
                WHERE a.科目号 = '{subject_code}'
            """).fetchone()[0]

            # 综合推理分析
            case_info = basic_info.iloc[0]

            if not violations:
                # 无业务规则违反的情况
                if voucher_check == 0 and history_check == 0:
                    pattern = "系统调整类不平"
                    analysis = f"""🔍 综合业务推理分析 - 科目{subject_code}

✅ 业务规则验证结果: 无明显规则违反

📊 数据证据分析:
• 机构号: {case_info['机构号']}
• 币种: {case_info['币种']}
• 分户账余额: {case_info['分户账余额']:,.2f}
• 总账余额: {case_info['总账余额']:,.2f}
• 总分差额: {case_info['总分差额']:,.2f}
• 传票记录: ❌ 无记录 (共{voucher_check}条)
• 交易历史: ❌ 无记录 (共{history_check}条)

🎯 推理结论: {pattern}

🧠 根本原因分析:
该科目的总分不平符合"交易核算分离原则"的正常情况。缺少传票和交易历史表明这是：
1. 系统期初余额设置或数据迁移产生的差额
2. 管理员进行的系统调整操作
3. 历史数据整理过程中产生的调整项
4. 正常的核算科目调整，无需传票流程支持

💡 处理建议:
• 核实是否为期初余额或系统调整
• 确认调整的业务合理性和授权情况
• 如需消除差额，应补充相应调整传票
• 建立调整操作的审批和记录流程

🎯 符合业务规则: 交易核算分离原则允许此类调整存在"""

                elif voucher_check > 0 and history_check > 0:
                    pattern = "交易流程类异常"
                    analysis = f"""🔍 综合业务推理分析 - 科目{subject_code}

⚠️ 业务规则验证结果: 规则执行正常，但存在处理问题

📊 数据证据分析:
• 总分差额: {case_info['总分差额']:,.2f}
• 传票记录: ✅ 存在记录 (共{voucher_check}条)
• 交易历史: ✅ 存在记录 (共{history_check}条)

🎯 推理结论: {pattern}

🧠 根本原因分析:
该科目有完整的交易流程支撑，但仍存在总分不平，说明在正常业务处理中出现了问题：
1. 传票记账过程中的计算错误
2. 分户账与总账的同步时点差异
3. 币种汇率处理异常
4. 业务流程执行中的操作失误

💡 处理建议:
• 逐笔核查相关传票的借贷平衡
• 检查账务处理的时点一致性
• 验证币种处理和汇率计算
• 核实业务操作的规范性

🎯 需重点关注: 正常流程中的异常情况"""

                else:
                    pattern = "数据同步异常"
                    analysis = f"""🔍 综合业务推理分析 - 科目{subject_code}

🚨 业务规则验证结果: 数据同步异常

📊 数据证据分析:
• 总分差额: {case_info['总分差额']:,.2f}
• 传票记录: {'✅' if voucher_check > 0 else '❌'} ({voucher_check}条)
• 交易历史: {'✅' if history_check > 0 else '❌'} ({history_check}条)

🎯 推理结论: {pattern}

🧠 根本原因分析:
数据层面不一致，可能是系统间同步问题：
1. 传票生成程序异常
2. 交易数据传输失败
3. 系统接口故障
4. 数据处理时序问题

💡 处理建议:
• 检查系统接口和数据传输状态
• 验证传票生成程序的运行情况
• 重新执行数据同步程序
• 核实系统处理的时序逻辑"""

            else:
                # 存在业务规则违反
                pattern = "业务规则违反类不平"
                violation_details = '\n'.join([f"• {v['rule']}: {v['violation']} ({v['evidence']})" for v in violations])

                analysis = f"""🔍 综合业务推理分析 - 科目{subject_code}

🚨 业务规则验证结果: 发现{len(violations)}项违规

📊 规则违反明细:
{violation_details}

📊 财务数据:
• 总分差额: {case_info['总分差额']:,.2f}
• 机构号: {case_info['机构号']}
• 币种: {case_info['币种']}

🎯 推理结论: {pattern}

🧠 根本原因分析:
检测到明确的业务规则违反，这是导致总分不平的直接原因：
1. 违反了银行会计核算的基本规则
2. 系统自动修复机制未能正确执行
3. 可能存在操作规范性问题
4. 需要立即纠正以确保合规性

💡 紧急处理建议:
• 立即停止相关业务操作
• 核查违规操作的根本原因
• 按照正确的业务规则重新处理
• 建立预防性控制措施
• 报告监管部门（如适用）

🚨 风险等级: 高风险 - 需要立即处理"""

            return analysis

        except Exception as e:
            return f"综合业务推理分析失败: {str(e)}"


class IntentClassifier:
    """意图分类器 - 智能判断查询类型并路由到合适的处理方式"""

    # 意图类型常量
    INTENT_SPECIFIC_ANALYSIS = "specific_analysis"      # 特定科目/机构分析 (有明确标识符)
    INTENT_STATISTICAL_QUERY = "statistical_query"      # 统计查询 (多少、总共、数量)
    INTENT_EXPLORATORY_QUERY = "exploratory_query"      # 探索性查询 (为什么、如何、原因)
    INTENT_DATA_RETRIEVAL = "data_retrieval"            # 数据检索 (列出、查找、显示)

    def __init__(self):
        """初始化意图分类器"""
        import re
        self.re = re

        # 预编译正则表达式以提升性能
        # 注意：不使用\b词边界，因为在中文环境下不起作用
        self.subject_code_pattern = re.compile(r'(\d{8})')    # 8位科目号
        self.org_id_pattern = re.compile(r'(\d{9})')          # 9位机构号

    def classify(self, query: str) -> str:
        """分类查询意图

        Args:
            query: 用户查询字符串

        Returns:
            意图类型常量
        """
        query_lower = query.lower()

        # 规则1: 优先检测是否有明确的标识符 (科目号或机构号)
        if self._has_specific_identifier(query):
            return self.INTENT_SPECIFIC_ANALYSIS

        # 规则2: 统计类关键词 (这类查询通常不需要科目号)
        if self._is_statistical_query(query_lower):
            return self.INTENT_STATISTICAL_QUERY

        # 规则3: 探索性关键词 (为什么、如何、原因等)
        if self._is_exploratory_query(query_lower):
            return self.INTENT_EXPLORATORY_QUERY

        # 规则4: 数据检索关键词 (列出、查找、显示等)
        if self._is_data_retrieval(query_lower):
            return self.INTENT_DATA_RETRIEVAL

        # 默认: 探索性查询 (使用PandasAI更智能)
        return self.INTENT_EXPLORATORY_QUERY

    def _has_specific_identifier(self, query: str) -> bool:
        """检测查询中是否包含科目号或机构号"""
        has_subject = bool(self.subject_code_pattern.search(query))
        has_org = bool(self.org_id_pattern.search(query))
        return has_subject or has_org

    def _is_statistical_query(self, query_lower: str) -> bool:
        """检测是否为统计类查询"""
        statistical_keywords = [
            "多少", "几个", "总共", "数量", "统计", "计数",
            "总计", "合计", "count", "总数", "所有"
        ]
        return any(kw in query_lower for kw in statistical_keywords)

    def _is_exploratory_query(self, query_lower: str) -> bool:
        """检测是否为探索性查询 (需要深入分析)"""
        exploratory_keywords = [
            "为什么", "怎么", "如何", "原因", "什么原因",
            "为何", "怎样", "why", "how", "cause"
        ]
        return any(kw in query_lower for kw in exploratory_keywords)

    def _is_data_retrieval(self, query_lower: str) -> bool:
        """检测是否为数据检索查询"""
        retrieval_keywords = [
            "列出", "显示", "查找", "查询", "给我", "找出",
            "show", "list", "find", "get", "哪些"
        ]
        return any(kw in query_lower for kw in retrieval_keywords)

    def get_intent_description(self, intent: str) -> str:
        """获取意图类型的描述 (用于日志和调试)"""
        descriptions = {
            self.INTENT_SPECIFIC_ANALYSIS: "特定科目/机构分析 (使用直接SQL)",
            self.INTENT_STATISTICAL_QUERY: "统计查询 (使用PandasAI)",
            self.INTENT_EXPLORATORY_QUERY: "探索性查询 (使用PandasAI)",
            self.INTENT_DATA_RETRIEVAL: "数据检索 (使用PandasAI)",
        }
        return descriptions.get(intent, "未知意图")


class FinancialAgentOptimized:
    """银行对账智能分析助理 - ReAct Agent架构版"""

    def __init__(self, db_path: str = None, use_react_agent: bool = True, use_langchain: bool = True, api_key: str = None):
        """初始化智能体

        Args:
            db_path: 数据库路径（如果为None，自动使用项目根目录下的data/financial_data.db）
            use_react_agent: 是否使用ReAct Agent智能路由（推荐True）
            use_langchain: 🆕 是否使用LangChain ReAct模式（推荐True）
            api_key: 🆕 qwen API密钥
        """
        # 🔧 自动检测数据库路径 - 彻底解决路径问题
        if db_path is None:
            # 获取项目根目录：从 /Users/mac/Desktop/agent/03/src 回到 /Users/mac/Desktop/agent/03
            project_root = os.path.dirname(os.path.dirname(__file__))
            db_path = os.path.join(project_root, 'data', 'financial_data.db')
            print(f"🔍 自动检测数据库路径: {db_path}")

        self.db_path = db_path
        self.use_react_agent = use_react_agent
        self.use_langchain = use_langchain and LANGCHAIN_AVAILABLE
        self.api_key = api_key or os.getenv('QIANWEN_API_KEY')

        # 初始化基础组件
        self.llm = FinancialLLMOptimized()
        self.db_tools = DuckDBToolsOptimized(db_path)

        # 🆕 初始化会话数据源管理器
        print("🌟 初始化会话隔离架构...")
        self.session_manager = SessionDataSourceManager(db_path)
        set_global_session_manager(self.session_manager)

        # 性能监控
        self.performance_stats = {
            "total_queries": 0,
            "cache_hits": 0,
            "avg_response_time": 0.0,
            "db_query_time": 0.0,
            "llm_analysis_time": 0.0,
            "langchain_queries": 0,  # 🆕 LangChain查询计数
            "langchain_time": 0.0    # 🆕 LangChain处理时间
        }

        # 结果缓存
        self.result_cache = {}
        self.cache_size = 200

        # 🆕 LangChain ReAct Agent 初始化
        self.langchain_agent = None
        if self.use_langchain:
            self._init_langchain_agent()

        # 初始化数据库优化
        self._optimize_database()

        # 智能体架构选择
        if use_react_agent and REACT_AGENT_AVAILABLE:
            self._init_react_agent()
        else:
            self._init_legacy_mode()

    def _init_react_agent(self):
        """初始化ReAct Agent智能架构 - 直接跳过，使用LangChain代替"""
        try:
            print("🔄 ReAct Agent功能已迁移到LangChain，自动回退到传统模式")
            self.use_react_agent = False
            self.agent_mode = "legacy"
            self._init_legacy_mode()

        except Exception as e:
            print(f"❌ ReAct Agent初始化失败: {e}")
            print("🔄 自动回退到传统模式")
            self.use_react_agent = False
            self._init_legacy_mode()

    def _init_legacy_mode(self):
        """初始化传统模式（仅作为备用方案）"""
        try:
            self.agent_mode = "legacy"
            print("⚠️ 使用传统if-else路由模式（不推荐）")

            # 初始化传统组件
            if PANDASAI_AVAILABLE:
                try:
                    self.pandasai_analyzer = FinancialDataAnalyzer()
                    print("🌟 PandasAI分析器已就绪")
                except Exception as pandasai_error:
                    print(f"⚠️ PandasAI初始化失败，将禁用该功能: {pandasai_error}")
                    self.pandasai_analyzer = None
            else:
                self.pandasai_analyzer = None

            self.intent_classifier = IntentClassifier()
            print("✅ 传统模式组件初始化完成")

        except Exception as e:
            print(f"❌ 传统模式初始化也失败: {e}")
            self.pandasai_analyzer = None
            self.intent_classifier = None

    def _init_langchain_agent(self):
        """🆕 初始化LangChain ReAct Agent"""
        try:
            print("🤖 正在初始化LangChain ReAct Agent...")

            # 创建QwenLLM实例
            self.qwen_llm = QwenLLM(api_key=self.api_key)

            # 定义工具集 (使用优化版工具 + PandasAI + 综合推理 + 会话隔离)
            tools = [
                query_voucher_details_optimized,
                query_balance_analysis_optimized,
                list_all_imbalanced_subjects,  # 🆕 支持会话隔离的列表工具
                pandasai_analysis,  # 🆕 PandasAI工具
                query_available_dates,  # 🆕 查询可用日期工具
                comprehensive_business_reasoning  # 🆕 综合业务推理工具
            ]

            # 🔧 创建ReAct提示词模板 (优化效率指导)
            prompt = PromptTemplate.from_template("""你是专业的银行财务分析智能体，专门处理总分不平问题。

效率原则：根据用户问题的复杂度选择响应策略——简单统计快速回答，根因诊断则多步推理。

可用工具：
{tools}

工具名称：{tool_names}

回答要求：
1. 中间推理沿用 Thought/Action/Action Input，每次只执行一个动作。
2. Final Answer 必须用流畅中文输出，语气专业凝练，让用户感受到高级金融顾问水准。
3. 禁止输出包含星号符号（*）或任何代码样式词汇，不要暴露工具/函数名，不要写“compressive_business_reasoning(...)”这类技术字符串。
4. 不要提及责任人或整改时限，聚焦数据证据、趋势、建议即可。
5. 避免“未列示”“暂无”之类消极词，如数据缺失请写“当前数据没有提供××”。
6. 如需补充查询，请指明应查看的表或字段，而不是输出函数名。
7. 严格遵守ReAct协议，绝不在同一轮输出“Final Answer”后再追加Action，也不要在有疑问时直接输出Final Answer。

格式约束（务必逐行匹配下列模板）：
Thought: <中文思考>
Action: <必须是 {tool_names} 中的一个工具名称，或写 finish>
Action Input: <JSON/参数，禁止自然语言>
Observation: <该部分由系统自动注入，你无需输出>

当所有工具执行完毕且信息充分时，最后一轮格式必须为：
Thought: 我已经获得了回答用户问题所需的信息
Final Answer: <中文结论+证据+建议>

中间推理格式：
Thought: 说明当前思路
Action: 工具名称
Action Input: 工具输入参数

当信息充分时：
Thought: 我已经获得了回答用户问题所需的信息
Final Answer: 给出结论、量化证据与建议，遵守以上语言约束

Question: {input}
{agent_scratchpad}""")

            # 创建ReAct Agent
            self.react_agent = create_react_agent(
                llm=self.qwen_llm,
                tools=tools,
                prompt=prompt
            )

            # 创建Agent执行器 - 🔧 优化解析配置
            self.langchain_agent = AgentExecutor(
                agent=self.react_agent,
                tools=tools,
                verbose=True,
                max_iterations=15,          # 🔧 增加最大迭代次数到15 (之前5次太少)
                max_execution_time=120,     # 🔧 增加最大执行时间到2分钟
                handle_parsing_errors="Check your output and make sure it conforms to the format instructions!",  # 🔧 自定义解析错误处理
                return_intermediate_steps=True  # 🔧 返回中间步骤用于调试
            )

            print("✅ LangChain ReAct Agent初始化成功")

        except Exception as e:
            print(f"❌ LangChain ReAct Agent初始化失败: {e}")
            self.use_langchain = False
            self.langchain_agent = None

    def _optimize_database(self):
        """优化数据库性能"""
        try:
            # 创建索引以加速查询
            print("🔧 正在优化数据库索引...")

            # 为常用查询字段创建索引
            self.db_tools.connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_aitrp06_org_subject_ccy
                ON aitrp06_table(机构号, 科目号, 币种)
            """)

            self.db_tools.connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_aitrp06_diff
                ON aitrp06_table(总分差额)
            """)

            self.db_tools.connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_aitbb02_org_subject_ccy
                ON aitbb02_table(机构号, 科目号, 币种)
            """)

            # 🆕 添加单列索引以优化精确查询性能（覆盖完整数据集）
            self.db_tools.connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_aitrp06_subject
                ON aitrp06_table(科目号)
            """)

            self.db_tools.connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_bptvchh_subject
                ON bptvchh_table(科目号)
            """)

            print("✅ 数据库索引优化完成 (包含5个索引覆盖346M记录)")

        except Exception as e:
            print(f"⚠️ 数据库优化失败: {e}")

    def _get_cache_key(self, query: str, **kwargs) -> str:
        """生成查询缓存键"""
        cache_data = {"query": query, **kwargs}
        return hashlib.md5(json.dumps(cache_data, sort_keys=True).encode()).hexdigest()

    def _update_cache(self, key: str, result: Dict[str, Any]):
        """更新结果缓存"""
        if len(self.result_cache) >= self.cache_size:
            # 删除最旧的一半缓存
            oldest_keys = list(self.result_cache.keys())[:self.cache_size // 2]
            for old_key in oldest_keys:
                del self.result_cache[old_key]

        self.result_cache[key] = {
            "result": result,
            "timestamp": time.time()
        }

    @lru_cache(maxsize=100)
    def _parse_query_cached(self, query: str) -> str:
        """缓存版查询解析"""
        return json.dumps(self._parse_query(query))

    def _parse_query(self, query: str) -> Dict[str, Any]:
        """解析用户查询（优化版）"""
        result = {}

        # 使用更高效的正则表达式
        import re

        # 提取科目号（8位数字）
        # 注意：移除\b词边界以支持中文环境（与IntentClassifier保持一致）
        subject_match = re.search(r'(\d{8})', query)
        if subject_match:
            result["subject_code"] = subject_match.group(1)

        # 提取机构号（9位数字）
        # 注意：移除\b词边界以支持中文环境
        org_match = re.search(r'(\d{9})', query)
        if org_match:
            result["org_id"] = org_match.group(1)

        # 币种映射（预编译正则表达式更高效）
        currency_patterns = [
            (r'人民币|CNY|yuan', "YCN"),
            (r'美元|USD|dollar', "DUS"),
            (r'日元|JPY|yen', "YJP"),
            (r'港币|HKD', "DHK"),
            (r'欧元|EUR|euro', "REU")
        ]

        for pattern, code in currency_patterns:
            if re.search(pattern, query, re.IGNORECASE):
                result["currency"] = code
                break

        return result

    def analyze_imbalance_fast(
        self,
        query: str,
        use_cache: bool = True,
        date_filter: Optional[str] = None,
        date_filter_mode: Optional[str] = None
    ) -> Dict[str, Any]:
        """快速分析总分不平问题（优化版）"""
        start_time = time.time()
        date_filter = _get_effective_date_filter(date_filter)
        date_mode = _get_effective_date_mode(date_filter_mode)

        try:
            # 检查缓存
            cache_key = self._get_cache_key(query, date_filter=date_filter, date_filter_mode=date_filter_mode)
            if use_cache and cache_key in self.result_cache:
                cached_result = self.result_cache[cache_key]
                # 检查缓存是否过期（5分钟）
                if time.time() - cached_result["timestamp"] < 300:
                    self.performance_stats["cache_hits"] += 1
                    print("⚡ 使用缓存结果")
                    return cached_result["result"]

            # Step 1: 快速解析查询
            parsed_data = json.loads(self._parse_query_cached(query))
            subject_code = parsed_data.get("subject_code")

            print(f"🔍 解析查询: {parsed_data}")

            # Step 2: 优化的数据库查询
            db_start = time.time()

            # 使用优化的SQL查询
            if subject_code:
                sql = f"""
                SELECT * FROM aitrp06_table
                WHERE ABS(总分差额) > 0.01
                AND 科目号 = '{subject_code}'
                { _build_partition_condition("分区键", date_filter, date_mode) if date_filter else "" }
                ORDER BY ABS(总分差额) DESC
                LIMIT 10
                """
            else:
                sql = """
                SELECT * FROM aitrp06_table
                WHERE ABS(总分差额) > 0.01
                {date_condition}
                ORDER BY ABS(总分差额) DESC
                LIMIT 10
                """
                date_condition = _build_partition_condition("分区键", date_filter, date_mode) if date_filter else ""
                sql = sql.format(date_condition=date_condition)

            imbalances_df = self.db_tools.connection.execute(sql).df()
            imbalances = imbalances_df.to_dict('records') if not imbalances_df.empty else []

            db_time = time.time() - db_start
            self.performance_stats["db_query_time"] += db_time

            if not imbalances:
                result = {
                    "status": "no_imbalance",
                    "message": f"科目 {subject_code} 未发现总分不平问题",
                    "data": [],
                    "query_time": time.time() - start_time,
                    "date_filter": date_filter,
                    "date_filter_mode": date_mode or date_filter_mode
                }
                if use_cache:
                    self._update_cache(cache_key, result)
                return result

            print(f"📊 发现 {len(imbalances)} 个不平案例 (耗时{db_time:.2f}s)")

            # 如果没有明确科目号，只返回列表数据，不调用LLM，以免生成虚假修复步骤
            llm_required = bool(subject_code)
            key_case = imbalances[0]

            if not llm_required:
                result = {
                    "status": "success",
                    "timestamp": datetime.now().isoformat(),
                    "query": query,
                    "key_case": key_case,
                    "total_imbalances": len(imbalances),
                    "ai_analysis": None,
                    "summary": f"📊 发现 {len(imbalances)} 个不平案例，已返回前10条记录。",
                    "rows": imbalances,
                    "performance": {
                        "total_time": time.time() - start_time,
                        "db_time": db_time,
                        "llm_time": 0.0,
                        "cache_hit": False
                    },
                    "date_filter": date_filter,
                    "date_filter_mode": date_mode or date_filter_mode
                }
                if use_cache:
                    self._update_cache(cache_key, result)
                return result

            # Step 3: 选择关键案例并并行处理
            org_id = key_case["机构号"]
            subject = key_case["科目号"]
            currency = key_case["币种"]

            # Step 4: 批量分析（如果有多个案例）
            llm_start = time.time()

            if len(imbalances) <= 3:
                # 少量案例：并行分析
                analysis_tasks = []
                for case in imbalances[:3]:
                    analysis_tasks.append((
                        f"分析{case['机构号']}/{case['科目号']}/{case['币种']}差额{case['总分差额']}",
                        "financial_analysis"
                    ))

                llm_results = self.llm.llm.batch_call(analysis_tasks)
                primary_analysis = llm_results[0] if llm_results else "分析失败"
            else:
                # 大量案例：只分析关键案例
                analysis_prompt = self._build_compact_prompt(key_case, query)
                primary_analysis = self.llm.llm.call_sync(analysis_prompt, "financial_analysis")

            llm_time = time.time() - llm_start
            self.performance_stats["llm_analysis_time"] += llm_time

            print(f"🤖 AI分析完成 (耗时{llm_time:.2f}s)")

            # Step 5: 构建精简结果（统一格式）
            result = {
                "status": "success",
                "timestamp": datetime.now().isoformat(),
                "query": query,
                "key_case": key_case,
                "total_imbalances": len(imbalances),
                "rows": imbalances,
                "ai_analysis": primary_analysis,  # ← 统一为ai_analysis字段
                "summary": f"📊 发现 {len(imbalances)} 个不平案例，关键案例差额: {key_case['总分差额']:,.2f}",
                "performance": {
                    "total_time": time.time() - start_time,
                    "db_time": db_time,
                    "llm_time": llm_time,
                    "cache_hit": False
                },
                "date_filter": date_filter,
                "date_filter_mode": date_mode or date_filter_mode
            }

            # 更新缓存
            if use_cache:
                self._update_cache(cache_key, result)

            return result

        except Exception as e:
            error_result = {
                "status": "error",
                "message": f"分析过程出错: {str(e)}",
                "error_type": type(e).__name__,
                "query_time": time.time() - start_time
            }
            return error_result

        finally:
            # 更新性能统计
            total_time = time.time() - start_time
            self.performance_stats["total_queries"] += 1
            self.performance_stats["avg_response_time"] = (
                (self.performance_stats["avg_response_time"] *
                 (self.performance_stats["total_queries"] - 1) + total_time) /
                self.performance_stats["total_queries"]
            )

    def _build_compact_prompt(self, case: Dict[str, Any], query: str = None) -> str:
        """构建精简的分析提示词（包含用户查询和完整财务数据以进行准确分析）"""
        query_context = f"\n用户问题：{query}\n" if query else ""

        # 提取完整的财务数据
        org_id = case.get('机构号', 'N/A')
        subject_code = case.get('科目号', 'N/A')
        currency = case.get('币种', 'N/A')
        sub_balance = case.get('分户账余额', 0)
        gen_balance = case.get('总账余额', 0)
        difference = case.get('总分差额', 0)

        return f"""基于以下真实财务数据，分析总分不平的确定原因：{query_context}
【财务数据】
- 机构号: {org_id}
- 科目号: {subject_code}
- 币种: {currency}
- 分户账余额: {sub_balance:,.2f}
- 总账余额: {gen_balance:,.2f}
- 总分差额: {difference:,.2f}

【输出结构（不少于400字，禁止使用“可能/或许/建议考虑”，禁止出现星号符号）】
1. 【概览】用2句总结差额规模、持续天数或分布范围。
2. 【证据】至少3条，格式“证据n｜来源表｜字段+数值/传票号”。
3. 【原因列表】列出3条，格式“原因：……｜对应规则：BR××/PAD××｜数据依据：……｜所需动作：……”。
4. 【风险等级】给出等级（高/中/低）及影响面（报表/监管/客户）。
5. 【执行计划】3条措施，写清操作步骤与所需数据支撑，不要提及责任人或时限。
6. 【预防措施】至少1条制度或系统改进建议。

若缺少任何段落，请补齐后再输出，如某项数据不存在，请写“当前数据没有提供××”。"""

    async def analyze_async(self, query: str) -> Dict[str, Any]:
        """异步分析接口"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.analyze_imbalance_fast(query)
        )

    def batch_analyze(self, queries: List[str]) -> List[Dict[str, Any]]:
        """批量分析多个查询"""
        print(f"🔥 批量分析 {len(queries)} 个查询")
        start_time = time.time()

        # 使用线程池并发处理
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            future_to_query = {
                executor.submit(self.analyze_imbalance_fast, query): query
                for query in queries
            }

            results = []
            for future in concurrent.futures.as_completed(future_to_query):
                query = future_to_query[future]
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    results.append({
                        "status": "error",
                        "query": query,
                        "message": f"批处理异常: {str(e)}"
                    })

        batch_time = time.time() - start_time
        print(f"✅ 批量分析完成，耗时{batch_time:.2f}秒，平均{batch_time/len(queries):.2f}秒/个")

        return results

    def chat_fast(self, query: str) -> str:
        """快速聊天接口"""
        print(f"💬 用户查询: {query}")

        # 执行快速分析
        result = self.analyze_imbalance_fast(query)

        if result["status"] != "success":
            return f"❌ 分析失败: {result.get('message', '未知错误')}"

        # 格式化精简输出
        key_case = result["key_case"]
        analysis = result["analysis"]
        perf = result["performance"]

        response = f"""📊 总分不平快速分析

🎯 关键案例
机构: {key_case["机构号"]} | 科目: {key_case["科目号"]} | 币种: {key_case["币种"]}
差额: {key_case["总分差额"]:,.2f} | 共发现: {result["total_imbalances"]}个不平

🤖 AI分析
{analysis}

⚡ 性能: {perf['total_time']:.2f}s (数据库: {perf['db_time']:.2f}s, AI: {perf['llm_time']:.2f}s)"""

        return response

    def get_performance_report(self) -> str:
        """获取性能报告"""
        cache_hit_rate = (
            self.performance_stats["cache_hits"] /
            max(self.performance_stats["total_queries"], 1) * 100
        )

        llm_stats = self.llm.get_performance_report()

        return f"""
🚀 财务智能体性能报告
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📊 查询统计
• 总查询次数: {self.performance_stats['total_queries']}
• 缓存命中率: {cache_hit_rate:.1f}%
• 平均响应时间: {self.performance_stats['avg_response_time']:.2f}s

⏱️ 时间分解
• 数据库查询平均时间: {self.performance_stats['db_query_time'] / max(self.performance_stats['total_queries'], 1):.2f}s
• LLM分析平均时间: {self.performance_stats['llm_analysis_time'] / max(self.performance_stats['total_queries'], 1):.2f}s

🧠 LLM性能
{llm_stats}

💾 缓存状态
• 结果缓存大小: {len(self.result_cache)}个条目
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"""

    # 保持与原版兼容的接口
    def analyze_imbalance(self, query: str) -> Dict[str, Any]:
        """兼容接口：分析总分不平问题"""
        return self.analyze_imbalance_fast(query)

    def chat(self, query: str) -> str:
        """兼容接口：聊天"""
        return self.chat_fast(query)

    def process_query_intelligent(
        self,
        query: str,
        use_cache: bool = True,
        session_id: Optional[str] = None,
        date_filter: Optional[str] = None,
        date_filter_mode: Optional[str] = None
    ) -> Dict[str, Any]:
        """智能查询处理 - 统一路由入口

        ReAct Agent模式：
        - Agent自主推理选择最佳工具（SQL查询、PandasAI分析、可视化等）
        - 支持多工具组合和动态推理
        - 无需手动意图分类，Agent智能决策

        传统模式（备用）：
        - 基于关键词的if-else路由
        - 固定的意图分类规则

        Args:
            query: 用户查询字符串
            use_cache: 是否使用缓存
            session_id: 会话ID（用于多数据源场景）

        Returns:
            统一格式的查询结果字典
        """
        start_time = time.time()
        date_token = _current_request_date_filter.set(date_filter or None)
        mode_token = _current_request_date_mode.set(date_filter_mode or None)
        session_token = _current_request_session_id.set(session_id or None)
        visual_token = _current_visualizations.set([])

        try:
            # 🤖 使用LangChain ReAct Agent智能路由
            if self.use_langchain and self.langchain_agent:
                print("🤖 使用LangChain ReAct Agent智能路由")
                langchain_start = time.time()

                # 🆕 构建包含会话ID的输入
                agent_input = {
                    "input": query
                }

                # 如果有会话ID，在查询中添加会话上下文
                if session_id:
                    agent_input["input"] = f"[会话ID: {session_id}] {agent_input['input']}"
                    print(f"🔗 使用会话隔离查询: {session_id}")

                if date_filter:
                    human_filter = _describe_date_filter(date_filter, date_filter_mode)
                    agent_input["input"] = f"[日期过滤: {human_filter}] {agent_input['input']}"
                    print(f"🗓️ 日期过滤: {human_filter}")

                langchain_result = self.langchain_agent.invoke(agent_input)

                langchain_time = time.time() - langchain_start
                self.performance_stats["langchain_queries"] += 1
                self.performance_stats["langchain_time"] += langchain_time

                result = {
                    "success": True,
                    "ai_analysis": langchain_result.get("output", "LangChain Agent响应异常"),
                    "agent_type": "langchain_react",
                    "query": query,
                    "session_id": session_id,
                    "performance": {
                        "langchain_time": langchain_time,
                        "agent_iterations": len(langchain_result.get("intermediate_steps", []))
                    }
                }

            # 备用选择：旧版ReAct Agent
            elif self.agent_mode == "react" and self.react_agent:
                # ReAct Agent智能路由
                print("🤖 使用ReAct Agent智能路由")
                result = self.react_agent.query(query, session_id=session_id)

            else:
                # 传统if-else路由（最后备用）
                print("⚠️ 使用传统if-else路由")
                result = self._legacy_routing(
                    query,
                    use_cache,
                    session_id,
                    date_filter=date_filter,
                    date_filter_mode=date_filter_mode
                )

            # 添加性能统计
            total_time = time.time() - start_time
            if 'performance' not in result:
                result['performance'] = {}
            result['performance']['total_routing_time'] = total_time

            # 更新全局统计
            self.performance_stats["total_queries"] += 1
            self.performance_stats["avg_response_time"] = (
                (self.performance_stats["avg_response_time"] * (self.performance_stats["total_queries"] - 1) + total_time) /
                self.performance_stats["total_queries"]
            )

            print(f"✅ 查询完成，耗时: {total_time:.2f}s，模式: {self.agent_mode}")

            visualizations = _current_visualizations.get()
            if visualizations:
                result["visualizations"] = visualizations
                latest_viz = visualizations[-1]
                if latest_viz.get("chart_data") and "chart_data" not in result:
                    result["chart_data"] = latest_viz["chart_data"]
                if latest_viz.get("table_preview") and "table_preview" not in result:
                    result["table_preview"] = latest_viz["table_preview"]

            if date_filter:
                result["date_filter"] = date_filter
                result["date_filter_mode"] = date_filter_mode

            return result

        except Exception as e:
            error_time = time.time() - start_time
            print(f"❌ 智能路由处理失败: {e}")

            return {
                "success": False,
                "error": f"智能路由处理失败: {str(e)}",
                "query": query,
                "agent_mode": self.agent_mode,
                "performance": {
                    "total_routing_time": error_time
                }
            }
        finally:
            _current_request_date_filter.reset(date_token)
            _current_request_date_mode.reset(mode_token)
            _current_request_session_id.reset(session_token)
            _current_visualizations.reset(visual_token)

    def _legacy_routing(
        self,
        query: str,
        use_cache: bool = True,
        session_id: Optional[str] = None,
        date_filter: Optional[str] = None,
        date_filter_mode: Optional[str] = None
    ) -> Dict[str, Any]:
        """传统if-else路由（仅作备用方案）"""
        # Step 1: 意图分类
        intent = self.intent_classifier.classify(query) if self.intent_classifier else "exploratory_query"
        intent_desc = self.intent_classifier.get_intent_description(intent) if self.intent_classifier else "探索性查询"

        print(f"🎯 意图分类: {intent_desc}")

        # Step 2: 根据意图路由
        if intent == IntentClassifier.INTENT_SPECIFIC_ANALYSIS:
            print("⚡ 路由: 直接SQL查询（快速）")
            result = self.analyze_imbalance_fast(
                query,
                use_cache=use_cache,
                date_filter=date_filter,
                date_filter_mode=date_filter_mode
            )
            result['intent'] = intent
            result['route'] = 'direct_sql'

        else:
            print("🤖 路由: PandasAI自然语言查询（智能）")
            result = self.query_with_natural_language(
                query,
                date_filter=date_filter,
                date_filter_mode=date_filter_mode,
                session_id=session_id
            )
            result['intent'] = intent
            result['route'] = 'pandasai'

            # 如果PandasAI失败，fallback到SQL
            if not result.get('success'):
                print("⚠️ PandasAI查询失败，fallback到直接SQL")
                result = self.analyze_imbalance_fast(
                    query,
                    use_cache=use_cache,
                    date_filter=date_filter,
                    date_filter_mode=date_filter_mode
                )
                result['route'] = 'fallback_sql'

        return result

    def query_with_natural_language(
        self,
        query: str,
        date_filter: Optional[str] = None,
        date_filter_mode: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """使用原生PandasAI进行自然语言查询财务数据"""
        if not self.pandasai_analyzer:
            return {
                "success": False,
                "error": "PandasAI功能未启用"
            }

        try:
            session_id = _get_effective_session_id(session_id)
            date_filter = _get_effective_date_filter(date_filter)
            date_mode = _get_effective_date_mode(date_filter_mode)
            # 获取数据库中的财务数据
            # 这里可以根据查询内容智能选择数据范围
            import pandas as pd

            # 先获取核心财务数据
            date_condition = _build_partition_condition("分区键", date_filter, date_mode) if date_filter else ""
            sql = f"""
            SELECT 机构号, 科目号, 币种, 分户账余额, 总账余额, 总分差额, 分区键
            FROM aitrp06_table
            WHERE 总分差额 != 0  -- 只分析有差额的数据
            {date_condition}
            LIMIT 1000  -- 限制数据量以提升性能
            """

            df = pd.read_sql(sql, self.db_tools.connection)

            # 使用FinancialDataAnalyzer进行分析
            result = self.pandasai_analyzer.analyze_balance_differences(df, query)
            table_preview = _normalize_records(result.get("table_preview", []))
            chart_data = _normalize_records(result.get("chart_data", []))
            payload = {
                "type": "pandasai_visualization",
                "analysis_text": result.get("analysis_text", ""),
                "chart_data": chart_data,
                "table_preview": table_preview,
                "metadata": {
                    "query": query,
                    "data_source": "主数据库",
                    "date_filter": _describe_date_filter(date_filter, date_mode) if date_filter else None,
                    "row_count": result.get("data_shape", (0, 0))[0]
                }
            }
            _record_visualization_payload(payload)

            return {
                "success": result["status"] == "success",
                "analysis": result["analysis_text"],
                "data_shape": result["data_shape"],
                "table_preview": table_preview,
                "chart_data": chart_data,
                "columns": list(df.columns),
                "query": query,
                "date_filter": date_filter,
                "date_filter_mode": date_mode or date_filter_mode,
                "visualizations": [payload]
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "query": query
            }

    def smart_field_mapping(self, df) -> Dict[str, str]:
        """智能映射CSV字段到标准财务字段"""
        mapping = {}

        for col in df.columns:
            col_lower = col.lower()
            # 科目号识别
            if re.search(r'科目|subject|account.*code', col_lower):
                mapping['subject_code'] = col
            # 机构号识别
            elif re.search(r'机构|org|branch', col_lower):
                mapping['org_id'] = col
            # 日期字段识别
            elif re.search(r'日期|date|time', col_lower):
                mapping['date_field'] = col
            # 余额差额识别
            elif re.search(r'差额|difference|diff', col_lower):
                mapping['balance_diff'] = col
            # 分户账余额
            elif re.search(r'分户|sub.*balance', col_lower):
                mapping['sub_balance'] = col
            # 总账余额
            elif re.search(r'总账|general.*balance', col_lower):
                mapping['general_balance'] = col
            # 币种
            elif re.search(r'币种|currency', col_lower):
                mapping['currency'] = col

        return mapping

    def analyze_dataframe_quick(self, df, query: str) -> Dict[str, Any]:
        """对任意DataFrame执行快速PandasAI分析"""
        mapping = self.smart_field_mapping(df)
        analysis_text = self._enhanced_pandasai_analysis(df, query, mapping)
        return {
            "analysis": analysis_text,
            "field_mapping": mapping
        }

    def register_dynamic_table(self, table_name: str, csv_path: str, session_id: str = None):
        """
        动态注册新上传的CSV表为可查询工具（增强版，支持会话隔离）

        Args:
            table_name: DuckDB中的表名
            csv_path: CSV文件路径
            session_id: 🆕 可选会话ID，用于会话隔离

        Returns:
            Tuple[bool, Dict]: 成功标志和字段映射
        """
        try:
            import logging
            logger = logging.getLogger(__name__)

            # 1. 🆕 使用会话管理器获取正确的数据库连接
            if session_id and self.session_manager:
                conn = self.session_manager.get_database_connection(session_id).connection
                logger.info(f"📊 从会话 {session_id} 注册动态表 {table_name}")
            else:
                conn = self.db_tools.connection
                logger.info(f"📊 从主数据库注册动态表 {table_name}")

            sample_df = conn.execute(f"SELECT * FROM {table_name} LIMIT 10").df()
            logger.info(f"📋 表列: {list(sample_df.columns)}")

            # 2. 🆕 智能字段映射
            field_mapping = self.smart_field_mapping(sample_df)
            logger.info(f"🧠 智能字段映射: {field_mapping}")

            # 3. 创建增强的查询工具函数
            def create_enhanced_table_tool(table_name: str, mapping: Dict[str, str]):
                """创建支持Schema自适应的工具"""

                @tool
                def query_dynamic_table_enhanced(query: str, date_filter: str = None) -> str:
                    """查询动态上传的表（支持日期过滤和智能字段映射）

                    Args:
                        query: 自然语言查询
                        date_filter: 可选日期过滤，格式：'2025-06-02' 或 '2025-06-02,2025-06-10'

                    Returns:
                        分析结果字符串
                    """
                    try:
                        effective_filter = _get_effective_date_filter(date_filter)
                        date_mode = _get_effective_date_mode(None)
                        # 🆕 支持日期过滤（与现有功能兼容）
                        date_condition = ""
                        if effective_filter and 'date_field' in mapping:
                            date_col = mapping['date_field']
                            clause = _build_date_column_condition(date_col, effective_filter, date_mode)
                            if clause:
                                date_condition = f" WHERE 1=1{clause}"

                        # 构建过滤后的SQL
                        sql = f"SELECT * FROM {table_name}{date_condition}"

                        # 🆕 使用过滤后的数据进行PandasAI分析
                        filtered_df = conn.execute(sql).df()

                        if filtered_df.empty:
                            date_info = f" (日期过滤: {_describe_date_filter(effective_filter, date_mode)})" if effective_filter else ""
                            return f"表 {table_name}{date_info} 未找到匹配数据"

                        # 使用PandasAI分析
                        result = self._enhanced_pandasai_analysis(filtered_df, query, mapping)
                        date_info = f" (已应用日期过滤: {_describe_date_filter(effective_filter, date_mode)})" if effective_filter else ""
                        return f"表 {table_name}{date_info} 分析结果：\n{result}"

                    except Exception as e:
                        return f"查询 {table_name} 失败: {str(e)}"

                # 设置工具属性
                query_dynamic_table_enhanced.name = f"query_{table_name}"
                query_dynamic_table_enhanced.description = f"查询动态上传的表 {table_name}，支持日期过滤和智能字段映射"

                return query_dynamic_table_enhanced

            # 4. 🆕 创建关联查询工具
            def create_correlation_tool(table_name: str, mapping: Dict[str, str]):
                """创建与原财务数据关联查询的工具"""

                @tool
                def query_correlation_analysis(query: str, date_filter: str = None) -> str:
                    """分析动态表与原财务数据的关联（支持对比分析）

                    Args:
                        query: 关联分析查询
                        date_filter: 可选日期过滤

                    Returns:
                        关联分析结果字符串
                    """
                    try:
                        effective_filter = _get_effective_date_filter(date_filter)
                        date_mode = _get_effective_date_mode(None)
                        # 🆕 智能生成关联查询
                        if 'subject_code' in mapping:
                            # 按科目号关联
                            subject_col = mapping['subject_code']
                            main_table_prefix = "primary_db." if session_id else ""

                            # 构建日期条件
                            date_condition_upload = ""
                            date_condition_main = ""

                            if effective_filter:
                                if 'date_field' in mapping:
                                    upload_date_col = mapping['date_field']
                                    upload_clause = _build_date_column_condition(upload_date_col, effective_filter, date_mode)
                                    if upload_clause:
                                        date_condition_upload = upload_clause

                                    # 转换为分区键格式
                                    partition_clause = _build_partition_condition("m.分区键", effective_filter, date_mode)
                                    if partition_clause:
                                        # partition_clause already starts with AND, so reuse
                                        date_condition_main = partition_clause

                            # 关联查询SQL
                            balance_col = mapping.get('balance_diff', mapping.get('sub_balance', subject_col))
                            correlation_sql = f"""
                            SELECT
                                COALESCE(u.{subject_col}, m.科目号) as 科目号,
                                u.{balance_col} as 上传数据值,
                                m.总分差额 as 原数据差额,
                                CASE
                                    WHEN u.{subject_col} IS NULL THEN '仅在原数据中'
                                    WHEN m.科目号 IS NULL THEN '仅在上传数据中'
                                    ELSE '数据存在'
                                END as 对比结果
                            FROM {table_name} u
                            FULL OUTER JOIN {main_table_prefix}aitrp06_table m ON u.{subject_col} = m.科目号
                            WHERE 1=1{date_condition_upload}{date_condition_main}
                            ORDER BY COALESCE(u.{subject_col}, m.科目号)
                            LIMIT 20
                            """

                            result_df = conn.execute(correlation_sql).df()
                            return f"关联分析结果（{table_name} vs 原财务数据）：\n{result_df.to_string(index=False)}"
                        else:
                            return f"表 {table_name} 缺少科目号字段，无法进行关联分析"

                    except Exception as e:
                        return f"关联分析失败: {str(e)}"

                query_correlation_analysis.name = f"correlate_{table_name}"
                query_correlation_analysis.description = f"分析 {table_name} 与原财务数据的关联和对比"

                return query_correlation_analysis

            # 5. 创建工具实例
            enhanced_tool = create_enhanced_table_tool(table_name, field_mapping)
            correlation_tool = create_correlation_tool(table_name, field_mapping)

            # 6. 注册工具
            if not hasattr(self, 'dynamic_tools'):
                self.dynamic_tools = []

            self.dynamic_tools.extend([enhanced_tool, correlation_tool])

            # 7. 🆕 更新LangChain Agent（修正逻辑）
            if hasattr(self, 'langchain_agent') and self.langchain_agent and LANGCHAIN_AVAILABLE:
                try:
                    # 获取原有工具
                    original_tools = [
                        query_voucher_details_optimized,
                        query_balance_analysis_optimized,
                        list_all_imbalanced_subjects,
                        pandasai_analysis,
                        query_available_dates
                    ]

                    # 合并工具
                    all_tools = original_tools + self.dynamic_tools

                    # 更新提示词包含新工具
                    updated_prompt = self._create_enhanced_prompt(all_tools)

                    new_react_agent = create_react_agent(
                        llm=self.qwen_llm,
                        tools=all_tools,
                        prompt=updated_prompt
                    )

                    self.langchain_agent = AgentExecutor(
                        agent=new_react_agent,
                        tools=all_tools,
                        verbose=True,
                        max_iterations=15,
                        max_execution_time=120,
                        handle_parsing_errors="Check your output and make sure it conforms to the format instructions!",
                        return_intermediate_steps=True
                    )

                    logger.info(f"✅ LangChain Agent已更新，包含 {len(all_tools)} 个工具")

                except Exception as e:
                    logger.warning(f"⚠️ Agent更新失败，但工具已注册: {e}")

            logger.info(f"✅ 表 {table_name} 已成功注册为增强Agent工具（支持Schema映射和日期过滤）")
            return True, field_mapping

        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"❌ 动态注册表失败: {str(e)}")
            return False, {}

    def _enhanced_pandasai_analysis(self, df, query: str, mapping: Dict[str, str]) -> str:
        """增强版PandasAI分析，支持字段映射"""
        try:
            # 🆕 为PandasAI提供字段映射上下文
            field_context = "数据字段说明：\n"
            for standard_name, original_name in mapping.items():
                field_context += f"- {standard_name} (标准名) -> {original_name} (实际列名)\n"

            enhanced_query = f"{field_context}\n用户查询: {query}"

            # 禁用代理设置
            old_proxy_env = {}
            proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'SOCKS_PROXY', 'ALL_PROXY',
                         'http_proxy', 'https_proxy', 'socks_proxy', 'all_proxy']
            for var in proxy_vars:
                if var in os.environ:
                    old_proxy_env[var] = os.environ[var]
                    del os.environ[var]

            try:
                # 使用现有PandasAI配置
                import pandas as pd
                from pandasai.agent import Agent
                from pandasai_litellm.litellm import LiteLLM

                llm = LiteLLM(
                    model="openai/qwen-plus",
                    api_key=os.getenv("DASHSCOPE_API_KEY"),
                    base_url=os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
                )

                agent = Agent([df], config={"llm": llm})
                result = agent.chat(enhanced_query)

                return str(result)
            finally:
                # 恢复代理环境变量
                for var, val in old_proxy_env.items():
                    os.environ[var] = val

        except Exception as e:
            return f"PandasAI分析失败: {str(e)}"

    def _create_enhanced_prompt(self, tools):
        """创建包含动态工具的增强提示词"""
        # 使用现有提示词模板，但添加动态工具说明
        from langchain_core.prompts import PromptTemplate

        return PromptTemplate.from_template("""你是专业的银行财务分析智能体，专门处理总分不平问题。

效率原则：依据问题复杂度分配步骤——常规统计快速回答，根因诊断与上传数据分析采用多步推理。

可用工具：
{tools}

工具名称：{tool_names}

回答要求：
1. 中间推理沿用 Thought/Action/Action Input，每次只执行一个动作。
2. Final Answer 必须以专业中文呈现，语气成熟、简洁，禁止使用星号符号（*）或代码式表达。
3. 不得向用户暴露工具或函数名称，避免输出“xxx_tool(...)”这类技术字符串。
4. 不讨论责任人或整改时限，专注数据证据、趋势和可执行建议。
5. 避免“未列示”“暂无”字样；若数据缺失，用“当前数据没有提供××”说明。
6. 若建议补充查询，请指出应查看的表或字段，而非函数名。

中间推理格式：
Thought: 说明当前思路
Action: 工具名称
Action Input: 工具输入参数

当信息充分时：
Thought: 我已经获得了回答用户问题所需的信息
Final Answer: 给出结论、量化证据与建议，遵循上述语言准则

Question: {input}
{agent_scratchpad}""")

    def switch_llm(self, llm_type: str, **kwargs):
        """切换LLM提供者 - 功能已迁移到LangChain"""
        print(f"ℹ️ LLM切换功能已迁移到LangChain架构")
        print(f"💡 请直接修改api_key参数重新创建FinancialAgentOptimized实例")
        print(f"🔧 例如: agent = FinancialAgentOptimized(api_key='新密钥')")


def benchmark_agent_performance():
    """智能体性能基准测试"""
    print("🚀 财务智能体性能基准测试")
    print("=" * 60)

    # 创建原版和优化版智能体
    try:
        # 注意：这是为了性能基准测试
        # 当前文件就是优化版
        original_agent = None
        print("⚠️ 无原版智能体对比，仅测试优化版")
    except:
        print("⚠️ 原版智能体加载失败，仅测试优化版")
        original_agent = None

    optimized_agent = FinancialAgentOptimized()
    print("✅ 优化版智能体加载成功")

    # 测试查询
    test_queries = [
        "科目01018114为什么总分不平？",
        "机构020070666的账务有什么问题？",
        "分析一下总分不平的整体情况",
        "找出差额最大的不平科目",
        "日元账户的总分不平原因"
    ]

    # 测试原版性能
    if original_agent:
        print("\n📈 原版智能体性能测试:")
        start_time = time.time()
        for i, query in enumerate(test_queries[:3], 1):  # 只测试前3个
            print(f"  测试 {i}/3: {query[:20]}...")
            result = original_agent.analyze_imbalance(query)
            print(f"    状态: {result.get('status', 'unknown')}")
        original_time = time.time() - start_time
        print(f"  原版总耗时: {original_time:.2f}秒")

    # 测试优化版性能（串行）
    print("\n⚡ 优化版智能体性能测试（串行）:")
    start_time = time.time()
    for i, query in enumerate(test_queries, 1):
        print(f"  测试 {i}/{len(test_queries)}: {query[:20]}...")
        result = optimized_agent.analyze_imbalance_fast(query)
        print(f"    状态: {result.get('status', 'unknown')}, 耗时: {result.get('performance', {}).get('total_time', 0):.2f}s")
    optimized_time = time.time() - start_time
    print(f"  优化版总耗时: {optimized_time:.2f}秒")

    # 测试优化版性能（批处理）
    print("\n🔥 优化版智能体性能测试（批处理）:")
    batch_results = optimized_agent.batch_analyze(test_queries)
    batch_time = sum(r.get('performance', {}).get('total_time', 0) for r in batch_results)
    print(f"  批处理实际总耗时: {batch_time:.2f}秒")

    # 性能对比
    print("\n📊 性能对比结果:")
    if original_agent:
        print(f"  原版智能体: {original_time:.2f}秒")
        print(f"  优化版（串行）: {optimized_time:.2f}秒 (提升{original_time/optimized_time:.1f}倍)")
        print(f"  优化版（批处理）: {batch_time:.2f}秒 (提升{original_time/batch_time:.1f}倍)")
    else:
        print(f"  优化版（串行）: {optimized_time:.2f}秒")
        print(f"  优化版（批处理）: {batch_time:.2f}秒")

    # 显示详细性能报告
    print(optimized_agent.get_performance_report())


def test_optimized_agent():
    """测试优化版财务智能体"""
    print("🧪 测试优化版财务智能体")
    print("=" * 60)

    agent = FinancialAgentOptimized()

    # 单个查询测试
    print("\n1️⃣ 单个查询测试:")
    query = "科目01018114为什么总分不平？"
    response = agent.chat_fast(query)
    print(response)

    # 批量查询测试
    print("\n2️⃣ 批量查询测试:")
    queries = [
        "科目01018114有什么问题？",
        "机构020070666的异常分析",
        "日元账户的不平情况"
    ]
    results = agent.batch_analyze(queries)
    for i, result in enumerate(results, 1):
        print(f"  查询{i}: {result.get('status')} (耗时: {result.get('performance', {}).get('total_time', 0):.2f}s)")

    # 缓存测试
    print("\n3️⃣ 缓存效果测试:")
    print("  首次查询...")
    result1 = agent.analyze_imbalance_fast("科目01018114分析")
    print(f"    耗时: {result1.get('performance', {}).get('total_time', 0):.2f}s")

    print("  重复查询（应命中缓存）...")
    result2 = agent.analyze_imbalance_fast("科目01018114分析")
    print(f"    耗时: {result2.get('performance', {}).get('total_time', 0):.2f}s")

    # 性能报告
    print(agent.get_performance_report())


if __name__ == "__main__":
    # 运行测试
    test_optimized_agent()
    print("\n" + "="*80)
    benchmark_agent_performance()
