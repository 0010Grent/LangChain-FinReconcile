# -*- coding: utf-8 -*-
"""
memoryos集成模块 - 用于账务知识库
提供文档处理、知识提取和memoryos集成功能
"""
import os
import re
import pandas as pd
from docx import Document
# 尝试导入chardet，如果没有安装则使用备选方案
try:
    import chardet
    CHARDET_AVAILABLE = True
except ImportError:
    CHARDET_AVAILABLE = False
from typing import List, Dict, Any
from pathlib import Path
import logging
from pathlib import Path
import pickle
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss

logger = logging.getLogger(__name__)


class FinancialDocumentProcessor:
    """财务文档处理器，用于memoryos集成"""
    
    def __init__(self):
        self.supported_extensions = {
            '.docx', '.pdf', '.xlsx', '.xls', '.txt', '.md'
        }
        
        # 初始化嵌入模型
        try:
            self.model = SentenceTransformer('all-MiniLM-L6-v2')
        except:
            self.model = None
            logger.warning("无法加载嵌入模型，将使用简单文本匹配")
    
    def read_document(self, file_path: str) -> List[str]:
        """
        读取文档内容，根据文件扩展名选择合适的处理器
        
        Args:
            file_path: 文档路径
            
        Returns:
            文档内容文本列表
        """
        file_path = Path(file_path)
        extension = file_path.suffix.lower()
        
        if extension not in self.supported_extensions:
            raise ValueError(f"不支持的文件格式: {extension}")
        
        processor_map = {
            '.docx': self._read_docx,
            '.pdf': self._read_pdf,
            '.xlsx': self._read_excel,
            '.xls': self._read_excel,
            '.txt': self._read_txt,
            '.md': self._read_txt,  # Markdown可以当作文本处理
        }
        
        processor = processor_map[extension]
        return processor(file_path)
    
    def _read_docx(self, file_path: Path) -> List[str]:
        """读取Word文档"""
        try:
            doc = Document(file_path)
            full_text = []
            for para in doc.paragraphs:
                if para.text.strip():
                    full_text.append(para.text.strip())
            
            # 也读取表格内容
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            full_text.append(cell.text.strip())
            
            return full_text
        except Exception as e:
            logger.error(f"读取Word文档失败: {e}")
            raise
    
    def _read_pdf(self, file_path: Path) -> List[str]:
        """读取PDF文档 - 简化版"""
        logger.warning(f"PDF处理功能需要额外安装库。文件: {file_path}")
        return [f"PDF文件内容：{file_path.name}（需要安装PDF处理库）"]
    
    def _read_excel(self, file_path: Path) -> List[str]:
        """读取Excel文档"""
        try:
            # 读取所有工作表
            excel_file = pd.ExcelFile(file_path)
            full_text = []
            
            for sheet_name in excel_file.sheet_names:
                df = pd.read_excel(file_path, sheet_name=sheet_name)
                # 将DataFrame转换为文本
                text = df.to_string(na_rep='', index=False)
                if text.strip():
                    full_text.append(text.strip())
            
            return full_text
        except Exception as e:
            logger.error(f"读取Excel文档失败: {e}")
            raise
    
    def _read_txt(self, file_path: Path) -> List[str]:
        """读取文本文件（尝试多种编码）"""
        encodings = ['utf-8', 'gbk', 'gb2312', 'latin-1']
        
        # 如果chardet可用，先尝试自动检测编码
        if CHARDET_AVAILABLE:
            try:
                with open(file_path, 'rb') as f:
                    raw_data = f.read()
                    encoding = chardet.detect(raw_data)['encoding']
                
                with open(file_path, 'r', encoding=encoding) as f:
                    content = f.read()
                
                # 按换行符分割文本
                lines = [line.strip() for line in content.split('\n') if line.strip()]
                return lines
            except:
                # 如果自动检测失败，回退到手动尝试
                pass
        
        # 手动尝试常见编码
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    content = f.read()
                
                # 按换行符分割文本
                lines = [line.strip() for line in content.split('\n') if line.strip()]
                return lines
            except UnicodeDecodeError:
                continue
            except Exception as e:
                logger.error(f"读取文本文件失败: {e}")
                raise
        
        raise Exception(f"无法使用常见编码读取文件: {file_path}")
    
    def process_document_directory(self, directory_path: str) -> List[Dict[str, str]]:
        """
        处理整个文档目录
        
        Args:
            directory_path: 文档目录路径
            
        Returns:
            处理后的文档块列表
        """
        all_chunks = []
        
        for root, dirs, files in os.walk(directory_path):
            for file in files:
                file_path = os.path.join(root, file)
                extension = Path(file_path).suffix.lower()
                
                if extension in self.supported_extensions:
                    try:
                        # 读取文档
                        text_parts = self.read_document(file_path)
                        
                        # 将所有文本部分合并
                        full_text = ' '.join(text_parts)
                        
                        # 按段落分割
                        paragraphs = [p.strip() for p in full_text.split('\n\n') if p.strip()]
                        
                        # 添加到结果中
                        for i, para in enumerate(paragraphs):
                            if para.strip():
                                all_chunks.append({
                                    'id': f"{Path(file_path).stem}_para_{i}",
                                    'content': para,
                                    'source_file': file_path,
                                    'source_type': extension,
                                    'metadata': {
                                        'file_name': Path(file_path).name,
                                        'file_path': file_path,
                                        'paragraph_index': i,
                                        'original_length': len(para)
                                    }
                                })
                        
                        logger.info(f"成功处理文件: {file_path}, 生成 {len(paragraphs)} 个段落")
                        
                    except Exception as e:
                        logger.error(f"处理文件失败 {file_path}: {e}")
                        continue
        
        logger.info(f"总共处理了 {len(all_chunks)} 个文档段落")
        return all_chunks


class MemoryosKnowledgeIntegrator:
    """memoryos知识库集成器"""
    
    def __init__(self, memoryos_instance):
        self.memoryos = memoryos_instance
        self.document_processor = FinancialDocumentProcessor()
    
    def add_knowledge_from_directory(self, directory_path: str):
        """
        从目录添加知识到memoryos
        
        Args:
            directory_path: 知识库目录路径
        """
        try:
            # 处理目录中的文档
            chunks = self.document_processor.process_document_directory(directory_path)
            
            # 将每个文档块添加为知识
            for i, chunk in enumerate(chunks):
                content = chunk['content']
                
                # 添加到memoryos的助手知识库
                try:
                    # 直接调用memoryos添加知识的方法
                    self.memoryos.assistant_long_term_memory.add_assistant_knowledge(content)
                    logger.info(f"添加知识条目 {i+1}: {content[:100]}...")
                except AttributeError:
                    # 如果没有直接添加方法，则通过对话方式添加
                    self.memoryos.add_memory(
                        user_input="请记住以下信息作为知识库内容",
                        agent_response=content
                    )
            
            st.success(f"成功从目录添加 {len(chunks)} 个知识条目到memoryos")
            return True
            
        except Exception as e:
            logger.error(f"添加知识失败: {e}")
            return False
    
    def query_knowledge(self, query: str) -> str:
        """
        查询知识库
        
        Args:
            query: 查询内容
            
        Returns:
            查询结果
        """
        # 使用memoryos的检索功能
        return self.memoryos.get_response(
            query=query,
            relationship_with_user="financial expert",
            style_hint="专业、准确、有条理"
        )


# 简化版Word FAISS Memory，适配memoryos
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
        except:
            logger.warning("无法加载嵌入模型")
            return
        
        # 尝试加载现有的FAISS索引
        if os.path.exists(faiss_index_path) and os.path.exists(chunks_path):
            try:
                self.index = faiss.read_index(faiss_index_path)
                with open(chunks_path, 'rb') as f:
                    self.chunks = pickle.load(f)
                logger.info(f"成功加载FAISS索引，包含 {len(self.chunks)} 个文档块")
            except Exception as e:
                logger.error(f"加载FAISS索引失败: {e}")
    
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
            query_embedding = self.model.encode([query], convert_to_numpy=True)
            
            # 搜索
            distances, indices = self.index.search(query_embedding, min(top_k, len(self.chunks)))
            
            # 返回匹配的文档块
            results = []
            for i in range(len(indices[0])):
                idx = indices[0][i]
                if idx < len(self.chunks) and distances[0][i] < 1.0:  # 距离越小越相似
                    results.append(self.chunks[idx])
            
            return results
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []


def create_memoryos_with_knowledge(user_id: str, api_key: str, knowledge_dir: str = None):
    """
    创建带知识库的memoryos实例
    
    Args:
        user_id: 用户ID
        api_key: API密钥
        knowledge_dir: 知识库目录路径
        
    Returns:
        配置好的memoryos实例
    """
    from memoryos import Memoryos
    
    # 创建memoryos实例
    memoryos_instance = Memoryos(
        user_id=user_id,
        openai_api_key=api_key,
        data_storage_path="./memoryos_data",
        llm_model="qwen-plus",
        embedding_model_name="all-MiniLM-L6-v2"
    )
    
    # 如果有知识库目录，加载知识
    if knowledge_dir and os.path.exists(knowledge_dir):
        integrator = MemoryosKnowledgeIntegrator(memoryos_instance)
        integrator.add_knowledge_from_directory(knowledge_dir)
    
    return memoryos_instance