"""
优化版FastAPI后端 - 集成所有性能优化
目标：将API响应时间从3-8秒降至300-500ms

集成优化：
1. OptimizedChatGLM - 缓存、批处理、异步
2. DuckDBToolsOptimized - 索引、预编译查询
3. DynamicBatchProcessor - 动态批处理
4. IncrementalInferenceEngine - 增量推理
5. FinancialAgentOptimized - 完整优化智能体
"""

import asyncio
import time
import uvicorn
from contextlib import asynccontextmanager
from typing import Dict, List, Any, Optional
from datetime import datetime

from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import shutil
import uuid
from io import BytesIO
from pathlib import Path

# 导入优化模块（包内相对导入）
from .agent_core import FinancialAgentOptimized
from .tools_duckdb_optimized import DuckDBToolsOptimized
from .chatglm_optimized import OptimizedChatGLM, FinancialLLMOptimized
from .dynamic_batch_inference import OptimizedFinancialProcessor

import os
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Pydantic模型
class QueryRequest(BaseModel):
    query: str = Field(..., description="用户查询", example="科目01018114为什么总分不平？")
    use_cache: bool = Field(True, description="是否使用缓存")
    priority: int = Field(1, description="查询优先级 (1-5)")
    session_id: Optional[str] = Field(None, description="🆕 会话ID，用于会话隔离查询")
    date_filter: Optional[str] = Field(
        None,
        description="可选日期过滤，格式：YYYYMMDD 或 YYYY-MM-DD，多个值用逗号分隔"
    )
    date_filter_mode: Optional[str] = Field(
        None,
        description="日期过滤模式：单个日期 / 日期范围 / 多日期对比"
    )


class BatchQueryRequest(BaseModel):
    queries: List[str] = Field(..., description="批量查询列表")
    use_cache: bool = Field(True, description="是否使用缓存")


class QueryResponse(BaseModel):
    status: str
    data: Dict[str, Any]
    performance: Dict[str, float]
    timestamp: str


class PersistUploadRequest(BaseModel):
    upload_token: str = Field(..., description="临时上传令牌")
    session_id: Optional[str] = Field(None, description="保存到指定会话，不填默认global_uploads")
    preferred_table_name: Optional[str] = Field(None, description="自定义表名")
    upload_date: Optional[str] = Field(None, description="可选日期标签，保留字段")


class HealthResponse(BaseModel):
    status: str
    database_status: str
    agent_status: str
    performance_stats: Dict[str, Any]
    system_load: Dict[str, Any]
    tables_count: int = 0  # 添加表数量字段


# 全局变量
agent: Optional[FinancialAgentOptimized] = None
processor: Optional[OptimizedFinancialProcessor] = None
startup_time: float = 0


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global agent, processor, startup_time

    startup_time = time.time()
    logger.info("🚀 启动优化版财务智能体API服务...")

    try:
        # 初始化数据库路径
        db_path = os.getenv("DATABASE_PATH", "financial_data.db")
        if not os.path.exists(db_path):
            db_path = os.path.join("data", "financial_data.db")

        logger.info(f"📀 使用数据库: {db_path}")

        # 初始化ReAct Agent智能体架构
        agent = FinancialAgentOptimized(
            db_path=db_path,
            use_react_agent=True  # 启用ReAct Agent智能路由
        )

        # 初始化优化处理器
        processor = OptimizedFinancialProcessor(
            agent.db_tools,
            agent.llm
        )

        logger.info("✅ 优化版智能体初始化完成")

        # 预热系统
        await _warmup_system()

        yield

    except Exception as e:
        logger.error(f"❌ 智能体初始化失败: {e}")
        raise e
    finally:
        # 清理资源
        if processor:
            processor.shutdown()
        logger.info("🔄 服务关闭清理完成")


async def _warmup_system():
    """系统预热"""
    logger.info("🔥 开始系统预热...")

    try:
        # 预热查询
        warmup_queries = [
            "科目01018114总分不平分析",
            "获取不平科目统计",
            "机构020070666异常分析"
        ]

        start_time = time.time()
        for query in warmup_queries:
            result = agent.analyze_imbalance_fast(query, use_cache=False)
            logger.info(f"  预热查询完成: {query[:20]}... (状态: {result.get('status')})")

        warmup_time = time.time() - start_time
        logger.info(f"✅ 系统预热完成，耗时: {warmup_time:.2f}秒")

    except Exception as e:
        logger.warning(f"⚠️ 系统预热失败: {e}")


# 创建FastAPI应用
app = FastAPI(
    title="优化版财务智能体API",
    description="基于LangChain + DuckDB + ChatGLM + PandasAI MCP的高性能财务分析API",
    version="2.0",
    lifespan=lifespan
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_model=Dict[str, str])
async def root():
    """根路径"""
    return {
        "message": "优化版财务智能体API v2.0",
        "status": "running",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查（优化版）"""
    try:
        # 检查智能体状态
        agent_status = "ready" if agent else "not_initialized"

        # 检查数据库状态并获取表数量
        db_status = "connected"
        tables_count = 0
        try:
            if agent and agent.db_tools:
                # 快速查询测试
                test_result = agent.db_tools.get_imbalance_stats_fast()
                if not test_result:
                    db_status = "query_failed"

                # 获取表数量
                try:
                    tables_result = agent.db_tools.connection.execute("SELECT COUNT(*) as count FROM information_schema.tables WHERE table_schema='main'").fetchone()
                    if tables_result:
                        tables_count = tables_result[0]
                except Exception:
                    # DuckDB使用不同的方式查询表
                    try:
                        tables_result = agent.db_tools.connection.execute("SHOW TABLES").fetchall()
                        tables_count = len(tables_result)
                    except Exception:
                        tables_count = 0
        except Exception:
            db_status = "disconnected"

        # 获取性能统计
        performance_stats = {}
        system_load = {
            "uptime": time.time() - startup_time,
            "timestamp": datetime.now().isoformat()
        }

        if agent:
            # 尝试获取性能统计（如果方法存在）
            if hasattr(agent, 'get_performance_stats'):
                agent_stats = agent.get_performance_stats()
                performance_stats.update({"agent": agent_stats})
            else:
                performance_stats.update({"agent": {"status": "ready"}})

        if processor:
            processor_report = processor.get_performance_report()
            performance_stats.update({"processor": "Available"})

        return HealthResponse(
            status="healthy",
            database_status=db_status,
            agent_status=agent_status,
            performance_stats=performance_stats,
            system_load=system_load,
            tables_count=tables_count
        )

    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        raise HTTPException(status_code=500, detail=f"健康检查失败: {str(e)}")


@app.post("/query", response_model=QueryResponse)
async def process_query(request: QueryRequest):
    """处理单个查询（使用智能路由）"""
    if not agent:
        raise HTTPException(status_code=503, detail="智能体未初始化")

    start_time = time.time()

    try:
        logger.info(f"📝 处理查询: {request.query[:50]}...")
        if request.session_id:
            logger.info(f"🔗 使用会话隔离: {request.session_id}")

        # 使用智能路由入口（自动意图分类，支持会话隔离）
        result = agent.process_query_intelligent(
            request.query,
            use_cache=request.use_cache,
            session_id=request.session_id,  # 🆕 传递会话ID
            date_filter=request.date_filter,
            date_filter_mode=request.date_filter_mode
        )

        # 计算总响应时间
        total_time = time.time() - start_time

        # 构建响应
        performance = {
            "total_response_time": total_time,
            "query_time": result.get("performance", {}).get("total_time", 0),
            "cache_hit": result.get("performance", {}).get("cache_hit", False)
        }

        response = QueryResponse(
            status="success",
            data=result,
            performance=performance,
            timestamp=datetime.now().isoformat()
        )

        logger.info(f"✅ 查询完成: {total_time:.2f}s")
        return response

    except Exception as e:
        error_time = time.time() - start_time
        logger.error(f"❌ 查询失败: {e} (耗时: {error_time:.2f}s)")

        return QueryResponse(
            status="error",
            data={"error": str(e), "query": request.query},
            performance={"total_response_time": error_time, "cache_hit": False},
            timestamp=datetime.now().isoformat()
        )


@app.post("/query/batch")
async def process_batch_queries(request: BatchQueryRequest):
    """批量处理查询（优化版）"""
    if not agent:
        raise HTTPException(status_code=503, detail="智能体未初始化")

    start_time = time.time()

    try:
        logger.info(f"🔥 批量处理 {len(request.queries)} 个查询")

        # 使用优化版批量分析
        results = agent.batch_analyze(request.queries)

        # 计算总响应时间
        total_time = time.time() - start_time
        avg_time = total_time / len(request.queries)

        logger.info(f"✅ 批量查询完成: {total_time:.2f}s, 平均: {avg_time:.2f}s/个")

        return {
            "status": "success",
            "results": results,
            "performance": {
                "total_time": total_time,
                "average_time_per_query": avg_time,
                "total_queries": len(request.queries)
            },
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        error_time = time.time() - start_time
        logger.error(f"❌ 批量查询失败: {e}")

        return {
            "status": "error",
            "error": str(e),
            "performance": {"total_time": error_time},
            "timestamp": datetime.now().isoformat()
        }


@app.post("/query/natural-language")
async def process_natural_language_query(request: QueryRequest):
    """自然语言查询（PandasAI）"""
    if not agent:
        raise HTTPException(status_code=503, detail="智能体未初始化")

    start_time = time.time()

    try:
        logger.info(f"🗣️ 自然语言查询: {request.query[:50]}...")

        # 使用PandasAI自然语言查询
        result = agent.query_with_natural_language(
            request.query,
            date_filter=request.date_filter,
            date_filter_mode=request.date_filter_mode,
            session_id=request.session_id
        )

        total_time = time.time() - start_time

        logger.info(f"✅ 自然语言查询完成: {total_time:.2f}s")

        return {
            "status": "success",
            "data": result,
            "performance": {"total_time": total_time},
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        error_time = time.time() - start_time
        logger.error(f"❌ 自然语言查询失败: {e}")

        return {
            "status": "error",
            "error": str(e),
            "performance": {"total_time": error_time},
            "timestamp": datetime.now().isoformat()
        }


@app.post("/query_with_file")
async def query_with_file(
    query: str = Form(...),
    session_id: str = Form(...),
    date_filter: Optional[str] = Form(None),
    date_filter_mode: Optional[str] = Form(None),
    file: UploadFile = File(...)
):
    """
    🆕 核心接口：带CSV文件的智能查询

    工作流程：
    1. 接收CSV文件 + 用户问题
    2. 加载CSV到会话数据库
    3. 注册为动态工具
    4. 智能体综合分析并回答问题

    Args:
        query: 用户问题
        session_id: 会话ID
        date_filter: 日期过滤
        date_filter_mode: 日期模式
        file: CSV文件
    """
    if not agent:
        raise HTTPException(status_code=503, detail="智能体未初始化")

    start_time = time.time()

    try:
        logger.info(f"📎 带文件查询: {query[:50]}... | 文件: {file.filename}")

        # 1. 验证文件
        if not file.filename.endswith('.csv'):
            raise HTTPException(status_code=400, detail="仅支持CSV文件")

        max_size = 50 * 1024 * 1024  # 50MB
        file_content = await file.read()
        if len(file_content) > max_size:
            raise HTTPException(status_code=413, detail="文件大小超过50MB限制")

        # 2. 临时保存CSV
        timestamp = str(int(time.time()))
        safe_filename = file.filename.replace('.csv', '').replace('-', '_').replace(' ', '_')
        table_name = f"session_{session_id}_{safe_filename}_{timestamp}"

        # 3. 🔥 使用PandasAI直接分析（简化版本）
        import pandas as pd
        from io import BytesIO

        df = pd.read_csv(BytesIO(file_content))
        row_count = len(df)
        columns = list(df.columns)

        logger.info(f"📊 CSV数据: {row_count}行, 列名: {columns}")

        # 使用analyze_dataframe_quick进行分析
        analysis_result = agent.analyze_dataframe_quick(df, query)

        # 构建响应
        result = {
            "success": True,
            "ai_analysis": analysis_result.get("analysis", "分析完成"),
            "csv_uploaded": True,
            "csv_info": {
                "filename": file.filename,
                "table_name": table_name,
                "row_count": row_count,
                "columns": columns,
                "field_mapping": analysis_result.get("field_mapping", {})
            }
        }

        # 5. 构建响应
        total_time = time.time() - start_time

        performance = {
            "total_response_time": total_time,
            "csv_load_time": 0,
            "query_time": total_time
        }

        response = QueryResponse(
            status="success",
            data=result,
            performance=performance,
            timestamp=datetime.now().isoformat()
        )

        logger.info(f"✅ 带文件查询完成: {total_time:.2f}s")
        return response

    except HTTPException:
        raise
    except Exception as e:
        error_time = time.time() - start_time
        logger.error(f"❌ 带文件查询失败: {e} (耗时: {error_time:.2f}s)")

        return QueryResponse(
            status="error",
            data={"error": str(e), "query": query},
            performance={"total_response_time": error_time},
            timestamp=datetime.now().isoformat()
        )


@app.get("/stats/performance")
async def get_performance_stats():
    """获取详细性能统计"""
    if not agent:
        raise HTTPException(status_code=503, detail="智能体未初始化")

    try:
        # 收集所有性能统计
        stats = {
            "system": {
                "uptime": time.time() - startup_time,
                "timestamp": datetime.now().isoformat()
            }
        }

        # 智能体统计
        if agent and hasattr(agent, 'get_performance_stats'):
            stats["agent"] = agent.get_performance_stats()

        # 数据库工具统计
        if agent and hasattr(agent.db_tools, 'get_performance_stats'):
            stats["database"] = agent.db_tools.get_performance_stats()

        # LLM统计
        if agent and hasattr(agent.llm, 'get_performance_report'):
            stats["llm"] = agent.llm.get_performance_report()

        # 处理器统计
        if processor:
            stats["processor"] = processor.get_performance_report()

        return {
            "status": "success",
            "stats": stats,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"获取性能统计失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/admin/clear-cache")
async def clear_all_caches():
    """清空所有缓存"""
    if not agent:
        raise HTTPException(status_code=503, detail="智能体未初始化")

    try:
        cleared_caches = []

        # 清空智能体缓存
        if hasattr(agent, 'result_cache'):
            agent.result_cache.clear()
            cleared_caches.append("agent_result_cache")

        # 清空数据库工具缓存
        if hasattr(agent.db_tools, 'clear_cache'):
            agent.db_tools.clear_cache()
            cleared_caches.append("database_cache")

        # 清空LLM缓存
        if hasattr(agent.llm, 'clear_cache'):
            agent.llm.clear_cache()
            cleared_caches.append("llm_cache")

        logger.info(f"🗑️ 已清空缓存: {cleared_caches}")

        return {
            "status": "success",
            "message": f"已清空 {len(cleared_caches)} 个缓存",
            "cleared_caches": cleared_caches,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"清空缓存失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/admin/benchmark")
async def run_benchmark():
    """运行性能基准测试"""
    if not agent:
        raise HTTPException(status_code=503, detail="智能体未初始化")

    try:
        logger.info("🏃 开始性能基准测试...")

        # 定义测试查询
        test_queries = [
            "科目01018114总分不平分析",
            "机构020070666的异常情况",
            "日元账户不平原因",
            "获取所有不平科目",
            "差额超过100万的案例"
        ]

        results = {
            "single_query_performance": [],
            "batch_performance": {},
            "cache_performance": {}
        }

        # 单个查询性能测试
        for query in test_queries:
            start_time = time.time()
            result = agent.analyze_imbalance_fast(query, use_cache=False)
            elapsed_time = time.time() - start_time

            results["single_query_performance"].append({
                "query": query[:30] + "...",
                "time": elapsed_time,
                "status": result.get("status")
            })

        # 批量查询性能测试
        start_time = time.time()
        batch_results = agent.batch_analyze(test_queries)
        batch_time = time.time() - start_time

        results["batch_performance"] = {
            "total_time": batch_time,
            "queries_count": len(test_queries),
            "average_time": batch_time / len(test_queries),
            "improvement_factor": sum(r["time"] for r in results["single_query_performance"]) / batch_time
        }

        # 缓存效果测试
        cache_query = test_queries[0]

        # 首次查询
        start_time = time.time()
        agent.analyze_imbalance_fast(cache_query, use_cache=False)
        first_time = time.time() - start_time

        # 缓存查询
        start_time = time.time()
        agent.analyze_imbalance_fast(cache_query, use_cache=True)
        cached_time = time.time() - start_time

        results["cache_performance"] = {
            "first_query_time": first_time,
            "cached_query_time": cached_time,
            "cache_speedup": first_time / cached_time if cached_time > 0 else 0
        }

        logger.info("✅ 性能基准测试完成")

        return {
            "status": "success",
            "benchmark_results": results,
            "summary": {
                "fastest_single_query": min(r["time"] for r in results["single_query_performance"]),
                "slowest_single_query": max(r["time"] for r in results["single_query_performance"]),
                "batch_improvement": f"{results['batch_performance']['improvement_factor']:.1f}x",
                "cache_improvement": f"{results['cache_performance']['cache_speedup']:.1f}x"
            },
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"性能基准测试失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 🆕 CSV动态上传功能 (2025-11-11)
# 创建上传目录
UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

TEMP_UPLOAD_DIR = UPLOAD_DIR / "tmp"
TEMP_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

TEMP_UPLOAD_CACHE = {}
TEMP_UPLOAD_TTL_SECONDS = 3600  # 1小时有效期
DEFAULT_UPLOAD_SESSION = "global_uploads"


def _cleanup_temp_uploads():
    import time
    now = time.time()
    expired_tokens = []
    for token, meta in TEMP_UPLOAD_CACHE.items():
        if meta.get("expires_at", 0) < now:
            expired_tokens.append(token)

    for token in expired_tokens:
        file_path = TEMP_UPLOAD_CACHE[token].get("file_path")
        if file_path:
            try:
                Path(file_path).unlink(missing_ok=True)
            except Exception:
                pass
        del TEMP_UPLOAD_CACHE[token]


DEFAULT_UPLOAD_SESSION = "global_uploads"


@app.post("/upload_csv")
async def upload_csv(file: UploadFile = File(...), upload_date: Optional[str] = None):
    """CSV文件上传接口 - 支持动态表创建和零拷贝加载

    Args:
        file: 上传的CSV文件

    Returns:
        上传结果和表信息
    """
    try:
        # 1. 文件验证
        if not file.filename.endswith('.csv'):
            raise HTTPException(status_code=400, detail="仅支持CSV文件")

        # 2. 文件大小限制 (200MB) - 支持大型财务数据文件
        max_size = 200 * 1024 * 1024  # 200MB
        file_content = await file.read()
        if len(file_content) > max_size:
            raise HTTPException(status_code=413, detail="文件大小超过200MB限制")

        # 3. 生成唯一表名（避免冲突）
        import time
        timestamp = str(int(time.time()))
        safe_filename = file.filename.replace('.csv', '').replace('-', '_').replace(' ', '_')
        table_name = f"uploaded_{safe_filename}_{timestamp}"

        # 4. 保存文件
        file_path = UPLOAD_DIR / f"{table_name}.csv"
        with open(file_path, "wb") as buffer:
            buffer.write(file_content)

        logger.info(f"📁 文件已保存: {file_path}")

        persist_result = _persist_csv_to_session(
            file_path=file_path,
            original_filename=file.filename,
            session_id=DEFAULT_UPLOAD_SESSION,
            provided_table_name=table_name
        )

        persist_result["file_path"] = str(file_path)
        persist_result["date_range"] = None

        return persist_result

    except HTTPException:
        raise  # 重新抛出HTTP异常
    except Exception as e:
        logger.error(f"❌ CSV上传失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


@app.post("/chat/uploaded_csv_analyze")
async def analyze_uploaded_csv(
    question: str = Form("请分析我刚上传的CSV数据"),
    upload_token: Optional[str] = Form(None),
    file: UploadFile = File(None)
):
    """拖拽CSV后立即分析（内存模式，可返回upload_token供后续保存）。"""
    try:
        _cleanup_temp_uploads()

        if not agent:
            raise HTTPException(status_code=503, detail="智能体未初始化")

        import pandas as pd
        import time

        file_bytes = None
        filename = None
        token = upload_token
        file_path = None

        if upload_token:
            meta = TEMP_UPLOAD_CACHE.get(upload_token)
            if not meta:
                raise HTTPException(status_code=404, detail="上传会话已失效，请重新上传")
            file_path = Path(meta["file_path"])
            if not file_path.exists():
                raise HTTPException(status_code=410, detail="临时文件已过期，请重新上传")
            file_bytes = file_path.read_bytes()
            filename = meta.get("filename", f"upload_{upload_token}.csv")
        else:
            if file is None:
                raise HTTPException(status_code=400, detail="请上传CSV文件")
            if not file.filename.lower().endswith('.csv'):
                raise HTTPException(status_code=400, detail="仅支持CSV文件")

            max_size = 50 * 1024 * 1024
            file_bytes = await file.read()
            if len(file_bytes) > max_size:
                raise HTTPException(status_code=413, detail="文件大小超过50MB限制")

            token = uuid.uuid4().hex
            filename = file.filename
            file_path = TEMP_UPLOAD_DIR / f"{token}.csv"
            with open(file_path, "wb") as buffer:
                buffer.write(file_bytes)

            TEMP_UPLOAD_CACHE[token] = {
                "file_path": str(file_path),
                "filename": filename,
                "created_at": datetime.now().isoformat(),
                "expires_at": time.time() + TEMP_UPLOAD_TTL_SECONDS,
                "persisted": False
            }

        df = pd.read_csv(BytesIO(file_bytes))

        query_text = question.strip() or "请根据上传的CSV数据提供关键洞察和风险提示"
        analysis_result = agent.analyze_dataframe_quick(df, query_text)

        data_preview = df.head(5).to_dict(orient='records')
        columns = [{"name": col, "type": str(df[col].dtype)} for col in df.columns]
        row_count = len(df)

        suggested_table = f"uploaded_{Path(filename).stem.replace('-', '_')}_{token[:6]}"

        return {
            "status": "success",
            "analysis": analysis_result.get("analysis"),
            "field_mapping": analysis_result.get("field_mapping", {}),
            "data_preview": data_preview,
            "columns": columns,
            "row_count": row_count,
            "upload_token": token,
            "file_name": filename,
            "session_id": DEFAULT_UPLOAD_SESSION,
            "suggested_table_name": suggested_table,
            "message": "分析完成，可继续提问或选择保存到分析库",
            "timestamp": datetime.now().isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 上传数据分析失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"上传分析失败: {str(e)}")


@app.post("/chat/persist_uploaded_csv")
async def persist_uploaded_csv(request: PersistUploadRequest):
    """将临时上传的CSV保存到会话数据库，供后续查询。"""
    try:
        _cleanup_temp_uploads()

        meta = TEMP_UPLOAD_CACHE.get(request.upload_token)
        if not meta:
            raise HTTPException(status_code=404, detail="上传令牌无效或已过期")

        file_path = Path(meta["file_path"])
        if not file_path.exists():
            raise HTTPException(status_code=410, detail="临时文件已被清理，请重新上传")

        session_id = request.session_id or DEFAULT_UPLOAD_SESSION

        persist_result = _persist_csv_to_session(
            file_path=file_path,
            original_filename=meta.get("filename", "uploaded.csv"),
            session_id=session_id,
            provided_table_name=request.preferred_table_name,
            upload_date=request.upload_date
        )

        meta["persisted"] = True
        persist_result["upload_token"] = request.upload_token

        return persist_result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 保存上传数据失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"保存失败: {str(e)}")


@app.get("/uploaded_tables")
async def list_uploaded_tables():
    """查看已上传的表列表"""
    try:
        if not agent or not agent.db_tools:
            raise HTTPException(status_code=503, detail="智能体未初始化")

        connections = [("main", agent.db_tools.connection)]
        if hasattr(agent, 'session_manager') and agent.session_manager:
            for session_id, session_tool in agent.session_manager.session_connections.items():
                connections.append((session_id, session_tool.connection))

        uploaded_tables = []
        seen_tables = set()

        for source_name, conn in connections:
            try:
                tables = conn.execute("SHOW TABLES").fetchall()
            except Exception as e:
                logger.warning(f"⚠️ 无法列出 {source_name} 表: {e}")
                continue

            for table in tables:
                table_name = table[0]
                if not (table_name.startswith('uploaded_') or table_name.startswith('session_')):
                    continue
                key = (table_name, source_name)
                if key in seen_tables:
                    continue
                seen_tables.add(key)

                row_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
                columns = conn.execute(f"DESCRIBE {table_name}").fetchall()

                uploaded_tables.append({
                    "table_name": table_name,
                    "row_count": row_count,
                    "columns": [col[0] for col in columns],
                    "data_source": source_name
                })

        return {
            "status": "success",
            "uploaded_tables": uploaded_tables,
            "total_count": len(uploaded_tables),
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"❌ 查询上传表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@app.post("/query_uploaded_table")
async def query_uploaded_table(request: QueryRequest):
    """查询上传表的智能分析接口 - 使用动态注册的工具

    Args:
        request: 包含查询和表名的请求

    Returns:
        智能体分析结果
    """
    if not agent:
        raise HTTPException(status_code=503, detail="智能体未初始化")

    start_time = time.time()

    try:
        logger.info(f"📊 上传表查询: {request.query[:50]}...")

        # 检查是否有动态工具注册
        if not hasattr(agent, 'dynamic_tools') or not agent.dynamic_tools:
            raise HTTPException(status_code=400, detail="没有可用的上传表工具，请先上传CSV文件")

        # 使用智能路由处理查询（会自动选择合适的动态工具）
        result = agent.process_query_intelligent(
            request.query,
            use_cache=request.use_cache,
            session_id=request.session_id,
            date_filter=request.date_filter,
            date_filter_mode=request.date_filter_mode
        )

        # 计算总响应时间
        total_time = time.time() - start_time

        # 构建响应
        performance = {
            "total_response_time": total_time,
            "query_time": result.get("performance", {}).get("total_time", 0),
            "cache_hit": result.get("performance", {}).get("cache_hit", False),
            "dynamic_tools_count": len(agent.dynamic_tools) if hasattr(agent, 'dynamic_tools') else 0
        }

        response = QueryResponse(
            status="success",
            data=result,
            performance=performance,
            timestamp=datetime.now().isoformat()
        )

        logger.info(f"✅ 上传表查询完成: {total_time:.2f}s")
        return response

    except Exception as e:
        error_time = time.time() - start_time
        logger.error(f"❌ 上传表查询失败: {e} (耗时: {error_time:.2f}s)")

        return QueryResponse(
            status="error",
            data={"error": str(e), "query": request.query},
            performance={"total_response_time": error_time, "cache_hit": False},
            timestamp=datetime.now().isoformat()
        )


@app.delete("/uploaded_tables/{table_name}")
async def delete_uploaded_table(table_name: str):
    """删除指定的上传表"""
    try:
        if not table_name.startswith('uploaded_'):
            raise HTTPException(status_code=400, detail="只能删除上传的表")

        if not agent or not agent.db_tools:
            raise HTTPException(status_code=503, detail="智能体未初始化")

        conn = agent.db_tools.connection

        # 删除表
        conn.execute(f"DROP TABLE IF EXISTS {table_name}")

        # 尝试删除对应的CSV文件
        try:
            csv_file = UPLOAD_DIR / f"{table_name}.csv"
            if csv_file.exists():
                csv_file.unlink()
        except Exception as e:
            logger.warning(f"⚠️ 删除CSV文件失败: {e}")

        logger.info(f"🗑️ 表已删除: {table_name}")

        return {
            "status": "success",
            "message": f"表 {table_name} 已删除",
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"❌ 删除表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")


# 🆕 会话管理API接口
@app.post("/sessions/create")
async def create_session():
    """创建新的会话数据库"""
    try:
        if not agent or not agent.session_manager:
            raise HTTPException(status_code=503, detail="会话管理器未初始化")

        session_id = agent.session_manager.create_session()

        logger.info(f"✅ 创建新会话: {session_id}")

        return {
            "status": "success",
            "session_id": session_id,
            "message": f"会话 {session_id} 创建成功",
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"❌ 创建会话失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"创建会话失败: {str(e)}")


@app.get("/sessions/list")
async def list_sessions():
    """列出所有活跃会话"""
    try:
        if not agent or not agent.session_manager:
            raise HTTPException(status_code=503, detail="会话管理器未初始化")

        sessions_info = agent.session_manager.list_sessions()

        return {
            "status": "success",
            "data": sessions_info,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"❌ 获取会话列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取会话列表失败: {str(e)}")


@app.delete("/sessions/{session_id}")
async def cleanup_session(session_id: str, remove_files: bool = False):
    """清理指定的会话"""
    try:
        if not agent or not agent.session_manager:
            raise HTTPException(status_code=503, detail="会话管理器未初始化")

        agent.session_manager.cleanup_session(session_id, remove_files)

        logger.info(f"🧹 会话清理完成: {session_id}")

        return {
            "status": "success",
            "session_id": session_id,
            "message": f"会话 {session_id} 已清理",
            "files_removed": remove_files,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"❌ 清理会话失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"清理会话失败: {str(e)}")


@app.post("/sessions/{session_id}/upload_csv")
async def upload_csv_to_session(session_id: str, file: UploadFile = File(...)):
    """上传CSV到指定会话"""
    try:
        if not agent or not agent.session_manager:
            raise HTTPException(status_code=503, detail="会话管理器未初始化")

        # 确保会话存在
        try:
            agent.session_manager.get_database_connection(session_id)
        except ValueError:
            # 会话不存在，自动创建
            logger.info(f"🔄 会话 {session_id} 不存在，自动创建")
            agent.session_manager.create_session(session_id)

        # 文件验证
        if not file.filename.endswith('.csv'):
            raise HTTPException(status_code=400, detail="仅支持CSV文件")

        # 文件大小限制
        max_size = 50 * 1024 * 1024  # 50MB
        file_content = await file.read()
        if len(file_content) > max_size:
            raise HTTPException(status_code=413, detail="文件大小超过50MB限制")

        # 生成表名
        import time
        timestamp = str(int(time.time()))
        safe_filename = file.filename.replace('.csv', '').replace('-', '_').replace(' ', '_')
        table_name = f"session_{session_id}_{safe_filename}_{timestamp}"

        # 保存文件到会话目录
        session_upload_dir = Path("data/sessions/uploads") / session_id
        session_upload_dir.mkdir(parents=True, exist_ok=True)

        file_path = session_upload_dir / f"{table_name}.csv"
        with open(file_path, "wb") as buffer:
            buffer.write(file_content)

        logger.info(f"📁 会话文件已保存: {file_path}")

        # 使用会话数据库连接加载CSV
        session_db = agent.session_manager.get_database_connection(session_id)
        load_sql = f"""
            CREATE OR REPLACE TABLE {table_name} AS
            SELECT * FROM read_csv_auto('{file_path}',
                parallel=true,
                header=true,
                dateformat='%Y-%m-%d',
                nullstr='null'
            )
        """

        logger.info(f"🔄 开始加载表到会话 {session_id}: {table_name}")
        session_db.connection.execute(load_sql)

        # 获取表信息
        row_count = session_db.connection.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        columns_result = session_db.connection.execute(f"DESCRIBE {table_name}").fetchall()
        columns = [{"name": col[0], "type": col[1]} for col in columns_result]

        # 注册到会话管理器
        agent.session_manager.add_table_to_session(session_id, table_name, str(file_path))

        # 注册动态工具
        success, field_mapping = agent.register_dynamic_table(table_name, str(file_path), session_id)

        logger.info(f"✅ 会话表创建成功: {table_name} ({row_count} 行)")

        return {
            "status": "success",
            "session_id": session_id,
            "table_name": table_name,
            "file_path": str(file_path),
            "row_count": row_count,
            "columns": columns,
            "field_mapping": field_mapping,
            "tool_registered": success,
            "message": f"成功创建会话表 {table_name}，包含 {row_count} 行数据",
            "timestamp": datetime.now().isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 会话CSV上传失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


# 启动配置
def create_app():
    """创建应用实例"""
    return app


if __name__ == "__main__":
    # 从环境变量获取配置
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))

    # 配置ChatGLM API密钥
    # API Key从环境变量获取
    os.environ.setdefault("CHATGLM_MODEL", "glm-4-flash")

    print(f"""
🚀 启动优化版财务智能体API服务
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📡 服务地址: http://{host}:{port}
📚 API文档: http://{host}:{port}/docs
❤️ 健康检查: http://{host}:{port}/health
🏃 性能测试: http://{host}:{port}/admin/benchmark
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🎯 性能目标:
• 单次查询: ≤500ms
• 批量查询: ≤100ms/个
• 缓存命中: ≤50ms
""")

    # 启动服务
    uvicorn.run(
        "api:app",
        host=host,
        port=port,
        reload=False,  # 生产环境关闭热重载
        workers=1,     # 避免多进程导致的缓存问题
        log_level="info"
    )
def _get_or_create_session_connection(session_id: str):
    """获取指定会话的数据库连接（不存在则创建）。"""
    if not agent or not agent.session_manager:
        raise HTTPException(status_code=503, detail="会话管理器未初始化")

    try:
        return agent.session_manager.get_database_connection(session_id)
    except ValueError:
        agent.session_manager.create_session(session_id)
        return agent.session_manager.get_database_connection(session_id)


def _persist_csv_to_session(file_path: Path,
                            original_filename: str,
                            session_id: str,
                            provided_table_name: Optional[str] = None,
                            upload_date: Optional[str] = None) -> Dict[str, Any]:
    import time

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="CSV文件不存在或已被清理")

    conn_wrapper = _get_or_create_session_connection(session_id)
    conn = conn_wrapper.connection

    timestamp = str(int(time.time()))
    safe_filename = original_filename.replace('.csv', '').replace('-', '_').replace(' ', '_')

    table_name = provided_table_name or f"uploaded_{safe_filename}_{timestamp}"
    table_name = table_name.replace('-', '_')

    sanitized_path = str(file_path).replace("'", "''")

    load_sql = f"""
        CREATE OR REPLACE TABLE {table_name} AS
        SELECT * FROM read_csv_auto('{sanitized_path}',
            parallel=true,
            header=true,
            dateformat='%Y-%m-%d',
            nullstr='null'
        )
    """

    conn.execute(load_sql)

    row_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
    columns_result = conn.execute(f"DESCRIBE {table_name}").fetchall()
    columns = [{"name": col[0], "type": col[1]} for col in columns_result]
    sample_data = conn.execute(f"SELECT * FROM {table_name} LIMIT 5").fetchall()

    try:
        agent.session_manager.add_table_to_session(session_id, table_name, str(file_path))
    except Exception as e:
        logger.warning(f"⚠️ 记录会话表失败: {e}")

    field_mapping = {}
    tool_registered = False
    try:
        success, field_mapping = agent.register_dynamic_table(
            table_name,
            str(file_path),
            session_id=session_id
        )
        tool_registered = success
    except Exception as e:
        logger.warning(f"⚠️ 注册动态工具失败: {e}")

    file_size_mb = file_path.stat().st_size / 1024 / 1024

    return {
        "status": "success",
        "table_name": table_name,
        "session_id": session_id,
        "row_count": row_count,
        "columns": columns,
        "sample_data": sample_data,
        "field_mapping": field_mapping,
        "tool_registered": tool_registered,
        "file_size_mb": file_size_mb,
        "rows_imported": row_count,
        "message": f"成功创建表 {table_name}，包含 {row_count} 行数据" + (
            "，智能体工具已注册" if tool_registered else ""
        ),
        "timestamp": datetime.now().isoformat()
    }


# 🆕 4表专用上传系统 (2025-11-12)
# 支持4种财务数据表的专业上传和Schema验证

# 表Schema定义
TABLE_SCHEMAS = {
    "aitrp06": {
        "name": "总分核对结果表",
        "columns": ["机构号", "科目号", "币种", "分户账余额", "总账余额", "总分差额", "分区键"],
        "column_count": 7,
        "key_columns": ["机构号", "科目号", "币种"],
        "description": "总分核对结果数据，用于检测总账与分户账不平问题"
    },
    "aitbb02": {
        "name": "分户余额表",
        "columns": ["会计日期", "账号", "机构号", "科目号", "币种", "分户账余额", "总账余额", "分区键"],
        "column_count": 8,
        "key_columns": ["机构号", "科目号", "币种", "会计日期"],
        "description": "分户账余额数据，包含每个账户的余额信息"
    },
    "bptvchh": {
        "name": "传票历史表",
        "columns": ["借贷方标志", "红蓝字标志", "交易日期", "原交易日期", "金额", "会计日期",
                   "交易时间", "原传票号", "传票号", "传票套内序列号", "账务机构号",
                   "账号", "科目号", "货币符", "分区键"],
        "column_count": 15,
        "key_columns": ["传票号", "科目号", "账号"],
        "description": "传票交易历史记录，包含所有借贷交易明细"
    },
    "bptfhist": {
        "name": "金融交易历史表",
        "columns": ["会计日期", "原交易日志号冲正", "日志号序号", "账号", "传票号",
                   "请求方系统流水号", "借贷方标识", "记账账号", "交易币种",
                   "交易金额", "当前余额", "交易冲销日期", "原交易会计日期",
                   "原交易日志号", "分区键"],
        "column_count": 15,
        "key_columns": ["传票号", "账号", "会计日期"],
        "description": "金融交易历史数据，包含交易流水和余额变动"
    }
}


def validate_table_schema(df, table_type: str) -> dict:
    """验证上传的DataFrame是否符合指定表的Schema

    Args:
        df: 上传的DataFrame
        table_type: 表类型 (aitrp06/aitbb02/bptvchh/bptfhist)

    Returns:
        验证结果字典
    """
    if table_type not in TABLE_SCHEMAS:
        return {
            "valid": False,
            "error": f"未知的表类型: {table_type}",
            "suggestions": f"支持的类型: {', '.join(TABLE_SCHEMAS.keys())}"
        }

    schema = TABLE_SCHEMAS[table_type]
    df_columns = len(df.columns)
    expected_columns = schema["column_count"]

    # 列数验证
    if df_columns != expected_columns:
        return {
            "valid": False,
            "error": f"列数不匹配：上传文件有{df_columns}列，{schema['name']}应有{expected_columns}列",
            "expected_columns": schema["columns"],
            "actual_column_count": df_columns,
            "suggestions": f"请检查CSV文件是否为标准的{schema['name']}格式"
        }

    # 数据类型基本检查
    row_count = len(df)
    if row_count == 0:
        return {
            "valid": False,
            "error": "CSV文件为空，没有数据行",
            "suggestions": "请上传包含有效数据的CSV文件"
        }

    return {
        "valid": True,
        "table_name": schema["name"],
        "column_count": df_columns,
        "row_count": row_count,
        "columns": schema["columns"],
        "message": f"✅ Schema验证通过：{schema['name']} ({row_count:,}行)"
    }


@app.post("/upload_table_data/{table_type}")
async def upload_table_data(
    table_type: str,
    session_id: str = Form(...),
    upload_date: Optional[str] = Form(None),
    file: UploadFile = File(...)
):
    """4表专用上传端点 - 支持Schema验证和会话隔离

    Args:
        table_type: 表类型 (aitrp06/aitbb02/bptvchh/bptfhist)
        session_id: 会话ID
        upload_date: 可选的数据日期标签
        file: CSV文件

    Returns:
        上传结果和验证信息
    """
    try:
        logger.info(f"📊 {table_type}表数据上传: {file.filename} | 会话: {session_id}")

        # 1. 表类型验证
        if table_type not in TABLE_SCHEMAS:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的表类型: {table_type}，支持: {', '.join(TABLE_SCHEMAS.keys())}"
            )

        # 2. 文件验证
        if not file.filename.endswith('.csv'):
            raise HTTPException(status_code=400, detail="仅支持CSV文件")

        # 3. 文件大小限制 (200MB)
        max_size = 200 * 1024 * 1024
        file_content = await file.read()
        if len(file_content) > max_size:
            raise HTTPException(status_code=413, detail="文件大小超过200MB限制")

        logger.info(f"📁 文件大小: {len(file_content) / 1024 / 1024:.2f}MB")

        # 4. 读取CSV并验证Schema
        import pandas as pd
        from io import BytesIO

        df = pd.read_csv(BytesIO(file_content), header=None)  # 假设无header

        # Schema验证
        validation_result = validate_table_schema(df, table_type)

        if not validation_result["valid"]:
            # 🔧 修复：移除中文HTTP header，直接在body中返回建议
            raise HTTPException(
                status_code=400,
                detail=f"{validation_result['error']}\n建议：{validation_result.get('suggestions', '')}"
            )

        logger.info(f"✅ Schema验证通过: {validation_result['message']}")

        # 5. 🔧 关键修复：使用标准表名而不是带session前缀的表名
        # 这样工具函数可以直接查询标准表名，无需修改SQL
        # 会话隔离通过不同的数据库文件实现，不是通过表名前缀
        table_name_mapping = {
            "aitrp06": "aitrp06_table",
            "aitbb02": "aitbb02_table",
            "bptvchh": "bptvchh_table",
            "bptfhist": "bptfhist_table"
        }
        table_name = table_name_mapping[table_type]  # 使用标准表名！

        # 6. 保存到会话数据库
        conn_wrapper = _get_or_create_session_connection(session_id)
        conn = conn_wrapper.connection

        # 保存CSV文件（文件名仍然包含时间戳以避免覆盖）
        import time
        timestamp = str(int(time.time()))
        session_upload_dir = Path("data/sessions/uploads") / session_id
        session_upload_dir.mkdir(parents=True, exist_ok=True)

        csv_filename = f"{table_type}_{timestamp}.csv"
        file_path = session_upload_dir / csv_filename
        with open(file_path, "wb") as buffer:
            buffer.write(file_content)

        logger.info(f"📁 文件已保存: {file_path}")

        # 7. DuckDB零拷贝加载 - 使用正确的DuckDB语法
        schema = TABLE_SCHEMAS[table_type]

        # 简化方法：先加载CSV，然后重命名列
        load_sql = f"""
            CREATE OR REPLACE TABLE {table_name} AS
            SELECT * FROM read_csv_auto('{file_path}',
                header=false,
                parallel=true,
                nullstr='null'
            )
        """

        # 创建临时表
        logger.info(f"🔄 开始加载到DuckDB: {table_name}")
        conn.execute(load_sql)

        # 重命名列以匹配Schema
        for i, col_name in enumerate(schema["columns"]):
            old_col = f"column{i}"
            try:
                conn.execute(f"ALTER TABLE {table_name} RENAME COLUMN {old_col} TO \"{col_name}\"")
            except Exception as e:
                logger.warning(f"列重命名警告 {old_col}->{col_name}: {e}")

        # 8. 验证加载结果
        row_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        columns_result = conn.execute(f"DESCRIBE {table_name}").fetchall()
        columns = [{"name": col[0], "type": col[1]} for col in columns_result]

        # 9. 注册到会话管理器
        if agent and agent.session_manager:
            agent.session_manager.add_table_to_session(session_id, table_name, str(file_path))

        # 10. 注册动态工具（如果需要）
        field_mapping = {}
        tool_registered = False
        if agent:
            try:
                success, field_mapping = agent.register_dynamic_table(
                    table_name,
                    str(file_path),
                    session_id=session_id
                )
                tool_registered = success
            except Exception as e:
                logger.warning(f"⚠️ 注册动态工具失败: {e}")

        file_size_mb = len(file_content) / 1024 / 1024

        logger.info(f"✅ {table_type}表上传完成: {row_count:,}行")

        return {
            "status": "success",
            "table_type": table_type,
            "table_type_name": schema["name"],
            "table_name": table_name,
            "session_id": session_id,
            "row_count": row_count,
            "columns": columns,
            "field_mapping": field_mapping,
            "tool_registered": tool_registered,
            "file_size_mb": round(file_size_mb, 2),
            "file_path": str(file_path),
            "upload_date": upload_date,
            "validation": validation_result,
            "message": f"成功上传{schema['name']}，包含 {row_count:,} 行数据" + (
                "，智能体工具已注册" if tool_registered else ""
            ),
            "timestamp": datetime.now().isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ {table_type}表上传失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


@app.get("/table_schemas")
async def get_table_schemas():
    """获取所有支持的表Schema信息"""
    return {
        "status": "success",
        "schemas": TABLE_SCHEMAS,
        "timestamp": datetime.now().isoformat()
    }

