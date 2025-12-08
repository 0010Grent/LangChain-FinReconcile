# -*- coding: utf-8 -*-
"""
自主构建的RAG系统 - 基于memoryos和知识图谱
完全自主控制文档处理、向量化、索引和检索过程，并集成知识图谱增强功能
"""
import os
import streamlit as st
import dashscope
from http import HTTPStatus
from typing import List, Dict, Any
import time
import logging
import json
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss
import pickle
from pathlib import Path

# 添加知识图谱可视化所需库
try:
    import networkx as nx
    import matplotlib.pyplot as plt
    import matplotlib
    matplotlib.use('Agg')  # Use non-interactive backend
    import streamlit.components.v1 as components
    import plotly.graph_objects as go
    import plotly.express as px
    from pyvis.network import Network
    import pandas as pd
    KG_VISUALIZATION_AVAILABLE = True
except ImportError:
    KG_VISUALIZATION_AVAILABLE = False
    st.warning("知识图谱可视化库未安装，将无法显示知识图谱可视化。请运行: pip install networkx matplotlib plotly pyvis pandas")

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 设置页面配置
st.set_page_config(
    page_title="智能金融问答系统",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 添加MathJax支持以改善数学公式显示
st.markdown("""
<script src="https://polyfill.io/v3/polyfill.min.js?features=es6"></script>
<script id="MathJax-script" async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
""", unsafe_allow_html=True)

# 自定义CSS样式
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        color: transparent;
    }
    .stButton>button {
        border-radius: 10px;
        height: 3rem;
    }
    .st-emotion-cache-1v0mbdj {
        border-radius: 10px;
    }
    .block-container {
        padding-top: 1rem;
        padding-bottom: 1rem;
    }
    .stTextArea textarea {
        border-radius: 10px;
        border: 2px solid #e0e0e0;
    }
    .stSelectbox, .stSlider, .stNumberInput {
        border-radius: 8px;
    }
    /* 改进数学公式显示 */
    .math-content {
        font-size: 1.1em;
        line-height: 1.6;
    }
    .math-content p {
        line-height: 1.8;
    }
    /* 苏州银行logo样式 */
    .bank-logo {
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 999;
        width: 120px;
        height: auto;
    }
</style>
""", unsafe_allow_html=True)

# 添加苏州银行logo
import os
import base64
logo_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "suzhou_bank_logo.png")
if os.path.exists(logo_path):
    # 读取图片并转换为base64
    with open(logo_path, "rb") as f:
        logo_data = f.read()
        logo_base64 = base64.b64encode(logo_data).decode()

    # 在页面右上角显示logo，不固定位置，稍微大一点
    st.markdown(
        f'<div style="position: absolute; top: 20px; right: 20px;">'
        f'<img src="data:image/png;base64,{logo_base64}" alt="苏州银行logo" style="width: 150px; height: auto;">'
        f'</div>',
        unsafe_allow_html=True
    )
else:
    # 如果图片不存在，显示占位信息
    st.markdown(
        '<div style="position: absolute; top: 20px; right: 20px; font-size: 16px; color: #666;">'
        '苏州银行Logo'
        '</div>',
        unsafe_allow_html=True
    )

st.markdown("<h1 class='main-header'>智能金融问答系统</h1>", unsafe_allow_html=True)

import os
# 从环境变量获取API密钥，如果不存在则使用默认值或提示用户设置
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
if not DASHSCOPE_API_KEY:
    st.warning("未设置DASHSCOPE_API_KEY环境变量，请在环境变量中设置API密钥以保证安全性")

dashscope.api_key = DASHSCOPE_API_KEY

st.markdown("---")

# 全局变量
if 'system_initialized' not in st.session_state:
    st.session_state.system_initialized = False
    st.session_state.memoryos_instance = None
    st.session_state.faiss_index = None
    st.session_state.chunks = []
    st.session_state.kg_processor = None  # 新增：知识图谱处理器
    st.session_state.conversation_history = []
    st.session_state.pause_requested = False  # 暂停标志

# 添加memoryos模块路径 - 在组织化项目中，我们从组织化的memoryos-pypi目录导入
import sys
import os

# Add the memoryos-pypi directory in the organized project to path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # Get to organized_project root
memoryos_path = os.path.join(project_root, "memoryos-pypi")
sys.path.insert(0, memoryos_path)

# Add the memoryos modules in our organized structure - use absolute path
memoryos_modules_path = os.path.join(project_root, "src", "memoryos_modules")
sys.path.append(memoryos_modules_path)

# Debug: Print paths for troubleshooting
logger.info(f"Project root: {project_root}")
logger.info(f"MemoryOS path added: {memoryos_path}")
logger.info(f"MemoryOS modules path added: {memoryos_modules_path}")
logger.info(f"Current sys.path: {sys.path}")

# 导入memoryos和文档处理模块
try:
    from memoryos import Memoryos
    from memoryos_knowledge_integrator import FinancialDocumentProcessor
    from memoryos_kg_integration import MemoryOSWithKG  # 导入知识图谱集成类
    RAG_AVAILABLE = True
    st.success("memoryos和知识图谱组件加载成功")
except ImportError as e:
    st.error(f"❌ memoryos和知识图谱组件导入失败: {e}")
    logger.error(f"Import error details: {e}")
    RAG_AVAILABLE = False
    # 尝试另一种方式导入 - 直接从项目结构中导入
    try:
        # 添加 src/memoryos_modules 到路径并导入
        import sys
        import os
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        memoryos_modules_path = os.path.join(project_root, "src", "memoryos_modules")
        if memoryos_modules_path not in sys.path:
            sys.path.insert(0, memoryos_modules_path)
        
        # 尝试导入 memoryos 模块（如果存在于memoryos-pypi目录）
        memoryos_pypi_path = os.path.join(project_root, "memoryos-pypi")
        if memoryos_pypi_path not in sys.path:
            sys.path.insert(0, memoryos_pypi_path)
        
        from memoryos import Memoryos
        from memoryos_knowledge_integrator import FinancialDocumentProcessor
        from memoryos_kg_integration import MemoryOSWithKG
        RAG_AVAILABLE = True
        st.success("memoryos和知识图谱组件重新加载成功")
    except ImportError as e2:
        st.error(f"❌ 备用导入方式也失败: {e2}")
        logger.error(f"备用导入失败: {e2}")
        RAG_AVAILABLE = False

# 侧边栏
with st.sidebar:
    st.header("⚙️ 系统设置")

    # 模型选择
    model_option = st.selectbox(
        "选择模型",
        ["qwen-max", "qwen-plus", "qwen-turbo"],
        index=0
    )

    # 参数设置
    temperature = st.slider("Temperature", 0.0, 1.0, 0.1)
    max_tokens = st.slider("Max Tokens", 100, 2000, 1000)
    top_k = st.slider("Top K 检索", 1, 10, 3)
    chunk_size = st.slider("文本块大小", 100, 1000, 512)

    # 知识图谱相关设置
    st.divider()
    st.header("🧠 知识图谱设置")
    kg_integration = st.checkbox("启用知识图谱增强", value=True, help="是否启用知识图谱增强功能")
    kg_top_k_entities = st.slider("知识图谱实体检索数", 1, 10, 3)

    st.divider()

    # 对话历史管理
    st.header("💬 对话管理")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🗑️ 清除对话历史", use_container_width=True):
            st.session_state.conversation_history = []
            st.success("对话历史已清除")
    
    with col2:
        if st.button("🆕 新开对话", use_container_width=True):
            st.session_state.conversation_history = []
            st.session_state.current_question = ""
            st.rerun()

    # 暂停回答按钮
    st.divider()
    if st.button("⏸️ 暂停回答", use_container_width=True):
        st.session_state.pause_requested = True
        st.success("已请求暂停回答")
        
    # 重置暂停状态
    if st.session_state.get('pause_requested', False):
        if st.button("▶️ 继续回答", use_container_width=True):
            st.session_state.pause_requested = False
            st.success("继续回答")

    # 在侧边栏保留一个轻量级的历史记录显示
    if st.checkbox("📜 查看历史对话"):
        st.subheader("历史对话")
        # 显示最近3条对话的标题（从新到旧）
        for i, msg in enumerate(reversed(st.session_state.conversation_history[-3:])):  # 只在侧边栏显示最近3条
            role = "👤 您" if msg["role"] == "user" else "🤖 助手"
            content_preview = msg["content"][:50] + "..." if len(msg["content"]) > 50 else msg["content"]
            st.caption(f"{role}: {content_preview}")

    st.divider()

    # 知识库设置
    st.header("📚 知识库设置")
    # 使用绝对路径
    default_knowledge_dir = r"D:\E盘迁移文件\1贸大\比赛\研究生金融科技\organized_project\数据\知识库"

    knowledge_dir = st.text_input(
        "知识库路径",
        default_knowledge_dir,
        help="包含文档的知识库目录路径"
    )
    
    # 文件上传区域 - 拖拽上传功能
    st.subheader("📁 文件上传")
    uploaded_files = st.file_uploader(
        "拖拽或点击上传文件",
        type=['txt', 'pdf', 'docx', 'xlsx', 'md'],
        accept_multiple_files=True,
        help="支持的文件格式: .txt, .pdf, .docx, .xlsx, .md"
    )
    
    if uploaded_files:
        st.info(f"已选择 {len(uploaded_files)} 个文件，正在上传...")
        with st.spinner("正在上传文件并保存到知识库..."):
            uploaded_count = 0
            for uploaded_file in uploaded_files:
                try:
                    # 确保知识库目录存在
                    os.makedirs(knowledge_dir, exist_ok=True)
                    
                    # 保存上传的文件到知识库目录
                    file_path = os.path.join(knowledge_dir, uploaded_file.name)
                    
                    # 检查文件是否已存在，如果是则创建新名称
                    counter = 1
                    original_file_path = file_path
                    while os.path.exists(file_path):
                        name, ext = os.path.splitext(original_file_path)
                        file_path = f"{name}_重复{counter}{ext}"
                        counter += 1
                    
                    # 写入上传的文件
                    with open(file_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    
                    st.success(f"文件已上传: {os.path.basename(file_path)}")
                    uploaded_count += 1
                except Exception as e:
                    st.error(f"❌ 上传文件失败 {uploaded_file.name}: {str(e)}")
        
        if uploaded_count > 0:
            st.success(f"成功上传 {uploaded_count} 个文件到知识库！")
            st.info("操作提示: 请点击'更新向量库（知识库有更新时）'按钮，以使新上传的文件生效。")
        else:
            st.warning("所有文件上传失败，请检查文件格式和权限。")
    
    # 显示知识库中的文件 - 添加路径验证
    st.info(f"当前知识库路径: {knowledge_dir}")
    if os.path.exists(knowledge_dir):
        st.success(f"知识库目录存在: {knowledge_dir}")
        try:
            files = []
            for root, dirs, filenames in os.walk(knowledge_dir):
                for filename in filenames:
                    if filename.lower().endswith(('.txt', '.pdf', '.docx', '.xlsx', '.md')):
                        filepath = os.path.join(root, filename)
                        files.append(filepath)

            if files:
                st.subheader("📁 知识库文件")
                st.info(f"找到 {len(files)} 个文档")
                if st.checkbox("显示文件列表"):
                    for file in files[:10]:  # 只显示前10个文件
                        st.write(f"- {os.path.basename(file)}")
                    if len(files) > 10:
                        st.write(f"... 还有 {len(files) - 10} 个文件")
            else:
                st.warning("知识库目录中没有找到支持的文档格式")
                # List all files to help debug
                all_files = []
                for root, dirs, filenames in os.walk(knowledge_dir):
                    for filename in filenames:
                        all_files.append(os.path.join(root, filename))
                if all_files:
                    st.info(f"目录中包含 {len(all_files)} 个文件 (包括不支持的格式):")
                    for file in all_files[:10]:
                        st.write(f"- {os.path.basename(file)}")
                    if len(all_files) > 10:
                        st.write(f"... 还有 {len(all_files) - 10} 个文件")
        except Exception as e:
            st.error(f"读取知识库文件列表失败: {e}")
    else:
        st.error(f"❌ 知识库目录不存在: {knowledge_dir}")
        st.info("点击'初始化系统'将创建该目录")

    # 初始化和更新功能
    index_file = "custom_rag_index.faiss"
    chunks_file = "custom_rag_chunks.pkl"
    cache_info_file = "custom_rag_cache_info.pkl"

    def get_knowledge_dir_hash(directory_path):
        """计算知识库目录内容的哈希值"""
        import hashlib
        from pathlib import Path
        hash_md5 = hashlib.md5()
        for root, dirs, files in os.walk(directory_path):
            for file in sorted(files):
                if file.lower().endswith(('.txt', '.pdf', '.docx', '.xlsx', '.md')):
                    filepath = os.path.join(root, file)
                    # 更新哈希值（包含文件路径和修改时间）
                    hash_md5.update(filepath.encode('utf-8'))
                    hash_md5.update(str(Path(filepath).stat().st_mtime).encode('utf-8'))
        return hash_md5.hexdigest()

    dir_hash = get_knowledge_dir_hash(knowledge_dir) if os.path.exists(knowledge_dir) else None
    cache_exists = os.path.exists(index_file) and os.path.exists(chunks_file) and os.path.exists(cache_info_file)

    # 尝试自动加载缓存（应用启动时自动执行）
    if cache_exists and dir_hash and not st.session_state.get('system_initialized', False):
        try:
            with open(cache_info_file, 'rb') as f:
                cache_info = pickle.load(f)

            if cache_info.get('dir_hash') == dir_hash and cache_info.get('knowledge_dir') == knowledge_dir:
                # 使用缓存的索引和块
                st.info("发现缓存的向量索引，正在自动加载...")
                import faiss
                faiss_index = faiss.read_index(index_file)
                with open(chunks_file, 'rb') as f:
                    all_chunks = pickle.load(f)

                st.session_state.chunks = all_chunks
                st.session_state.faiss_index = faiss_index

                # 加载知识图谱缓存（如果存在）
                if kg_integration:
                    kg_path = "./custom_rag_kg.json"
                    if os.path.exists(kg_path):
                        try:
                            # 重新初始化知识图谱处理器
                            memoryos_kg = MemoryOSWithKG(
                                user_id="finance_user",
                                api_key=DASHSCOPE_API_KEY,
                                kg_path=kg_path
                            )
                            st.session_state.kg_processor = memoryos_kg
                            st.info(f"知识图谱已从缓存加载，包含 {len(memoryos_kg.kg_processor.storage.graph['entities'])} 个实体")
                        except Exception as kg_error:
                            st.warning(f"知识图谱缓存加载失败: {kg_error}")
                            st.session_state.kg_processor = None
                    else:
                        st.session_state.kg_processor = None

                st.success("系统已自动从缓存初始化！")
                st.session_state.system_initialized = True
                st.session_state.memoryos_instance = Memoryos(
                    user_id="finance_user",
                    openai_api_key=DASHSCOPE_API_KEY,
                    data_storage_path="./rag_memoryos_data",
                    llm_model=model_option,
                    embedding_model_name="all-MiniLM-L6-v2"
                )
            else:
                st.info("知识库内容已更新，需要重新初始化")
                
        except Exception as cache_error:
            st.info(f"自动加载缓存失败: {cache_error}，请手动初始化")

    # 创建按钮行
    col1, col2 = st.columns(2)
    
    # 初始化系统按钮 - 首次使用或重新初始化
    with col1:
        if st.button("🔄 初始化系统（首次使用）", use_container_width=True):
            with st.spinner("正在初始化系统（含知识图谱）..."):
                try:
                    # 检查知识库目录
                    if not os.path.exists(knowledge_dir):
                        st.warning(f"知识库目录不存在: {knowledge_dir}")
                        st.info("将创建空的知识库")
                        os.makedirs(knowledge_dir, exist_ok=True)

                    # 执行完整的初始化流程
                    st.info("正在加载嵌入模型...")
                    from sentence_transformers import SentenceTransformer
                    import torch
                    import tempfile
                    import os
                    # 尝试从本地缓存加载模型，如果不存在则从网络下载
                    local_model_path = "./models/all-MiniLM-L6-v2"
                    if os.path.exists(local_model_path):
                        st.info("从本地缓存加载嵌入模型...")
                        embedding_model = SentenceTransformer(local_model_path)
                    else:
                        st.info("正在从网络下载嵌入模型...")
                        try:
                            # 检查是否有可用的GPU
                            device = "cuda" if torch.cuda.is_available() else "cpu"
                            embedding_model = SentenceTransformer('all-MiniLM-L6-v2', device=device)
                            # 保存到本地缓存以供下次使用
                            st.info("正在保存模型到本地缓存...")
                            embedding_model.save(local_model_path)
                            st.success("模型已保存到本地缓存")
                        except Exception as e:
                            st.error(f"无法从网络下载模型: {e}")
                            st.info("请检查网络连接或手动下载模型到 ./models/all-MiniLM-L6-v2 目录")
                            raise e

                    # 文档处理器
                    doc_processor = FinancialDocumentProcessor()

                    # 按优先级顺序处理文档：苏州银行材料 > 银行会计 > 规则与制度 > 其他会计
                    priority_dirs = ["苏州银行材料", "银行会计", "规则与制度", "其他会计"]

                    # 首先收集各目录下的文件
                    categorized_files = {}
                    for priority_dir in priority_dirs:
                        dir_path = os.path.join(knowledge_dir, priority_dir)
                        if os.path.exists(dir_path):
                            categorized_files[priority_dir] = []
                            for root, dirs, files in os.walk(dir_path):
                                for file in files:
                                    # 跳过临时文件和隐藏文件
                                    if file.startswith('~$'):
                                        continue
                                    file_path = os.path.join(root, file)
                                    extension = Path(file_path).suffix.lower()

                                    if extension in doc_processor.supported_extensions:
                                        categorized_files[priority_dir].append(file_path)

                    # 按优先级顺序处理文件
                    # 处理知识库中的所有文档
                    st.info("正在处理知识库文档...")
                    all_chunks = []
                    all_documents = []  # 用于知识图谱构建
                    for priority_dir in priority_dirs:
                        if priority_dir in categorized_files:
                            for file_path in categorized_files[priority_dir]:
                                try:
                                    # 读取文档
                                    text_parts = doc_processor.read_document(file_path)
                                    full_text = ' '.join([part for part in text_parts if part.strip()])

                                    # 添加到知识图谱的文档列表
                                    if full_text.strip():
                                        all_documents.append(full_text)

                                    # 改进的文本分块策略 - 更智能的语义分块
                                    # 按段落、句子层次进行分块，保持上下文连贯性
                                    import re
                                    
                                    # 按段落处理，保持段落完整性
                                    chunks_from_file = []
                                    for para in text_parts:
                                        if not para.strip():
                                            continue
                                            
                                        # 如果段落长度小于chunk_size，直接作为一个块
                                        if len(para.strip()) <= chunk_size:
                                            chunks_from_file.append({
                                                'id': f"{Path(file_path).stem}_chunk_{len(all_chunks) + len(chunks_from_file)}",
                                                'content': para.strip(),
                                                'source_file': file_path,
                                                'source_type': extension,
                                                'priority': priority_dirs.index(priority_dir)  # 添加优先级标记
                                            })
                                            continue
                                        
                                        # 否则按句子分割并重组
                                        para_sentences = re.split(r'(?<=[。！？\.\?!])\s*', para)
                                        para_sentences = [s.strip() for s in para_sentences if s.strip()]
                                        
                                        if len(para_sentences) == 1 and len(para_sentences[0]) > chunk_size:
                                            # 如果单个句子太长，按字符进行分块
                                            long_sentence = para_sentences[0]
                                            start = 0
                                            while start < len(long_sentence):
                                                end = min(start + chunk_size, len(long_sentence))
                                                # 尝试在词边界处断开（如果可能）
                                                if end < len(long_sentence):
                                                    # 尝试找到一个合适的位置断开
                                                    for break_point in range(end, start, -1):
                                                        if long_sentence[break_point] in [' ', '，', '、', ',', ';', ':', '；', '：', ')', '）', ']', '】', '》']:
                                                            end = break_point
                                                            break
                                                
                                                chunk_text = long_sentence[start:end].strip()
                                                if chunk_text:
                                                    chunks_from_file.append({
                                                        'id': f"{Path(file_path).stem}_chunk_{len(all_chunks) + len(chunks_from_file)}",
                                                        'content': chunk_text,
                                                        'source_file': file_path,
                                                        'source_type': extension,
                                                        'priority': priority_dirs.index(priority_dir)  # 添加优先级标记
                                                    })
                                                start = end
                                                if start < len(long_sentence) and end < start + chunk_size:
                                                    start = end - 20  # 保留一些重叠以维持上下文
                                                    
                                        else:
                                            # 按句子合并成合适的块
                                            current_chunk = ""
                                            for sent in para_sentences:
                                                # 如果当前块加上新句子不超过大小限制
                                                if len(current_chunk + " " + sent) <= chunk_size:
                                                    if current_chunk:
                                                        current_chunk += " " + sent
                                                    else:
                                                        current_chunk = sent
                                                else:
                                                    # 如果当前句子本身就不超过限制，先保存当前块，然后单独处理句子
                                                    if current_chunk.strip():
                                                        chunks_from_file.append({
                                                            'id': f"{Path(file_path).stem}_chunk_{len(all_chunks) + len(chunks_from_file)}",
                                                            'content': current_chunk.strip(),
                                                            'source_file': file_path,
                                                            'source_type': extension,
                                                            'priority': priority_dirs.index(priority_dir)  # 添加优先级标记
                                                        })
                                                    current_chunk = sent
                                            
                                            # 添加最后一个块
                                            if current_chunk.strip():
                                                chunks_from_file.append({
                                                    'id': f"{Path(file_path).stem}_chunk_{len(all_chunks) + len(chunks_from_file)}",
                                                    'content': current_chunk.strip(),
                                                    'source_file': file_path,
                                                    'source_type': extension,
                                                    'priority': priority_dirs.index(priority_dir)  # 添加优先级标记
                                                })

                                    # 添加到总块列表
                                    all_chunks.extend(chunks_from_file)

                                    st.info(f"处理文件: {file_path}, 生成 {len([c for c in all_chunks if c['source_file'] == file_path])} 个块")

                                except Exception as e:
                                    logger.error(f"处理文件失败 {file_path}: {e}")
                                    continue

                    st.success(f"文档处理完成，共生成 {len(all_chunks)} 个文本块")

                    # 既然嵌入模型已加载，继续处理文档并构建索引
                    st.info("正在处理知识库文档并构建向量索引...")
                    import hashlib
                    from pathlib import Path
                    import faiss
                    import pickle

                    def get_knowledge_dir_hash(directory_path):
                        """计算知识库目录内容的哈希值"""
                        hash_md5 = hashlib.md5()
                        for root, dirs, files in os.walk(directory_path):
                            for file in sorted(files):
                                if file.lower().endswith(('.txt', '.pdf', '.docx', '.xlsx', '.md')):
                                    filepath = os.path.join(root, file)
                                    # 更新哈希值（包含文件路径和修改时间）
                                    hash_md5.update(filepath.encode('utf-8'))
                                    hash_md5.update(str(Path(filepath).stat().st_mtime).encode('utf-8'))
                        return hash_md5.hexdigest()

                    dir_hash = get_knowledge_dir_hash(knowledge_dir) if os.path.exists(knowledge_dir) else None

                    if all_chunks:
                        # 生成向量嵌入
                        st.info("正在生成向量嵌入...")
                        chunk_texts = [chunk['content'] for chunk in all_chunks]
                        embeddings = embedding_model.encode(chunk_texts, convert_to_numpy=True)

                        # 创建FAISS索引
                        st.info("正在构建向量索引...")
                        dimension = embeddings.shape[1]
                        faiss_index = faiss.IndexFlatL2(dimension)
                        faiss_index.add(embeddings.astype('float32'))

                        # 保存索引和chunks
                        faiss.write_index(faiss_index, index_file)
                        with open(chunks_file, "wb") as f:
                            pickle.dump(all_chunks, f)

                        # 保存缓存信息
                        with open(cache_info_file, 'wb') as f:
                            pickle.dump({
                                'dir_hash': dir_hash,
                                'knowledge_dir': knowledge_dir,
                                'timestamp': time.time()
                            }, f)

                        st.session_state.chunks = all_chunks
                        st.session_state.faiss_index = faiss_index

                        st.info(f"向量索引构建完成，包含 {len(all_chunks)} 个文档块")
                    else:
                        st.info("知识库为空，跳过索引构建")

                    # 初始化memoryos实例
                    st.info("正在初始化memoryos实例...")
                    memoryos_instance = Memoryos(
                        user_id="finance_user",
                        openai_api_key=DASHSCOPE_API_KEY,
                        data_storage_path="./rag_memoryos_data",
                        llm_model=model_option,
                        embedding_model_name="all-MiniLM-L6-v2"
                    )

                    # 初始化知识图谱处理器
                    if kg_integration and all_documents:
                        st.info("正在构建知识图谱...")
                        try:
                            # 使用MemoryOSWithKG来处理知识图谱
                            memoryos_kg = MemoryOSWithKG(
                                user_id="finance_user",
                                api_key=DASHSCOPE_API_KEY,
                                kg_path="./custom_rag_kg.json"
                            )

                            # 将所有文档添加到知识图谱
                            for doc in all_documents:
                                memoryos_kg.add_document_to_kg(doc)

                            st.session_state.kg_processor = memoryos_kg
                            st.info(f"知识图谱构建完成，包含 {len(memoryos_kg.kg_processor.storage.graph['entities'])} 个实体")
                        except Exception as e:
                            st.warning(f"知识图谱初始化失败: {e}")
                            st.session_state.kg_processor = None
                    else:
                        st.session_state.kg_processor = None
                        st.info("知识图谱功能已跳过")

                    # 保存到session state
                    st.session_state.system_initialized = True
                    st.session_state.memoryos_instance = memoryos_instance

                    st.success("系统初始化完成（含知识图谱）！")

                except Exception as e:
                    st.error(f"系统初始化失败: {str(e)}")
                    logger.error(f"系统初始化失败: {e}")
                    st.session_state.system_initialized = False
    
    # 更新向量库按钮 - 重新处理知识库但保留现有配置
    with col2:
        if st.button("🔄 更新向量库（知识库有更新时）", use_container_width=True):
            with st.spinner("正在更新向量库（含知识图谱）..."):
                try:
                    # 检查知识库目录
                    if not os.path.exists(knowledge_dir):
                        st.error(f"知识库目录不存在: {knowledge_dir}")
                        st.stop()

                    # 执行完整的更新流程
                    st.info("正在加载嵌入模型...")
                    from sentence_transformers import SentenceTransformer
                    import torch
                    import tempfile
                    import os
                    # 尝试从本地缓存加载模型，如果不存在则从网络下载
                    local_model_path = "./models/all-MiniLM-L6-v2"
                    if os.path.exists(local_model_path):
                        st.info("从本地缓存加载嵌入模型...")
                        embedding_model = SentenceTransformer(local_model_path)
                    else:
                        st.info("正在从网络下载嵌入模型...")
                        try:
                            # 检查是否有可用的GPU
                            device = "cuda" if torch.cuda.is_available() else "cpu"
                            embedding_model = SentenceTransformer('all-MiniLM-L6-v2', device=device)
                            # 保存到本地缓存以供下次使用
                            st.info("正在保存模型到本地缓存...")
                            embedding_model.save(local_model_path)
                            st.success("模型已保存到本地缓存")
                        except Exception as e:
                            st.error(f"无法从网络下载模型: {e}")
                            st.info("请检查网络连接或手动下载模型到 ./models/all-MiniLM-L6-v2 目录")
                            raise e

                    # 文档处理器
                    doc_processor = FinancialDocumentProcessor()

                    # 按优先级顺序处理文档：苏州银行材料 > 银行会计 > 规则与制度 > 其他会计
                    priority_dirs = ["苏州银行材料", "银行会计", "规则与制度", "其他会计"]

                    # 首先收集各目录下的文件
                    categorized_files = {}
                    for priority_dir in priority_dirs:
                        dir_path = os.path.join(knowledge_dir, priority_dir)
                        if os.path.exists(dir_path):
                            categorized_files[priority_dir] = []
                            for root, dirs, files in os.walk(dir_path):
                                for file in files:
                                    # 跳过临时文件和隐藏文件
                                    if file.startswith('~$'):
                                        continue
                                    file_path = os.path.join(root, file)
                                    extension = Path(file_path).suffix.lower()

                                    if extension in doc_processor.supported_extensions:
                                        categorized_files[priority_dir].append(file_path)

                    # 按优先级顺序处理文件
                    # 处理知识库中的所有文档
                    st.info("正在处理知识库文档...")
                    all_chunks = []
                    all_documents = []  # 用于知识图谱构建
                    for priority_dir in priority_dirs:
                        if priority_dir in categorized_files:
                            for file_path in categorized_files[priority_dir]:
                                try:
                                    # 读取文档
                                    text_parts = doc_processor.read_document(file_path)
                                    full_text = ' '.join([part for part in text_parts if part.strip()])

                                    # 添加到知识图谱的文档列表
                                    if full_text.strip():
                                        all_documents.append(full_text)

                                    # 改进的文本分块策略 - 更智能的语义分块
                                    # 按段落、句子层次进行分块，保持上下文连贯性
                                    import re
                                    
                                    # 按段落处理，保持段落完整性
                                    chunks_from_file = []
                                    for para in text_parts:
                                        if not para.strip():
                                            continue
                                            
                                        # 如果段落长度小于chunk_size，直接作为一个块
                                        if len(para.strip()) <= chunk_size:
                                            chunks_from_file.append({
                                                'id': f"{Path(file_path).stem}_chunk_{len(all_chunks) + len(chunks_from_file)}",
                                                'content': para.strip(),
                                                'source_file': file_path,
                                                'source_type': extension,
                                                'priority': priority_dirs.index(priority_dir)  # 添加优先级标记
                                            })
                                            continue
                                        
                                        # 否则按句子分割并重组
                                        para_sentences = re.split(r'(?<=[。！？\.\?!])\s*', para)
                                        para_sentences = [s.strip() for s in para_sentences if s.strip()]
                                        
                                        if len(para_sentences) == 1 and len(para_sentences[0]) > chunk_size:
                                            # 如果单个句子太长，按字符进行分块
                                            long_sentence = para_sentences[0]
                                            start = 0
                                            while start < len(long_sentence):
                                                end = min(start + chunk_size, len(long_sentence))
                                                # 尝试在词边界处断开（如果可能）
                                                if end < len(long_sentence):
                                                    # 尝试找到一个合适的位置断开
                                                    for break_point in range(end, start, -1):
                                                        if long_sentence[break_point] in [' ', '，', '、', ',', ';', ':', '；', '：', ')', '）', ']', '】', '》']:
                                                            end = break_point
                                                            break
                                                
                                                chunk_text = long_sentence[start:end].strip()
                                                if chunk_text:
                                                    chunks_from_file.append({
                                                        'id': f"{Path(file_path).stem}_chunk_{len(all_chunks) + len(chunks_from_file)}",
                                                        'content': chunk_text,
                                                        'source_file': file_path,
                                                        'source_type': extension,
                                                        'priority': priority_dirs.index(priority_dir)  # 添加优先级标记
                                                    })
                                                start = end
                                                if start < len(long_sentence) and end < start + chunk_size:
                                                    start = end - 20  # 保留一些重叠以维持上下文
                                                    
                                        else:
                                            # 按句子合并成合适的块
                                            current_chunk = ""
                                            for sent in para_sentences:
                                                # 如果当前块加上新句子不超过大小限制
                                                if len(current_chunk + " " + sent) <= chunk_size:
                                                    if current_chunk:
                                                        current_chunk += " " + sent
                                                    else:
                                                        current_chunk = sent
                                                else:
                                                    # 如果当前句子本身就不超过限制，先保存当前块，然后单独处理句子
                                                    if current_chunk.strip():
                                                        chunks_from_file.append({
                                                            'id': f"{Path(file_path).stem}_chunk_{len(all_chunks) + len(chunks_from_file)}",
                                                            'content': current_chunk.strip(),
                                                            'source_file': file_path,
                                                            'source_type': extension,
                                                            'priority': priority_dirs.index(priority_dir)  # 添加优先级标记
                                                        })
                                                    current_chunk = sent
                                            
                                            # 添加最后一个块
                                            if current_chunk.strip():
                                                chunks_from_file.append({
                                                    'id': f"{Path(file_path).stem}_chunk_{len(all_chunks) + len(chunks_from_file)}",
                                                    'content': current_chunk.strip(),
                                                    'source_file': file_path,
                                                    'source_type': extension,
                                                    'priority': priority_dirs.index(priority_dir)  # 添加优先级标记
                                                })

                                    # 添加到总块列表
                                    all_chunks.extend(chunks_from_file)

                                    st.info(f"处理文件: {file_path}, 生成 {len([c for c in all_chunks if c['source_file'] == file_path])} 个块")

                                except Exception as e:
                                    logger.error(f"处理文件失败 {file_path}: {e}")
                                    continue

                    st.success(f"文档处理完成，共生成 {len(all_chunks)} 个文本块")

                    # 既然嵌入模型已加载，继续处理文档并构建索引（重新构建）
                    st.info("正在更新向量索引...")
                    import hashlib
                    from pathlib import Path
                    import faiss
                    import pickle

                    def get_knowledge_dir_hash(directory_path):
                        """计算知识库目录内容的哈希值"""
                        hash_md5 = hashlib.md5()
                        for root, dirs, files in os.walk(directory_path):
                            for file in sorted(files):
                                if file.lower().endswith(('.txt', '.pdf', '.docx', '.xlsx', '.md')):
                                    filepath = os.path.join(root, file)
                                    # 更新哈希值（包含文件路径和修改时间）
                                    hash_md5.update(filepath.encode('utf-8'))
                                    hash_md5.update(str(Path(filepath).stat().st_mtime).encode('utf-8'))
                        return hash_md5.hexdigest()

                    dir_hash = get_knowledge_dir_hash(knowledge_dir) if os.path.exists(knowledge_dir) else None

                    if all_chunks:
                        # 生成向量嵌入
                        st.info("正在生成向量嵌入...")
                        chunk_texts = [chunk['content'] for chunk in all_chunks]
                        embeddings = embedding_model.encode(chunk_texts, convert_to_numpy=True)

                        # 创建FAISS索引
                        st.info("正在构建向量索引...")
                        dimension = embeddings.shape[1]
                        faiss_index = faiss.IndexFlatL2(dimension)
                        faiss_index.add(embeddings.astype('float32'))

                        # 保存索引和chunks
                        faiss.write_index(faiss_index, index_file)
                        with open(chunks_file, "wb") as f:
                            pickle.dump(all_chunks, f)

                        # 保存缓存信息
                        with open(cache_info_file, 'wb') as f:
                            pickle.dump({
                                'dir_hash': dir_hash,
                                'knowledge_dir': knowledge_dir,
                                'timestamp': time.time()
                            }, f)

                        st.session_state.chunks = all_chunks
                        st.session_state.faiss_index = faiss_index

                        st.info(f"向量索引更新完成，包含 {len(all_chunks)} 个文档块")
                    else:
                        st.info("知识库为空，跳过索引构建")

                    # 重新初始化知识图谱（因为文档已更新）
                    if kg_integration and all_documents:
                        st.info("正在更新知识图谱...")
                        try:
                            # 删除旧的知识图谱文件，重新构建
                            import os
                            kg_path = "./custom_rag_kg.json"
                            if os.path.exists(kg_path):
                                os.remove(kg_path)  # 删除旧的KG文件
                            
                            # 重新初始化知识图谱处理器
                            memoryos_kg = MemoryOSWithKG(
                                user_id="finance_user",
                                api_key=DASHSCOPE_API_KEY,
                                kg_path=kg_path
                            )

                            # 将所有文档添加到知识图谱
                            for doc in all_documents:
                                memoryos_kg.add_document_to_kg(doc)

                            st.session_state.kg_processor = memoryos_kg
                            st.info(f"知识图谱更新完成，包含 {len(memoryos_kg.kg_processor.storage.graph['entities'])} 个实体")
                        except Exception as e:
                            st.warning(f"知识图谱更新失败: {e}")
                            st.session_state.kg_processor = None
                    else:
                        st.session_state.kg_processor = None
                        st.info("知识图谱功能已跳过")

                    # 保持现有memoryos实例，但更新状态
                    if hasattr(st.session_state, 'memoryos_instance') and st.session_state.memoryos_instance:
                        # 如果已经存在实例，使用现有的
                        st.session_state.memoryos_instance = st.session_state.memoryos_instance
                    else:
                        # 否则创建新的实例
                        st.session_state.memoryos_instance = Memoryos(
                            user_id="finance_user",
                            openai_api_key=DASHSCOPE_API_KEY,
                            data_storage_path="./rag_memoryos_data",
                            llm_model=model_option,
                            embedding_model_name="all-MiniLM-L6-v2"
                        )

                    # 更新系统初始化状态
                    st.session_state.system_initialized = True

                    st.success("向量库更新完成（含知识图谱）！")

                except Exception as e:
                    st.error(f"向量库更新失败: {str(e)}")
                    logger.error(f"向量库更新失败: {e}")
                    st.session_state.system_initialized = False

# 主界面
st.markdown("### 💬 智能问答系统（含知识图谱增强）")

# 创建一个布局来更好地组织界面
main_col1, main_col2 = st.columns([4, 1])

with main_col1:
    # 问题输入框
    question = st.text_area(
        "您的问题",
        placeholder="请输入您想查询的金融相关问题，例如：银行账务处理的基本原则是什么？",
        height=150,
        key="question_input"
    )

    # 示例问题区域
    with st.expander("需要帮助？点击查看示例问题", expanded=False):
        example_questions = [
            "银行账务处理的基本原则是什么？",
            "资产负债表的主要组成部分有哪些？",
            "如何进行银行风险管理？",
            "财务报表审计的流程是怎样的？",
            "什么是资本充足率，如何计算？"
        ]
        
        cols = st.columns(2)  # 创建两列布局
        for i, example in enumerate(example_questions):
            col_idx = i % 2
            if cols[col_idx].button(f"💬 {example}", key=f"example_{i}", use_container_width=True):
                st.session_state.current_question = example
                st.rerun()

with main_col2:
    st.markdown("### ⚡ 操作面板")
    
    # 操作按钮
    if st.button("🚀 提交问题", type="primary", use_container_width=True):
        if question.strip():
            st.session_state.current_question = question
            st.rerun()
        else:
            st.warning("请输入问题")

    if st.button("🗑️ 清空输入", use_container_width=True):
        st.session_state.question_input = ""
        question = ""
        st.rerun()

    st.divider()
    
    # 系统状态
    st.markdown("### 📊 系统状态")
    status_col1, status_col2 = st.columns(2)
    
    with status_col1:
        if st.session_state.system_initialized:
            st.success("系统已初始化")
        else:
            st.error("❌ 系统未初始化")
    
    with status_col2:
        if st.session_state.kg_processor:
            st.info("🧠 KG: 启用")
        else:
            st.info("📚 KG: 未启用")
    
    st.markdown(f"**模型**: {model_option}")
    st.markdown(f"**知识库块数**: {len(st.session_state.chunks) if hasattr(st.session_state, 'chunks') else 0}")
    st.markdown(f"**对话历史数**: {len(st.session_state.conversation_history)}")
    
    if not st.session_state.system_initialized:
        st.warning("请先初始化系统")
        if st.button("🔄 立即初始化", use_container_width=True):
            st.rerun()

# 显示完整的对话历史记录
if st.session_state.conversation_history:
    st.markdown("### 💬 对话历史")
    # 显示完整的对话历史
    for i, msg in enumerate(reversed(st.session_state.conversation_history)):
        role = msg["role"]
        content = msg["content"]
        
        if role == "user":
            st.markdown(f"<div style='background-color: #4a90e2; color: white; padding: 12px; border-radius: 8px; margin: 10px 0; border-left: 5px solid #357abd;'>"
                       f"<strong>👤 您:</strong> {content}</div>", unsafe_allow_html=True)
        else:
            st.markdown(f"<div class='math-content' style='background-color: #5cb85c; color: white; padding: 12px; border-radius: 8px; margin: 10px 0; border-left: 5px solid #449d44;'>"
                       f"<strong>🤖 助手:</strong> {content}</div>", unsafe_allow_html=True)

# 处理当前问题和显示回答
if "current_question" in st.session_state and st.session_state.current_question:
    # 将当前问题添加到对话历史
    st.session_state.conversation_history.append({
        "role": "user",
        "content": st.session_state.current_question
    })

    with st.spinner("正在思考（含知识图谱增强）..."):
        try:

            if st.session_state.system_initialized:
                # 使用自主构建的RAG系统进行检索
                response_text = ""

                # 1. 向量化查询
                import torch
                import os
                # 尝试从本地缓存加载模型，如果不存在则从网络下载
                local_model_path = "./models/all-MiniLM-L6-v2"
                if os.path.exists(local_model_path):
                    model = SentenceTransformer(local_model_path)
                else:
                    # 检查是否有可用的GPU
                    device = "cuda" if torch.cuda.is_available() else "cpu"
                    model = SentenceTransformer('all-MiniLM-L6-v2', device=device)
                query_embedding = model.encode([st.session_state.current_question], convert_to_numpy=True).astype('float32')

                # 初始化检索结果
                retrieved_chunks = []
                kg_context = ""  # 知识图谱上下文

                # 2. FAISS检索（传统RAG部分）
                if st.session_state.chunks and st.session_state.faiss_index:
                    distances, indices = st.session_state.faiss_index.search(query_embedding, k=min(top_k*2, len(st.session_state.chunks)))  # 检索更多候选项

                    # 获取检索到的文档块，并基于距离进行筛选（移除距离过远的项）
                    for i in range(len(indices[0])):
                        # 检查是否请求暂停
                        if st.session_state.get('pause_requested', False):
                            st.info("回答已被暂停")
                            st.stop()  # 立即停止执行
                        
                        idx = indices[0][i]
                        distance = distances[0][i]
                        
                        # 只保留相对相近的文档（可根据需要调整距离阈值）
                        if idx < len(st.session_state.chunks) and distance < 1.5:  # 距离阈值可根据实际情况调整
                            retrieved_chunks.append(st.session_state.chunks[idx]['content'])
                    
                    # 如果没有找到足够近的文档，使用最接近的几个
                    if not retrieved_chunks and len(indices[0]) > 0:
                        for i in range(min(top_k, len(indices[0]))):
                            # 检查是否请求暂停
                            if st.session_state.get('pause_requested', False):
                                st.info("回答已被暂停")
                                st.stop()  # 立即停止执行
                            
                            idx = indices[0][i]
                            if idx < len(st.session_state.chunks):
                                retrieved_chunks.append(st.session_state.chunks[idx]['content'])

                # 3. 知识图谱增强检索（如果启用）
                if st.session_state.kg_processor and kg_integration:
                    try:
                        # 查询知识图谱
                        kg_results = st.session_state.kg_processor.kg_processor.query_kg(st.session_state.current_question)

                        # 获取相似实体
                        similar_entities = st.session_state.kg_processor.kg_processor.similarity_search(
                            st.session_state.current_question,
                            top_k=kg_top_k_entities
                        )

                        # 检查是否请求暂停
                        if st.session_state.get('pause_requested', False):
                            st.info("回答已被暂停")
                            st.stop()  # 立即停止执行

                        # 构造知识图谱上下文
                        kg_parts = []

                        # 添加相关实体信息 - 安全切片处理
                        if 'related_entities' in kg_results and kg_results['related_entities']:
                            kg_parts.append("知识图谱相关概念:")
                            related_entities = kg_results['related_entities']
                            # 确保是列表类型，然后进行安全切片
                            if isinstance(related_entities, (list, tuple)):
                                entities_to_process = related_entities[:kg_top_k_entities]
                            else:
                                try:
                                    entities_to_process = list(related_entities)[:kg_top_k_entities]
                                except:
                                    entities_to_process = []
                            for rel_ent in entities_to_process:
                                # 检查是否请求暂停
                                if st.session_state.get('pause_requested', False):
                                    st.info("回答已被暂停")
                                    st.stop()  # 立即停止执行
                                
                                ent = rel_ent.get('entity', {})
                                kg_parts.append(f"- {ent.get('name', 'Unknown')} ({ent.get('type', 'Unknown')})")

                        # 添加相似实体 - 安全切片处理
                        if similar_entities:
                            kg_parts.append("知识图谱相似概念:")
                            # 确保是列表类型，然后进行安全切片
                            if isinstance(similar_entities, (list, tuple)):
                                entities_to_process = similar_entities[:kg_top_k_entities]
                            else:
                                try:
                                    entities_to_process = list(similar_entities)[:kg_top_k_entities]
                                except:
                                    entities_to_process = []
                            for sim_ent in entities_to_process:
                                # 检查是否请求暂停
                                if st.session_state.get('pause_requested', False):
                                    st.info("回答已被暂停")
                                    st.stop()  # 立即停止执行
                                
                                ent = sim_ent.get('entity', {})
                                kg_parts.append(f"- {ent.get('name', 'Unknown')} (相似度: {sim_ent.get('similarity', 0):.2f})")

                        kg_context = "\n".join(kg_parts) if kg_parts else ""

                    except Exception as e:
                        st.warning(f"知识图谱检索时出现问题: {e}")
                        kg_context = ""

                # 4. 构建综合提示词，优化结构以提高模型利用信息的效果
                context_str = "\n".join([f"文档[{i+1}]: {chunk}" for i, chunk in enumerate(retrieved_chunks)])

                # 构建增强提示，使用更清晰的结构
                conversation_history_str = "\n".join([
                    f"用户问题: {msg['content']}" if msg['role'] == 'user' else f"助手回答: {msg['content']}"
                    for msg in reversed(st.session_state.conversation_history[-3:])  # 最近3轮对话，避免过长，从新到旧排列
                ])

                enhanced_prompt = f"""
                你是一个专业的银行账务和金融知识助手。
                
                请严格基于以下来源信息来回答用户的问题：
                
                【知识库参考信息】：
                {context_str if context_str.strip() else '未检索到相关知识库信息'}
                
                【知识图谱补充信息】：
                {kg_context if kg_context.strip() else '未检索到相关知识图谱信息'}
                
                【历史对话】：
                {conversation_history_str if conversation_history_str.strip() else '无历史对话'}
                
                【当前用户问题】：
                {st.session_state.current_question}
                
                请按以下要求回答：
                1. 优先使用上述参考信息进行回答
                2. 如果参考信息不足，可基于你的通用知识补充
                3. 对引用的内容进行标注（如"根据知识库文档[1]提到..."）
                4. 保持专业、准确、有条理的回答风格
                5. 如果无法从参考信息中找到相关答案，需明确说明"根据提供的知识库信息无法找到相关内容"
                
                请给出你的回答：
                """

                # 检查是否请求暂停
                if st.session_state.get('pause_requested', False):
                    st.info("回答已被暂停")
                    st.stop()  # 立即停止执行

                # 5. 调用大模型
                messages = [
                    {
                        "role": "system",
                        "content": "你是一个专业的银行账务知识助手，能够准确回答银行账务相关的各种问题。请基于提供的知识库信息和知识图谱信息给出回答。"
                    },
                    {
                        "role": "user",
                        "content": enhanced_prompt
                    }
                ]

                try:
                    # 再次检查是否请求暂停
                    if st.session_state.get('pause_requested', False):
                        st.info("回答已被暂停")
                        st.stop()  # 立即停止执行
                    
                    response = dashscope.Generation.call(
                        model=model_option,
                        messages=messages,
                        result_format='message',
                        temperature=temperature,
                        max_tokens=max_tokens
                    )

                    # 检查是否请求暂停
                    if st.session_state.get('pause_requested', False):
                        st.info("回答已被暂停")
                        st.stop()  # 立即停止执行

                    if response.status_code == HTTPStatus.OK:
                        response_text = response.output.choices[0].message.content
                    else:
                        st.error(f"API调用失败: {response.message}")
                        response_text = "抱歉，我暂时无法回答您的问题。"
                except Exception as api_error:
                    st.error(f"API调用异常: {api_error}")
                    response_text = "抱歉，我暂时无法回答您的问题。"

                # 同时使用memoryos记录对话
                if st.session_state.memoryos_instance:
                    try:
                        # 添加到memoryos记忆系统
                        st.session_state.memoryos_instance.add_memory(
                            user_input=st.session_state.current_question,
                            agent_response=response_text
                        )
                    except Exception as memory_error:
                        st.warning(f"memoryos记录失败: {memory_error}")  # 记录警告但不影响主流程

                # 将回答添加到对话历史
                st.session_state.conversation_history.append({
                    "role": "assistant",
                    "content": response_text
                })

                # 以更美观的方式显示新回答
                st.markdown("### 📝 最新回复")
                
                # 问题卡片 - 更浅的颜色，提高深色模式可读性
                st.markdown(f"<div style='background-color: #bbdefb; color: #000; padding: 15px; border-radius: 8px; border-left: 5px solid #64b5f6;'>"
                           f"<strong>❓ 您的问题:</strong> {st.session_state.current_question}</div>", unsafe_allow_html=True)
                
                # 回答卡片 - 更浅的颜色，提高深色模式可读性，减少顶部间距
                # 包装在支持MathJax的容器中
                st.markdown(f"<div class='math-content' style='background-color: #c8e6c9; color: #000; padding: 15px; border-radius: 8px; border-left: 5px solid #81c784; margin-top: 5px;'>"
                           f"<strong>助手回答:</strong> {response_text}</div>", unsafe_allow_html=True)
                
                # 强制MathJax重新渲染
                st.markdown("<script>MathJax.typeset();</script>", unsafe_allow_html=True)
                
                # 显示处理统计（已移除）

                # 显示检索到的文档 - 改善深色模式可读性
                if retrieved_chunks:
                    with st.expander("📚 查看参考文档", expanded=False):
                        for i, chunk in enumerate(retrieved_chunks):
                            with st.container():
                                st.markdown(f"<div style='background-color: #f8f9fa; color: #333; padding: 10px; margin: 5px 0; border-radius: 5px; border-left: 3px solid #ced4da;'>"
                                           f"<strong>参考文档 {i+1}:</strong><br/>{chunk[:500]}{'...' if len(chunk) > 500 else ''}</div>", 
                                           unsafe_allow_html=True)
                
                # 显示知识图谱上下文（如果有）- 改善深色模式可读性
                if kg_context.strip():
                    with st.expander("🧠 知识图谱增强信息", expanded=False):
                        st.markdown(f"<div style='background-color: #e3f2fd; color: #333; padding: 10px; margin: 5px 0; border-radius: 5px; border-left: 3px solid #bbdefb;'>"
                                   f"{kg_context}</div>", unsafe_allow_html=True)

                # 知识图谱可视化部分
                if KG_VISUALIZATION_AVAILABLE and st.session_state.kg_processor and kg_integration:
                    try:
                        # 可视化知识图谱
                        with st.expander("📊 知识图谱可视化"):
                            # 获取图谱数据
                            kg_storage = st.session_state.kg_processor.kg_processor.storage
                            entities = kg_storage.graph['entities']
                            relations = kg_storage.graph['relations']
                            
                            if entities and relations:
                                # 创建NetworkX图
                                G = nx.Graph()
                                
                                # 添加实体节点
                                for ent_id, ent_data in entities.items():
                                    G.add_node(ent_data['name'], type=ent_data['type'], id=ent_id)
                                
                                # 添加关系边
                                for rel_id, rel_data in relations.items():
                                    subj_id = rel_data['subject']
                                    obj_id = rel_data['object']
                                    
                                    # 获取实体名称而不是ID
                                    subj_name = next((name for name, id in kg_storage.graph['entity_index'].items() if id == subj_id), subj_id)
                                    obj_name = next((name for name, id in kg_storage.graph['entity_index'].items() if id == obj_id), obj_id)
                                    
                                    if subj_name in entities and obj_name in entities:
                                        G.add_edge(subj_name, obj_name, 
                                                  predicate=rel_data['predicate'], 
                                                  weight=rel_data.get('weight', 1.0))
                                
                                if G.number_of_nodes() > 0:
                                    # 生成可视化图表
                                    pos = nx.spring_layout(G, k=1, iterations=50)
                                    
                                    # 创建Plotly图形
                                    edge_x = []
                                    edge_y = []
                                    for edge in G.edges():
                                        x0, y0 = pos[edge[0]]
                                        x1, y1 = pos[edge[1]]
                                        edge_x.extend([x0, x1, None])
                                        edge_y.extend([y0, y1, None])

                                    edge_trace = go.Scatter(x=edge_x, y=edge_y,
                                                            line=dict(width=0.5, color='#888'),
                                                            hoverinfo='none',
                                                            mode='lines')

                                    node_x = []
                                    node_y = []
                                    node_text = []
                                    node_colors = []
                                    for node in G.nodes():
                                        x, y = pos[node]
                                        node_x.append(x)
                                        node_y.append(y)
                                        node_text.append(f"{node}<br>Type: {G.nodes[node]['type']}")
                                        # 根据实体类型设置颜色
                                        node_type = G.nodes[node]['type']
                                        if node_type == 'PERSON':
                                            node_colors.append('red')
                                        elif node_type == 'ORG':
                                            node_colors.append('blue')
                                        elif node_type == 'LOCATION':
                                            node_colors.append('green')
                                        else:
                                            node_colors.append('lightblue')

                                    node_trace = go.Scatter(x=node_x, y=node_y,
                                                            mode='markers+text',
                                                            hoverinfo='text',
                                                            text=list(G.nodes()),
                                                            textposition="middle center",
                                                            hovertext=node_text,
                                                            marker=dict(size=10,
                                                                       color=node_colors,
                                                                       line=dict(width=2, color='black')))
                                    
                                    fig = go.Figure(data=[edge_trace, node_trace],
                                                         layout=go.Layout(
                                                            title='知识图谱可视化',
                                                            titlefont_size=16,
                                                            showlegend=False,
                                                            hovermode='closest',
                                                            margin=dict(b=20,l=5,r=5,t=40),
                                                            annotations=[ dict(
                                                                                text="知识图谱显示实体及其关系",
                                                                                showarrow=False,
                                                                                xref="paper", yref="paper",
                                                                                x=0.005, y=-0.002 ) ],
                                                            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                                                            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                                                            width=800,
                                                            height=600))
                                    
                                    st.plotly_chart(fig, use_container_width=True)
                                else:
                                    st.info("知识图谱中没有足够的实体和关系进行可视化")
                            else:
                                st.info("知识图谱中没有实体或关系数据可供可视化")
                    except Exception as viz_error:
                        st.warning(f"知识图谱可视化失败: {viz_error}")

            else:
                st.error("系统未初始化，请先初始化系统")

        except Exception as e:
            st.error(f"发生错误: {str(e)}")
            logger.error(f"查询过程中发生错误: {e}")


# 系统说明
st.markdown("---")
st.header("🔧 系统说明")
st.markdown("""
本系统是**基于custom RAG的增强版本**，在原有功能基础上新增了知识图谱能力：

**传统RAG功能**：
- **向量检索**: 使用FAISS进行高效向量相似度搜索
- **文档处理**: 自定义文档分块策略
- **缓存机制**: 支持向量索引缓存，避免重复计算
- **对话记忆**: 使用memoryos管理对话历史

**新增知识图谱功能**：
- **实体识别**: 从文档中自动提取关键实体
- **关系抽取**: 识别实体间的语义关系
- **图谱检索**: 基于知识图谱的语义搜索
- **知识推理**: 通过图结构进行知识推理
- **混合检索**: 结合向量检索和图谱检索的结果
- **图谱可视化**: 可视化展示实体及关系
- **缓存优化**: 支持知识图谱缓存，加快初始化速度

**工作流程**：
1. 用户提问
2. 传统RAG部分: 使用FAISS检索相关文档块
3. 知识图谱部分: 查询相关实体和关系
4. 综合信息: 将两部分结果融合构建提示词
5. 生成回答: 使用大模型生成最终答案
""")

# 底部信息
st.markdown("---")
st.caption("对外经济贸易大学 - 自主RAG系统（含知识图谱增强）© 2025")
st.caption("基于memoryos和自定义RAG技术，结合知识图谱增强")

# 确保页面所有数学公式正确渲染
st.markdown("<script>if (typeof MathJax !== 'undefined') { MathJax.typeset(); }</script>", unsafe_allow_html=True)