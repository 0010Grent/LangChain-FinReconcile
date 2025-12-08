# -*- coding: utf-8 -*-
"""
启动脚本 - 用于运行组织好的项目
这个脚本会正确设置Python路径以确保所有模块都能被正确导入
"""

import sys
import os

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, os.path.join(project_root, "src"))

# 也可以添加 src 目录
src_dir = os.path.join(project_root, "src")
sys.path.insert(0, src_dir)

# 添加子目录到路径
kg_modules_dir = os.path.join(src_dir, "kg_modules")
memoryos_modules_dir = os.path.join(src_dir, "memoryos_modules")
rag_modules_dir = os.path.join(src_dir, "rag_modules")
utils_dir = os.path.join(src_dir, "utils")

sys.path.insert(0, kg_modules_dir)
sys.path.insert(0, memoryos_modules_dir)
sys.path.insert(0, rag_modules_dir)
sys.path.insert(0, utils_dir)

def run_app():
    """运行 Streamlit 应用"""
    import subprocess
    import os
    
    # 获取当前项目的 src/rag_modules/custom_rag_with_kg.py 文件路径
    app_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 
                           "src", "rag_modules", "custom_rag_with_kg.py")
    
    # 运行 Streamlit 应用
    subprocess.run([
        "streamlit", "run", 
        app_path,
        "--server.port", "8501"
    ])

if __name__ == "__main__":
    print("正在启动自主构建的RAG系统...")
    print(f"Python 路径已添加: {sys.path[:5]}...")  # 显示前几个路径
    run_app()