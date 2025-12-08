import numpy as np
from sentence_transformers import SentenceTransformer
from typing import List, Dict, Tuple
import sys
import os

# 添加项目路径到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from kg_entity_extractor import KGEntityExtractor
from kg_storage import KGStorage

class KGProcessor:
    def __init__(self, kg_path: str = "./knowledge_graph.json"):
        self.extractor = KGEntityExtractor()
        self.storage = KGStorage(kg_path)
        # 初始化嵌入模型
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')

    def build_kg_from_documents(self, documents: List[str]):
        """从文档构建知识图谱"""
        total_docs = len(documents)

        for i, doc in enumerate(documents):
            print(f"处理文档 {i+1}/{total_docs}")

            # 提取实体和关系
            entities = self.extractor.extract_entities(doc)
            relations = self.extractor.extract_relations(doc, entities)

            # 将实体添加到图谱
            entity_ids = {}
            for ent in entities:
                # 检查是否已经有类型信息
                entity_type = ent.get('type', 'CONCEPT')
                ent_id = self.storage.add_entity(
                    ent['text'],
                    entity_type,
                    {'position': ent['position'], 'source_doc': i}
                )
                entity_ids[ent['text']] = ent_id

            # 将关系添加到图谱
            for rel in relations:
                # 从实体索引中获取实体ID
                subj_id = self.storage._get_or_create_entity(rel['subject'])
                obj_id = self.storage._get_or_create_entity(rel['object'])

                relation_id = self.storage.add_relation(
                    subj_id,  # 使用实体ID而不是实体名称
                    rel['predicate'],
                    obj_id,   # 使用实体ID而不是实体名称
                    weight=rel.get('confidence', 0.8)
                )

        # 保存更新后的图谱
        self.storage.save()
        print(f"知识图谱构建完成，包含 {len(self.storage.graph['entities'])} 个实体")

    def query_kg(self, query: str) -> Dict:
        """查询知识图谱"""
        results = {
            'related_entities': [],
            'paths': [],
            'inferences': []
        }

        # 搜索相关实体
        query_entities = self.extractor.extract_entities(query)

        for q_ent in query_entities:
            # 在图谱中查找匹配的实体
            graph_entities = self.storage.search_entities(q_ent['text'])

            for graph_ent in graph_entities:
                # 获取邻居
                neighbors = self.storage.get_neighbors(graph_ent['id'])

                for neighbor in neighbors:
                    results['related_entities'].append({
                        'entity': neighbor['entity'],
                        'relation': neighbor['relation']
                    })

        # 构建路径（简单的两跳路径）
        self._build_paths(results)

        return results

    def _build_paths(self, results: Dict):
        """构建推理路径"""
        # 这里可以实现路径搜索算法，比如DFS/BFS
        # 为了简化，我们实现一个简单的路径发现
        related_entities = results.get('related_entities', [])
        # 确保是列表类型并切片前5个元素
        if isinstance(related_entities, (list, tuple)):
            entities_to_process = related_entities[:5]
        else:
            # 如果不是列表/元组类型，尝试转换并切片
            try:
                entities_to_process = list(related_entities)[:5]
            except:
                entities_to_process = []
                
        for rel_entity in entities_to_process:  # 限制数量
            if 'entity' not in rel_entity or 'id' not in rel_entity['entity']:
                continue  # 跳过无效实体
                
            entity_id = rel_entity['entity']['id']
            neighbors = self.storage.get_neighbors(entity_id)

            # 寻找共同邻居（可能的推理路径）
            for neighbor in neighbors:
                neighbor_neighbors = self.storage.get_neighbors(neighbor['entity']['id'])

                for nn in neighbor_neighbors:
                    if nn['entity']['id'] != entity_id:  # 不是原始实体
                        results['paths'].append({
                            'path': [entity_id, neighbor['entity']['id'], nn['entity']['id']],
                            'relations': [rel_entity['relation']['predicate'],
                                         neighbor['relation']['predicate']]
                        })

    def get_embeddings(self) -> Dict[str, np.ndarray]:
        """获取图谱中所有实体的向量表示"""
        embeddings = {}

        for ent_id, entity in self.storage.graph['entities'].items():
            # 生成实体名称的向量表示
            embedding = self.embedding_model.encode([entity['name']])[0]
            embeddings[ent_id] = embedding

        return embeddings

    def similarity_search(self, query: str, top_k: int = 5) -> List[Dict]:
        """基于向量相似度的实体搜索"""
        # 获取查询的向量表示
        query_embedding = self.embedding_model.encode([query])[0]

        # 获取所有实体的嵌入
        embeddings = self.get_embeddings()

        # 计算相似度
        similarities = []
        for ent_id, ent_embedding in embeddings.items():
            sim = np.dot(query_embedding, ent_embedding) / (
                np.linalg.norm(query_embedding) * np.linalg.norm(ent_embedding)
            )
            similarities.append((sim, ent_id))

        # 排序并返回top-k
        similarities.sort(key=lambda x: x[0], reverse=True)

        results = []
        # 确保 similarities 是列表类型
        similarities_list = similarities if isinstance(similarities, list) else list(similarities)
        for sim, ent_id in similarities_list[:top_k]:
            entity = self.storage.graph['entities'][ent_id]
            results.append({
                'entity': entity,
                'similarity': float(sim)
            })

        return results