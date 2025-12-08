from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
import pickle
import re
from typing import List


class WordFaissMemory:
    """简化版Word文档FAISS内存，适配memoryos"""
    
    def __init__(self, faiss_index_path="word_index.faiss", chunks_path="chunks.pkl"):
        self.faiss_index_path = faiss_index_path
        self.chunks_path = chunks_path
        self.model = None
        self.index = None
        self.chunks = []
        
        # 尝试加载模型和索引
        try:
            self.model = SentenceTransformer('all-MiniLM-L6-v2')
        except Exception as e:
            print(f"无法加载嵌入模型: {e}")
            return
        
        # 尝试加载现有的FAISS索引
        if os.path.exists(faiss_index_path) and os.path.exists(chunks_path):
            try:
                self.index = faiss.read_index(faiss_index_path)
                with open(chunks_path, 'rb') as f:
                    self.chunks = pickle.load(f)
                print(f"成功加载FAISS索引，包含 {len(self.chunks)} 个文档块")
            except Exception as e:
                print(f"加载FAISS索引失败: {e}")
    
    def search(self, query: str, top_k: int = 5) -> List[str]:
        """
        搜索相关文档
        
        Args:
            query: 查询字符串
            top_k: 返回结果数量
            
        Returns:
            相关文档列表
        """
        if not self.model or not self.index:
            return ["无法进行文档搜索，FAISS索引未就绪"]
        
        try:
            # 编码查询
            query_embedding = self.model.encode([query], convert_to_numpy=True).astype('float32')
            
            # 搜索
            distances, indices = self.index.search(query_embedding, min(top_k, len(self.chunks)))
            
            # 返回匹配的文档块
            results = []
            for i in range(len(indices[0])):
                idx = indices[0][i]
                if idx < len(self.chunks):
                    results.append(self.chunks[idx])
            
            return results
        except Exception as e:
            print(f"搜索失败: {e}")
            return []
    
    def add_texts(self, texts: List[str]):
        """
        添加文本到索引
        
        Args:
            texts: 文本列表
        """
        if not self.model:
            return False
        
        try:
            # 编码文本
            embeddings = self.model.encode(texts).astype('float32')
            
            # 如果索引不存在，创建新索引
            if self.index is None:
                dimension = embeddings.shape[1]
                self.index = faiss.IndexFlatL2(dimension)
            
            # 添加到索引
            self.index.add(embeddings)
            
            # 更新chunks
            self.chunks.extend(texts)
            
            # 保存到文件
            faiss.write_index(self.index, self.faiss_index_path)
            with open(self.chunks_path, 'wb') as f:
                pickle.dump(self.chunks, f)
            
            return True
        except Exception as e:
            print(f"添加文本失败: {e}")
            return False