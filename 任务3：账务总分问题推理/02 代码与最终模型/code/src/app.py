"""
苏州银行财务智能分析平台 - 企业级前端
Bank of Suzhou Financial Intelligence Platform
"""

import streamlit as st
import os
import json
from datetime import datetime, date
from pathlib import Path
import pandas as pd
import base64
from io import BytesIO
from typing import Dict, Any, List, Tuple
import html
import time
from concurrent.futures import ThreadPoolExecutor

# 禁用代理配置
_proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'SOCKS_PROXY', 'ALL_PROXY',
               'http_proxy', 'https_proxy', 'socks_proxy', 'all_proxy']
for _var in _proxy_vars:
    if _var in os.environ:
        del os.environ[_var]

import requests

# ==================== 页面配置 ====================
st.set_page_config(
    page_title="苏州银行 - 财务智能分析平台",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================== 苏州银行配色方案 ====================
SUZHOU_GREEN = "#4A7C59"  # 苏州银行主绿色
SUZHOU_LIGHT_GREEN = "#7BA888"  # 浅绿色
SUZHOU_BG = "#F8F9FA"  # 浅灰背景
SUZHOU_DARK = "#2C3E50"  # 深色文字

# ==================== 自适应主题CSS ====================
st.markdown(f"""
<style>
    /* 隐藏默认的Streamlit元素 */
    #MainMenu {{visibility: hidden;}}
    footer {{visibility: hidden;}}
    header {{visibility: hidden;}}

    /* 苏州银行品牌色（固定，不随主题变化） */
    :root {{
        --suzhou-green: {SUZHOU_GREEN};
        --suzhou-light-green: {SUZHOU_LIGHT_GREEN};
    }}

    /* 浅色主题（默认） */
    .bank-header {{
        background: var(--background-color, white);
        padding: 1.5rem 2rem;
        border-bottom: 3px solid var(--suzhou-green);
        margin-bottom: 2rem;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05);
    }}

    .bank-title {{
        font-size: 1.8rem;
        font-weight: 600;
        color: var(--text-color, {SUZHOU_DARK});
        margin: 0;
    }}

    .bank-subtitle {{
        font-size: 0.95rem;
        color: var(--secondary-text-color, #7f8c8d);
        margin-top: 0.3rem;
    }}

    /* 示例问题卡片 */
    .example-card {{
        background: linear-gradient(135deg, var(--suzhou-green) 0%, var(--suzhou-light-green) 100%);
        color: white;
        padding: 1rem 1.5rem;
        border-radius: 6px;
        margin: 0.5rem 0;
        cursor: pointer;
        transition: all 0.3s ease;
        border: none;
    }}

    .example-card:hover {{
        transform: translateX(5px);
        box-shadow: 0 4px 12px rgba(74, 124, 89, 0.3);
    }}

    /* 结果展示 */
    .result-box {{
        background: var(--background-color, white);
        padding: 1.5rem;
        border-radius: 8px;
        border-left: 4px solid var(--suzhou-green);
        margin: 1rem 0;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05);
    }}

    /* 按钮样式 */
    .stButton>button {{
        background: var(--suzhou-green);
        color: white;
        border: none;
        border-radius: 6px;
        padding: 0.6rem 2rem;
        font-weight: 500;
        transition: all 0.3s ease;
    }}

    .stButton>button:hover {{
        background: var(--suzhou-light-green);
        box-shadow: 0 4px 12px rgba(74, 124, 89, 0.3);
    }}

    /* 日期选择器标签 */
    .date-filter-label {{
        color: var(--suzhou-green);
        font-weight: 600;
        font-size: 1.1rem;
        margin-bottom: 1rem;
    }}

    /* 思维链动画样式 */
    .thinking-animation {{
        background: linear-gradient(135deg, var(--suzhou-green) 0%, var(--suzhou-light-green) 100%);
        color: white;
        padding: 1rem 1.5rem;
        border-radius: 10px;
        margin: 1rem 0;
        box-shadow: 0 8px 24px rgba(0,0,0,0.12);
    }}

    .thinking-step {{
        display: flex;
        align-items: center;
        margin: 0.4rem 0;
        opacity: 0.35;
        transition: opacity 0.3s ease;
    }}

    .thinking-step.active {{
        opacity: 1;
    }}

    .thinking-icon {{
        width: 26px;
        height: 26px;
        border-radius: 50%;
        background: rgba(255,255,255,0.2);
        display: flex;
        align-items: center;
        justify-content: center;
        margin-right: 0.85rem;
        font-size: 1rem;
    }}

    .thinking-text {{
        font-size: 0.92rem;
        line-height: 1.35;
        letter-spacing: 0.02em;
    }}

    .thinking-caption {{
        margin-top: 0.6rem;
        font-size: 0.85rem;
        color: rgba(255,255,255,0.9);
        border-top: 1px solid rgba(255,255,255,0.15);
        padding-top: 0.5rem;
    }}

    @keyframes spin {{
        0% {{ transform: rotate(0deg); }}
        100% {{ transform: rotate(360deg); }}
    }}

    @keyframes fadeInSlide {{
        0% {{
            opacity: 0;
            transform: translateY(10px);
        }}
        100% {{
            opacity: 1;
            transform: translateY(0);
        }}
    }}

    /* 示例问题小按钮样式 */
    .stButton>button[kind="secondary"] {{
        background: rgba(74, 124, 89, 0.1) !important;
        color: var(--suzhou-green) !important;
        border: 1px solid rgba(74, 124, 89, 0.2) !important;
        border-radius: 20px !important;
        padding: 0.3rem 0.8rem !important;
        font-size: 0.85rem !important;
        font-weight: 400 !important;
        height: auto !important;
        min-height: auto !important;
        margin: 0.2rem !important;
    }}

    .stButton>button[kind="secondary"]:hover {{
        background: rgba(74, 124, 89, 0.2) !important;
        border-color: var(--suzhou-green) !important;
        transform: translateY(-1px) !important;
        box-shadow: 0 2px 8px rgba(74, 124, 89, 0.2) !important;
    }}

    /* 示范推理链卡片 */
    .guided-card {{
        background: #f5f7fa;
        border: 1px solid rgba(0,0,0,0.06);
        border-radius: 6px;
        padding: 0.9rem 1rem;
        margin-bottom: 0.8rem;
    }}

    .guided-card.active {{
        border-color: var(--suzhou-green);
        box-shadow: 0 0 0 1px rgba(74,124,89,0.2);
    }}

    .guided-card-title {{
        font-weight: 600;
        color: #1f2d3d;
        margin-bottom: 0.35rem;
        font-size: 0.95rem;
    }}

    .guided-card-desc {{
        font-size: 0.88rem;
        color: #4b5563;
        line-height: 1.4;
    }}

    /* 深色主题适配 */
    @media (prefers-color-scheme: dark) {{
        .bank-header {{
            background: var(--background-color, #1E1E1E);
            box-shadow: 0 2px 8px rgba(255,255,255,0.05);
        }}

        .bank-title {{
            color: var(--text-color, #E0E0E0);
        }}

        .bank-subtitle {{
            color: var(--secondary-text-color, #B0B0B0);
        }}

        .result-box {{
            background: var(--background-color, #1E1E1E);
            box-shadow: 0 2px 8px rgba(255,255,255,0.05);
        }}

        .example-hint {{
            background: rgba(74, 124, 89, 0.2);
            color: #7BA888;
            border: 1px solid rgba(74, 124, 89, 0.3);
        }}

        .example-hint:hover {{
            background: rgba(74, 124, 89, 0.3);
        }}

        /* 深色模式下的info提示框 */
        .stInfo {{
            background-color: rgba(74, 124, 89, 0.2) !important;
        }}
    }}
</style>
""", unsafe_allow_html=True)

# ==================== 页面头部 ====================
def render_header():
    """渲染页面头部 - 精简样式，去掉顶部白框"""

    # 使用Streamlit原生列布局（文本在左，Logo在右侧顶部）
    col_text, col_logo = st.columns([3, 1])

    with col_text:
        st.markdown(f"""
        <div style="text-align: center; padding: 0.4rem 0 0.2rem;">
            <h1 style="margin: 0; font-size: 2.5rem; font-weight: 700;
                       letter-spacing: 0.04em; color: {SUZHOU_DARK};">
                账务总分问题推理平台
            </h1>
            <p style="margin: 0.35rem 0 0; font-size: 1.1rem; font-weight: 500;
                      color: #0f9d58; letter-spacing: 0.05em;">
                洞察总分不平，智能追溯根因
            </p>
        </div>
        """, unsafe_allow_html=True)

    with col_logo:
        try:
            st.markdown("<div style='text-align: right; padding-top: 0.2rem;'>", unsafe_allow_html=True)
            st.image("assets/logo.svg", width=140)
            st.markdown("</div>", unsafe_allow_html=True)
        except Exception:
            st.markdown("""
            <div style="display: flex; justify-content: flex-end; padding-top: 0.2rem;">
                <div style="text-align: right;">
                    <div style="font-size: 1.4rem; font-weight: 700; color: #4A7C59;">苏州银行</div>
                    <div style="font-size: 0.8rem; color: #7f8c8d;">BANK OF SUZHOU</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

# ==================== 会话状态初始化 ====================
if 'query_history' not in st.session_state:
    st.session_state.query_history = []
if 'current_result' not in st.session_state:
    st.session_state.current_result = None
if 'date_filter' not in st.session_state:
    st.session_state.date_filter = None
if 'date_filter_mode' not in st.session_state:
    st.session_state.date_filter_mode = "全部数据"
if 'selected_guided_step' not in st.session_state:
    st.session_state.selected_guided_step = None

# 🆕 添加CSV上传状态管理
if 'upload_sessions' not in st.session_state:
    st.session_state.upload_sessions = {}
if 'current_session_id' not in st.session_state:
    import uuid
    st.session_state.current_session_id = str(uuid.uuid4())  # 生成会话ID
if 'pending_uploads' not in st.session_state:
    st.session_state.pending_uploads = {}
if 'query_text' not in st.session_state:
    st.session_state.query_text = ""

# ==================== API配置 ====================
# 强制使用本地后端，忽略环境变量干扰
API_BASE_URL = "http://localhost:8000"

# 全局超时配置（秒）
CONNECT_TIMEOUT = float(os.getenv("FIN_AGENT_CONNECT_TIMEOUT", "10"))
READ_TIMEOUT = float(os.getenv("FIN_AGENT_READ_TIMEOUT", "360"))
UPLOAD_READ_TIMEOUT = float(os.getenv("FIN_AGENT_UPLOAD_TIMEOUT", "600"))

REQUEST_TIMEOUT = (CONNECT_TIMEOUT, READ_TIMEOUT)
UPLOAD_TIMEOUT = (CONNECT_TIMEOUT, UPLOAD_READ_TIMEOUT)

GUIDED_SCENARIOS: List[Dict[str, str]] = [
    {
        "title": "阶段1｜定位差额峰值",
        "description": "先把日期过滤设置为2025-06-01至2025-06-05，再用这道问题识别差额绝对值前十的科目、机构、币种与差额分布。",
        "query": "请在日期过滤设置为2025-06-01至2025-06-05后，列出差额绝对值排名前十的总分不平科目，并展示各科目的机构、币种、分区键及具体差额，同时给出简洁的差额分布可视化。"
    },
    {
        "title": "阶段2｜深挖主科目",
        "description": "沿用阶段1结果，聚焦科目01018114与机构020070666，查看2025年6月全月的差额走势和触发日期。",
        "query": "延续上一结果，聚焦科目01018114与机构020070666，汇总2025年6月全月的总分差额及出现异常的日期，并结合数据说明差额持续存在的业务背景。"
    },
    {
        "title": "阶段3｜凭证追溯",
        "description": "基于阶段2，调取该科目关联的凭证/交易摘要，判断流程断点。",
        "query": "针对科目01018114与机构020070666，请调取相关凭证明细与交易摘要，指出可能的流程断点、涉及的规则编号以及可复核的字段。"
    },
    {
        "title": "阶段4｜上传对比",
        "description": "上传 aitrp06/bptvchh 等会话数据后，用此问题对比会话与主库差额，定位新增异常。",
        "query": "我已经在当前会话上传了aitrp06和bptvchh补充CSV，请对比会话数据与主库，列出差额最大的三条记录并说明差异来源及对应日期。"
    },
    {
        "title": "阶段5｜生成整改蓝图",
        "description": "整合前四步的发现，输出整改路线和待追加验证项。",
        "query": "结合前面所有发现，请生成一份整改蓝图：总结差额根因、即时纠偏动作、需要追加验证的表或字段，以及后续监控重点。"
    }
]

def fetch_table_schemas() -> Dict[str, Any]:
    """获取后端暴露的四表Schema信息（带缓存 + 重试 + TTL）。"""
    cache_key = "table_schemas_cache"
    ts_key = "table_schemas_fetched_at"
    ttl_seconds = 60

    cached = st.session_state.get(cache_key)
    fetched_at = st.session_state.get(ts_key)
    if cached and fetched_at:
        if (datetime.now() - fetched_at).total_seconds() < ttl_seconds:
            return cached

    for attempt in range(3):
        try:
            response = requests.get(f"{API_BASE_URL}/table_schemas", timeout=5)
            if response.status_code == 200:
                schemas = response.json().get("schemas", {})
                if schemas:
                    st.session_state[cache_key] = schemas
                    st.session_state[ts_key] = datetime.now()
                    return schemas
        except requests.RequestException:
            time.sleep(0.5 * (attempt + 1))

    return cached or {}

def record_pending_upload(table_type: str, schema: Dict[str, Any], uploaded_file):
    """将用户拖拽的CSV暂存到session_state，等待统一上传。"""
    if not uploaded_file:
        return

    file_bytes = uploaded_file.getvalue()
    st.session_state.pending_uploads[table_type] = {
        "name": uploaded_file.name,
        "content": file_bytes,
        "size_mb": round(len(file_bytes) / (1024 * 1024), 2),
        "schema_name": schema.get("name", table_type)
    }

def upload_pending_tables() -> Tuple[List[Dict[str, Any]], List[str]]:
    """依次上传待提交文件，返回成功列表与错误信息。"""
    successes: List[Dict[str, Any]] = []
    errors: List[str] = []

    for table_type, meta in st.session_state.pending_uploads.items():
        files = {"file": (meta["name"], meta["content"], "text/csv")}
        data = {
            "session_id": st.session_state.current_session_id,
            "upload_date": st.session_state.date_filter or ""
        }

        try:
            response = requests.post(
                f"{API_BASE_URL}/upload_table_data/{table_type}",
                files=files,
                data=data,
                timeout=UPLOAD_TIMEOUT
            )
            if response.status_code == 200:
                result = response.json()
                result.update({
                    "table_type": table_type,
                    "schema_name": meta.get("schema_name", table_type),
                    "filename": meta["name"]
                })
                successes.append(result)
            else:
                detail = response.json().get("detail", "未知错误")
                errors.append(f"{meta['name']}: {detail}")
        except Exception as exc:
            errors.append(f"{meta['name']}: {exc}")

    return successes, errors

def query_agent(query: str, date_filter: str = None, date_filter_mode: str = None, session_id: str = None):
    """调用后端API"""
    try:
        # 构建请求数据
        request_data = {
            "query": query,
            "use_cache": True,
            "date_filter": date_filter,
            "date_filter_mode": date_filter_mode
        }

        # 🔧 关键修复：如果有session_id，则传递给后端
        if session_id:
            request_data["session_id"] = session_id

        response = requests.post(
            f"{API_BASE_URL}/query",
            json=request_data,
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "data": {"error": str(e)}}

def upload_csv_api(file_bytes, filename):
    """上传CSV文件"""
    try:
        files = {"file": (filename, file_bytes, "text/csv")}
        response = requests.post(
            f"{API_BASE_URL}/chat/uploaded_csv_analyze",
            files=files,
            data={"question": "请分析这个CSV数据的基本情况"},
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "message": str(e)}

def query_with_csv(query: str, file_bytes, filename: str, session_id: str,
                   date_filter: str = None, date_filter_mode: str = None):
    """调用后端API - 带CSV文件的查询"""
    try:
        # 构建multipart/form-data请求
        files = {"file": (filename, file_bytes, "text/csv")}
        data = {
            "query": query,
            "session_id": session_id,
            "date_filter": date_filter or "",
            "date_filter_mode": date_filter_mode or ""
        }

        response = requests.post(
            f"{API_BASE_URL}/query_with_file",
            files=files,
            data=data,
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "data": {"error": str(e)}}

# ==================== 侧边栏：日期过滤 ====================
with st.sidebar:
    st.markdown('<div class="date-filter-label">📅 日期过滤设置</div>', unsafe_allow_html=True)

    date_mode = st.radio(
        "选择日期模式",
        ["全部数据", "单个日期", "日期范围", "多日期对比"],
        key="date_mode_selector"
    )

    st.session_state.date_filter_mode = date_mode

    if date_mode == "单个日期":
        selected_date = st.date_input(
            "选择日期",
            value=date(2025, 6, 7),
            min_value=date(2025, 6, 1),
            max_value=date(2025, 6, 10)
        )
        st.session_state.date_filter = selected_date.strftime("%Y%m%d")
        st.info(f"📅 当前过滤：{selected_date.strftime('%Y年%m月%d日')}")

    elif date_mode == "日期范围":
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input(
                "起始日期",
                value=date(2025, 6, 2),
                min_value=date(2025, 6, 1),
                max_value=date(2025, 6, 10)
            )
        with col2:
            end_date = st.date_input(
                "结束日期",
                value=date(2025, 6, 10),
                min_value=date(2025, 6, 1),
                max_value=date(2025, 6, 10)
            )
        st.session_state.date_filter = f"{start_date.strftime('%Y%m%d')},{end_date.strftime('%Y%m%d')}"
        st.info(f"📅 范围：{start_date.strftime('%m/%d')} - {end_date.strftime('%m/%d')}")

    elif date_mode == "多日期对比":
        dates = st.multiselect(
            "选择多个日期",
            options=[date(2025, 6, i) for i in range(1, 11)],
            default=[date(2025, 6, 2), date(2025, 6, 10)],
            format_func=lambda d: d.strftime("%Y-%m-%d")
        )
        if dates:
            date_strs = [d.strftime("%Y%m%d") for d in dates]
            st.session_state.date_filter = ",".join(date_strs)
            st.info(f"📅 对比 {len(dates)} 个日期")

    else:  # 全部数据
        st.session_state.date_filter = None
        st.info("📅 使用全部日期数据")

    # 系统信息已隐藏，仅保持后台连接检查
    try:
        health = requests.get(f"{API_BASE_URL}/health", timeout=1)
    except:
        pass

    st.markdown("<hr style='margin:1.2rem 0; border-color: rgba(0,0,0,0.08);'>", unsafe_allow_html=True)
    st.markdown("<div class='guided-card-title' style='font-size:1.05rem;'>示范推理链</div>", unsafe_allow_html=True)
    st.caption("建议按顺序体验，快速了解系统如何诊断与追溯总分不平。")

    selected_step = st.session_state.get("selected_guided_step")
    for idx, scenario in enumerate(GUIDED_SCENARIOS):
        title_html = html.escape(scenario["title"])
        desc_html = html.escape(scenario["description"])
        card_class = "guided-card active" if selected_step == idx else "guided-card"
        st.markdown(
            f"""
            <div class='{card_class}'>
                <div class='guided-card-title'>{title_html}</div>
                <div class='guided-card-desc'>{desc_html}</div>
            </div>
            """,
            unsafe_allow_html=True
        )
        if st.button("填入这一问题", key=f"guided_btn_{idx}", use_container_width=True):
            st.session_state.query_text = scenario["query"]
            st.session_state.selected_guided_step = idx
            st.rerun()

# ==================== 主页面 ====================
render_header()

# ==================== 数据互动面板 ====================
st.markdown("### 🧮 数据互动面板")
table_schemas = fetch_table_schemas()

interaction_container = st.container()
with interaction_container:
    if st.session_state.upload_sessions:
        st.markdown("**📎 已同步的数据：**")
        chips = st.columns(len(st.session_state.upload_sessions))
        for idx, (table_type, meta) in enumerate(st.session_state.upload_sessions.items()):
            with chips[idx]:
                st.markdown(f"""
                <div style='background: rgba(74, 124, 89, 0.12); padding: 0.7rem;
                            border-radius: 8px; border-left: 3px solid #4A7C59;'>
                    <strong>{meta['schema_name']}</strong><br>
                    <small>{meta['filename']} · {meta['rows']:,} 行</small>
                </div>
                """, unsafe_allow_html=True)

    st.markdown("#### 1. 拖拽上传四类财务数据")

    if not table_schemas:
        st.warning("未能获取表结构，系统已自动重试，请确认后端已启动后刷新页面。")
    else:
        upload_tabs = st.tabs([f"📄 {schema['name']}" for schema in table_schemas.values()])
        for idx, (table_type, schema) in enumerate(table_schemas.items()):
            with upload_tabs[idx]:
                st.markdown(f"**{schema['name']}** · {schema['description']}")

                with st.expander("📋 查看字段模板"):
                    st.markdown(f"**列数**：{schema['column_count']}")
                    st.markdown(f"**关键字段**：{', '.join(schema['key_columns'])}")
                    cols_html = "<br>".join([f"{i+1}. {col}" for i, col in enumerate(schema['columns'])])
                    st.markdown(cols_html, unsafe_allow_html=True)

                uploaded_table_file = st.file_uploader(
                    f"请选择 {schema['name']} 的 CSV 文件（可拖拽上传）",
                    type=['csv'],
                    key=f"pending_{table_type}",
                    help="拖拽或点击上传，稍后与问题一起提交"
                )

                if uploaded_table_file:
                    record_pending_upload(table_type, schema, uploaded_table_file)
                    st.success(f"已加入上传队列：{uploaded_table_file.name}")

                if table_type in st.session_state.pending_uploads:
                    pending_meta = st.session_state.pending_uploads[table_type]
                    st.info(f"待提交文件：{pending_meta['name']} ({pending_meta['size_mb']:.2f}MB)")
                    if st.button("移除该文件", key=f"remove_{table_type}"):
                        del st.session_state.pending_uploads[table_type]
                        st.rerun()

    st.markdown("#### 2. 输入分析问题")
    query_input = st.text_area(
        "请输入您的财务分析问题",
        key="query_text_area",
        value=st.session_state.query_text,
        height=100,
        placeholder="例如：对比我上传的总分核对表和系统数据的差异..."
    )
    st.session_state.query_text = query_input

    submit_btn = st.button("📤 上传并分析", type="primary", use_container_width=True)

# 思维链提示（精简版）
def show_thinking_process():
    """渲染单行提示以展示智能体进度"""
    thinking_placeholder = st.empty()

    def render(message: str):
        thinking_placeholder.markdown(f"🧠 {message}")

    render("智能体正在调度所需的数据与工具")
    return thinking_placeholder, render


def run_query_with_dynamic_animation(
    query_text: str,
    date_filter: str,
    date_filter_mode: str,
    session_id: str,
    update_thinking_fn,
    messages: List[str] = None
):
    """异步执行查询并在等待期间实时刷新思维链动画。"""
    if not messages:
        messages = [
            "LangChain 正在选择最优工具",
            "正在检索多表数据",
            "PandasAI 正在生成洞察",
            "LLM 正在整合推理链"
        ]

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(
            query_agent,
            query_text,
            date_filter,
            date_filter_mode,
            session_id=session_id
        )

        try:
            # 初始化为首条信息
            current_index = 0
            update_thinking_fn(messages[current_index])

            # 动态分配每一步的展示时间（根据步骤数量控制总时长）
            step_interval = max(1.2, min(5.0, 12 / max(len(messages), 1)))
            next_switch_time = time.time() + step_interval

            while not future.done():
                now = time.time()
                if current_index + 1 < len(messages) and now >= next_switch_time:
                    current_index += 1
                    update_thinking_fn(messages[current_index])
                    next_switch_time = now + step_interval
                time.sleep(0.3)

            # Future 已完成，展示最终状态
            update_thinking_fn("分析完成，正在生成结论")
            return future.result()

        finally:
            time.sleep(0.3)

# 处理查询
if submit_btn:
    if not query_input.strip():
        st.warning("请先输入需要分析的问题。")
    else:
        thinking_placeholder, update_thinking = show_thinking_process()
        upload_messages = []
        if st.session_state.pending_uploads:
            update_thinking("检测到会话上传，正在注入临时数据")
            with st.spinner("正在上传并校验CSV数据..."):
                successes, errors = upload_pending_tables()

            if errors:
                # 修复：使用思维链占位符清理提示，而非未定义的thinking_container
                thinking_placeholder.empty()
                for err in errors:
                    st.error(f"❌ 上传失败：{err}")
                st.stop()

            for item in successes:
                st.session_state.upload_sessions[item["table_type"]] = {
                    "schema_name": item["schema_name"],
                    "filename": item["filename"],
                    "table_name": item["table_name"],
                    "rows": item.get("row_count", 0),
                    "timestamp": item.get("timestamp"),
                }
                upload_messages.append(f"{item['schema_name']} · {item['row_count']:,} 行")

            st.session_state.pending_uploads = {}
            if upload_messages:
                st.success("、".join(upload_messages) + " 上传成功，已写入当前会话数据库。")
                update_thinking("会话数据就绪，准备联通主库")
            else:
                update_thinking("等待上传文件或直接解析主库数据")
        else:
            update_thinking("直接联通主库")

        try:
            update_thinking("LangChain 正在选择最优工具")
            session_bound_id = (
                st.session_state.current_session_id if st.session_state.upload_sessions else None
            )
            result = run_query_with_dynamic_animation(
                query_input,
                st.session_state.date_filter,
                st.session_state.date_filter_mode,
                session_id=session_bound_id,
                update_thinking_fn=update_thinking,
                messages=[
                    "LangChain 正在选择最优工具",
                    "正在交织多表查询与凭证检索",
                    "PandasAI 正在生成可视化洞察",
                    "LLM 正在整合推理链"
                ]
            )
            update_thinking("分析完成，正在呈现结果")
            thinking_placeholder.empty()
            st.session_state.current_result = result
            st.session_state.query_history.insert(0, {
                "query": query_input,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "result": result,
                "has_csv": bool(upload_messages)
            })

        except Exception as e:
            thinking_placeholder.empty()
            st.error(f"查询过程中出现错误: {str(e)}")

# 显示结果
if st.session_state.current_result:
    result = st.session_state.current_result

    if result.get("status") == "success":
        st.markdown("### ✅ 分析结果")

        data = result.get("data", {})
        analysis = data.get("ai_analysis", "")

        if analysis:
            st.markdown(f"""
            <div class="result-box">
                {analysis.replace(chr(10), '<br>')}
            </div>
            """, unsafe_allow_html=True)

        # 显示应用的日期过滤（如果有）
        if data.get("date_filter"):
            st.info(f"📅 应用的日期过滤：{data.get('date_filter')}")

        visualizations = data.get("visualizations", []) or []
        if not visualizations:
            if data.get("chart_data") or data.get("table_preview"):
                visualizations = [{
                    "chart_data": data.get("chart_data", []),
                    "table_preview": data.get("table_preview", []),
                    "analysis_text": analysis,
                    "metadata": {}
                }]

        if visualizations:
            st.markdown("#### 📊 可视化分析")

            for idx, viz in enumerate(visualizations):
                chart_data = viz.get("chart_data") or []
                table_preview = viz.get("table_preview") or []
                metadata = viz.get("metadata") or {}

                chart_image = viz.get("chart_image")

                if chart_data:
                    chart_df = pd.DataFrame(chart_data)
                    metric_candidates = [col for col in ["abs_diff", "总分差额", "差额绝对值"] if col in chart_df.columns]
                    label_columns = [col for col in ["机构号", "科目号", "币种", "分区键"] if col in chart_df.columns]

                    if metric_candidates:
                        metric_col = metric_candidates[0]
                        if label_columns:
                            label_series = chart_df[label_columns].astype(str).agg(" / ".join, axis=1)
                            chart_df["label"] = label_series
                        else:
                            chart_df["label"] = [f"记录{i+1}" for i in range(len(chart_df))]

                        display_df = chart_df[["label", metric_col]].set_index("label")
                        display_df.columns = ["差额(绝对值)"]
                        st.bar_chart(display_df, use_container_width=True, height=320)
                    else:
                        st.info("当前可视化数据缺少数值列，暂无法绘制图表。")
                else:
                    st.info("暂无可视化数据。")

                if chart_image and Path(chart_image).exists():
                    st.image(chart_image, use_column_width=True, caption="PandasAI 自动生成的图像")

                if table_preview:
                    preview_df = pd.DataFrame(table_preview)
                    st.dataframe(
                        preview_df,
                        use_container_width=True,
                        height=min(400, 100 + 25 * len(preview_df))
                    )

                meta_items = []
                if metadata.get("date_filter"):
                    meta_items.append(f"日期：{metadata['date_filter']}")
                if metadata.get("data_source"):
                    meta_items.append(f"数据源：{metadata['data_source']}")
                if metadata.get("row_count"):
                    meta_items.append(f"样本：{metadata['row_count']} 条")
                if meta_items:
                    st.caption(" | ".join(meta_items))
                if idx < len(visualizations) - 1:
                    st.markdown("---")

    else:
        error_msg = result.get("data", {}).get("error", "未知错误")
        st.markdown(f"""
        <div class="warning-box">
            ⚠️ 查询失败：{error_msg}
        </div>
        """, unsafe_allow_html=True)

# 页面底部
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #7f8c8d; padding: 2rem 0;'>
    <p style='margin: 0;'>苏州银行账务总分问题推理平台  © 2025</p>
    <p style='margin: 0.5rem 0 0 0; font-size: 0.9rem;'>
        Powered by LangChain ReAct Agent + PandasAI 3.0
    </p>
</div>
""", unsafe_allow_html=True)
