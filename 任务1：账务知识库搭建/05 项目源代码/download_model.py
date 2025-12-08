#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
用于预先下载嵌入模型的脚本
"""
import os
from sentence_transformers import SentenceTransformer
import torch

def download_model():
    print("开始下载 all-MiniLM-L6-v2 模型...")
    
    # 检查是否有可用的GPU
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"使用设备: {device}")
    
    try:
        # 创建模型目录
        model_dir = "./models"
        os.makedirs(model_dir, exist_ok=True)
        
        # 下载模型
        print("正在下载模型...")
        model = SentenceTransformer('all-MiniLM-L6-v2', device=device)
        
        # 保存到本地
        local_path = os.path.join(model_dir, "all-MiniLM-L6-v2")
        print(f"正在保存模型到 {local_path}...")
        model.save(local_path)
        
        print("模型下载和保存成功！")
        print(f"模型已保存到: {local_path}")
        
        return True
    except Exception as e:
        print(f"下载模型时发生错误: {e}")
        return False

if __name__ == "__main__":
    download_model()