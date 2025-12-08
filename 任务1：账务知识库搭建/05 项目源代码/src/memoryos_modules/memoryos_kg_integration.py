import sys
import os
from typing import Dict, List

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
# 添加 src 目录到路径
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# 使用相对路径导入memoryos
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'memoryos-pypi'))

try:
    from memoryos import Memoryos
except ImportError:
    # 如果直接导入失败，尝试从项目根目录导入
    sys.path.append(os.path.dirname(__file__))
    from memoryos_pypi.memoryos import Memoryos

import sys
import os

# 添加KG模块路径
current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(current_dir)
kg_modules_path = os.path.join(src_dir, "kg_modules")

if kg_modules_path not in sys.path:
    sys.path.insert(0, kg_modules_path)

from kg_processor import KGProcessor

class MemoryOSWithKG:
    def __init__(self, user_id: str, api_key: str, kg_path: str = "./memoryos_kg.json", 
                 base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"):
        # 初始化原有的memoryos组件，使用DashScope API
        self.memoryos = Memoryos(
            user_id=user_id,
            openai_api_key=api_key,
            openai_base_url=base_url,  # 使用DashScope兼容模式API端点
            data_storage_path="./memoryos_data",
            llm_model="qwen-plus"  # 使用通义千问模型
        )

        self.kg_processor = KGProcessor(kg_path)

    def add_document_to_kg(self, document_text: str):
        """将文档添加到知识图谱"""
        self.kg_processor.build_kg_from_documents([document_text])

    def get_response_with_kg(self, query: str):
        """使用知识图谱增强的响应生成"""
        # 1. 在知识图谱中查询相关信息
        kg_results = self.kg_processor.query_kg(query)

        # 2. 获取相似实体
        similar_entities = self.kg_processor.similarity_search(query, top_k=3)

        # 3. 构造增强提示
        enhanced_context = self._construct_kg_context(kg_results, similar_entities)

        # 4. 生成响应（结合原有的memoryos机制）
        response = self.memoryos.get_response(
            query=query,
            relationship_with_user="financial expert",
            style_hint="专业、准确、有条理"
        )

        # 添加知识图谱上下文到响应中
        if enhanced_context:
            response += f"\n\n知识图谱补充信息:\n{enhanced_context}"

        return response

    def _construct_kg_context(self, kg_results: Dict, similar_entities: List[Dict]) -> str:
        """构造知识图谱上下文"""
        context_parts = []

        # 添加相关实体信息
        if kg_results.get('related_entities'):
            context_parts.append("相关概念:")
            related_entities = kg_results['related_entities']
            if isinstance(related_entities, (list, tuple)):
                entities_to_process = related_entities[:5]
            else:
                try:
                    entities_to_process = list(related_entities)[:5]
                except:
                    entities_to_process = []
            for rel_ent in entities_to_process:
                ent = rel_ent.get('entity', {})
                context_parts.append(f"- {ent.get('name', 'Unknown')} ({ent.get('type', 'Unknown')}): {ent.get('properties', {}).get('definition', '无定义')}")

        # 添加相似实体
        if similar_entities:
            context_parts.append("相似概念:")
            for sim_ent in similar_entities:
                ent = sim_ent.get('entity', {})
                context_parts.append(f"- {ent.get('name', 'Unknown')} (相似度: {sim_ent.get('similarity', 0):.2f})")

        # 添加推理路径
        if kg_results.get('paths'):
            context_parts.append("推理关系:")
            paths = kg_results['paths']
            if isinstance(paths, (list, tuple)):
                paths_to_process = paths[:3]
            else:
                try:
                    paths_to_process = list(paths)[:3]
                except:
                    paths_to_process = []
            for path in paths_to_process:
                # Note: This needs to be adapted to the actual path structure
                context_parts.append(f"- 详细关系路径信息待实现")

        return "\n".join(context_parts) if context_parts else ""

    def add_memory(self, user_input: str, agent_response: str, timestamp: str = None, meta_data: dict = None):
        """添加记忆到memoryos"""
        self.memoryos.add_memory(user_input, agent_response, timestamp, meta_data)

    def get_user_profile_summary(self) -> str:
        """获取用户画像摘要"""
        return self.memoryos.get_user_profile_summary()

    def get_assistant_knowledge_summary(self) -> list:
        """获取助手知识摘要"""
        return self.memoryos.get_assistant_knowledge_summary()