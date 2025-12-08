# -*- coding: utf-8 -*-
"""
项目启动脚本 - 自主构建的RAG系统 (基于memoryos和知识图谱)
"""

import sys
import os

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

def run():
    """运行主应用程序"""
    # Import and run the main Streamlit app
    import streamlit.web.cli as stcli
    import sys
    from src.rag_modules.custom_rag_with_kg import *  # This will run the Streamlit app
    
if __name__ == "__main__":
    # Option 1: Run directly with streamlit
    import subprocess
    subprocess.run([
        "streamlit", "run", 
        os.path.join(project_root, "src", "rag_modules", "custom_rag_with_kg.py"),
        "--server.port", "8501"
    ])