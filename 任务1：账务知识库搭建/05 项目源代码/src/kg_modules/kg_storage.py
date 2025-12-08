import json
import os
from typing import List, Dict, Optional
from collections import defaultdict
import uuid

class KGStorage:
    def __init__(self, kg_path: str = "./knowledge_graph.json"):
        self.kg_path = kg_path
        self.graph = {
            'entities': {},      # 实体 ID -> 实体信息
            'relations': {},     # 关系 ID -> 关系信息  
            'entity_index': {},  # 实体名称 -> 实体 ID 映射
            'adjacency': defaultdict(list)  # 邻接表表示图结构
        }
        self.load_graph()
    
    def add_entity(self, entity_name: str, entity_type: str, properties: Dict = None) -> str:
        """添加实体"""
        if entity_name in self.graph['entity_index']:
            return self.graph['entity_index'][entity_name]
        
        import uuid
        entity_id = f"ent_{uuid.uuid4().hex[:8]}"
        
        entity_data = {
            'id': entity_id,
            'name': entity_name,
            'type': entity_type,
            'properties': properties or {},
            'relations': []  # 关联的关系
        }
        
        self.graph['entities'][entity_id] = entity_data
        self.graph['entity_index'][entity_name] = entity_id
        # 初始化邻接表条目
        if entity_id not in self.graph['adjacency']:
            self.graph['adjacency'][entity_id] = []
        
        return entity_id
    
    def add_relation(self, subject: str, predicate: str, obj: str, weight: float = 1.0, 
                     properties: Dict = None) -> str:
        """添加关系"""
        # 获取实体ID（如果不存在则创建）
        import uuid
        subj_id = self._get_or_create_entity(subject)
        obj_id = self._get_or_create_entity(obj)
        
        relation_id = f"rel_{uuid.uuid4().hex[:8]}"
        
        relation_data = {
            'id': relation_id,
            'subject': subj_id,
            'predicate': predicate,
            'object': obj_id,
            'weight': weight,
            'properties': properties or {}
        }
        
        self.graph['relations'][relation_id] = relation_data
        
        # 更新实体的关系列表
        if 'relations' not in self.graph['entities'][subj_id]:
            self.graph['entities'][subj_id]['relations'] = []
        if 'relations' not in self.graph['entities'][obj_id]:
            self.graph['entities'][obj_id]['relations'] = []
        
        self.graph['entities'][subj_id]['relations'].append(relation_id)
        self.graph['entities'][obj_id]['relations'].append(relation_id)
        
        # 更新邻接表
        if subj_id not in self.graph['adjacency']:
            self.graph['adjacency'][subj_id] = []
        if obj_id not in self.graph['adjacency']:
            self.graph['adjacency'][obj_id] = []
        
        self.graph['adjacency'][subj_id].append((relation_id, obj_id))
        self.graph['adjacency'][obj_id].append((relation_id, subj_id))
        
        return relation_id
    
    def _get_or_create_entity(self, entity_name: str) -> str:
        """获取或创建实体"""
        if entity_name in self.graph['entity_index']:
            return self.graph['entity_index'][entity_name]
        
        return self.add_entity(entity_name, 'CONCEPT')
    
    def get_neighbors(self, entity_id: str) -> List[Dict]:
        """获取实体的邻居"""
        neighbors = []
        # 检查adjacency字典中是否存在该实体ID
        if entity_id in self.graph['adjacency']:
            for rel_id, neighbor_id in self.graph['adjacency'][entity_id]:
                if rel_id in self.graph['relations'] and neighbor_id in self.graph['entities']:
                    relation = self.graph['relations'][rel_id]
                    neighbor = self.graph['entities'][neighbor_id]
                    neighbors.append({
                        'entity': neighbor,
                        'relation': relation,
                        'distance': 1  # 直接邻居
                    })
        return neighbors
    
    def search_entities(self, query: str) -> List[Dict]:
        """搜索实体"""
        query_lower = query.lower()
        results = []
        
        for ent_id, entity in self.graph['entities'].items():
            if query_lower in entity['name'].lower():
                results.append(entity)
        
        return results
    
    def save(self):
        """保存图谱到文件"""
        import json
        # 确保目录存在
        os.makedirs(os.path.dirname(self.kg_path), exist_ok=True)
        
        # 创建图谱副本以避免序列化问题
        graph_copy = {
            'entities': dict(self.graph['entities']),
            'relations': dict(self.graph['relations']),
            'entity_index': dict(self.graph['entity_index']),
            'adjacency': {}
        }
        
        # 将defaultdict转换为普通字典以便JSON序列化
        for key, value in self.graph['adjacency'].items():
            graph_copy['adjacency'][key] = value
        
        with open(self.kg_path, 'w', encoding='utf-8') as f:
            json.dump(graph_copy, f, ensure_ascii=False, indent=2)
    
    def load(self):
        """从文件加载图谱"""
        from collections import defaultdict
        if os.path.exists(self.kg_path):
            try:
                with open(self.kg_path, 'r', encoding='utf-8') as f:
                    loaded_graph = json.load(f)
                
                # 恢复为defaultdict结构
                self.graph = {
                    'entities': loaded_graph.get('entities', {}),
                    'relations': loaded_graph.get('relations', {}),
                    'entity_index': loaded_graph.get('entity_index', {}),
                    'adjacency': defaultdict(list, loaded_graph.get('adjacency', {}))
                }
                
                print(f"知识图谱已从 {self.kg_path} 加载，包含 {len(self.graph['entities'])} 个实体")
            except Exception as e:
                print(f"加载知识图谱失败: {e}")
                # 初始化空图谱
                self.graph = {
                    'entities': {},
                    'relations': {},
                    'entity_index': {},
                    'adjacency': defaultdict(list)
                }
        else:
            print("创建新的知识图谱")
            self.graph = {
                'entities': {},
                'relations': {},
                'entity_index': {},
                'adjacency': defaultdict(list)
            }
    
    def save_graph(self):
        """兼容旧方法名"""
        self.save()
        
    def load_graph(self):
        """兼容旧方法名"""
        self.load()

    def _get_or_create_entity(self, entity_name: str, entity_type: str = "CONCEPT") -> str:
        """获取或创建实体"""
        if entity_name in self.graph['entity_index']:
            return self.graph['entity_index'][entity_name]
        else:
            return self.add_entity(entity_name, entity_type)
    
