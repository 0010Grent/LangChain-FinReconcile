# -*- coding: utf-8 -*-
"""
统一入口文件 - 自主构建的RAG系统 (基于memoryos和知识图谱)
"""

import sys
import os

# Add the src directory to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

# Import modules from organized structure
from src.rag_modules.custom_rag_with_kg import run_app
from src.kg_modules.kg_processor import KGProcessor
from src.memoryos_modules.memoryos_kg_integration import MemoryOSWithKG

def main():
    """
    Main function to run the application
    """
    print("启动自主构建的RAG系统 (基于memoryos和知识图谱)...")
    print("使用组织好的模块结构进行导入和调用")
    
    # Eventually run your Streamlit app
    # For now, we'll just show the structure
    print("\n系统模块结构:")
    print("- 知识图谱模块: src/kg_modules/")
    print("- RAG模块: src/rag_modules/")
    print("- MemoryOS模块: src/memoryos_modules/")
    print("- 工具模块: src/utils/")
    
    # Run the original Streamlit app
    import streamlit as st
    from src.rag_modules import custom_rag_with_kg
    
    # The actual app will be run from the custom_rag_with_kg module
    print("\n启动Web界面...")

if __name__ == "__main__":
    main()