import jieba
import jieba.posseg as pseg
from typing import List, Dict, Tuple
import re

class KGEntityExtractor:
    def __init__(self):
        self.entity_types = {
            'ORGANIZATION': ['公司', '银行', '机构', '部门', '企业', '组织', '单位'],
            'PERSON': ['人', '人员', '员工', '客户', '经理', '专家', '学者'],
            'FINANCIAL_CONCEPT': ['账务', '会计', '审计', '财务', '银行', '信贷', '投资', '风险'],
            'PROCESS': ['流程', '过程', '步骤', '操作', '业务', '核对', '结算'],
            'DOCUMENT': ['报表', '合同', '凭证', '单据', '文档', '协议', '证明'],
            'TIME': ['年', '月', '日', '时', '期', '季度', '年度'],
            'AMOUNT': ['元', '万元', '亿元', '百分比', '比例', '利率', '汇率']
        }
        
        # 常见财务术语字典
        self.finance_terms = self._load_finance_terms()
    
    def _load_finance_terms(self):
        """加载财务专业术语"""
        # 这里可以加载预先定义的财务术语字典
        terms = [
            "资产负债表", "利润表", "现金流量表", "所有者权益变动表",
            "借贷记账法", "会计分录", "试算平衡", "账务处理",
            "总账", "明细账", "日记账", "辅助账", "科目余额表",
            "财务报表", "审计报告", "验资报告", "资产评估报告",
            "应收账款", "应付账款", "预收账款", "预付账款",
            "固定资产", "无形资产", "流动资产", "非流动资产",
            "营业收入", "营业成本", "净利润", "总资产", "净资产",
            "资产负债率", "流动比率", "速动比率", "ROE", "ROA"
        ]
        return set(terms)
    
    def extract_entities(self, text: str) -> List[Dict]:
        """提取文本中的实体"""
        entities = []
        
        # 使用jieba进行词性标注
        words = pseg.cut(text)
        
        # 识别连续的实体
        current_entity = ""
        current_type = None
        entity_start = 0
        
        for i, (word, flag) in enumerate(words):
            # 检查是否是财务术语
            if word in self.finance_terms:
                entities.append({
                    'text': word,
                    'type': 'FINANCIAL_CONCEPT',
                    'position': text.find(word, entity_start)
                })
                entity_start = text.find(word, entity_start) + len(word)
                continue
            
            # 根据词性标注识别实体
            if flag in ['nr']:  # 人名
                entities.append({
                    'text': word,
                    'type': 'PERSON',
                    'position': text.find(word, entity_start)
                })
            elif flag in ['ns']:  # 地名 (可能代表机构)
                entities.append({
                    'text': word,
                    'type': 'ORGANIZATION',
                    'position': text.find(word, entity_start)
                })
            elif word in ['银行', '公司', '机构', '企业', '组织']:
                entities.append({
                    'text': word,
                    'type': 'ORGANIZATION',
                    'position': text.find(word, entity_start)
                })
        
        # 使用正则表达式补充提取
        entities.extend(self._regex_entity_extraction(text))
        
        return entities
    
    def _regex_entity_extraction(self, text: str) -> List[Dict]:
        """使用正则表达式提取特定格式的实体"""
        entities = []
        
        # 提取数字金额
        amount_pattern = r'([\d,.\s]+)([万亿千百万元])'
        for match in re.finditer(amount_pattern, text):
            entities.append({
                'text': match.group(0),
                'type': 'AMOUNT',
                'position': match.start()
            })
        
        # 提取时间
        time_pattern = r'(\d{4})[年\-](\d{1,2})[月\-](\d{1,2})日?'
        for match in re.finditer(time_pattern, text):
            entities.append({
                'text': match.group(0),
                'type': 'TIME',
                'position': match.start()
            })
        
        # 提取财务术语
        for term in self.finance_terms:
            for match in re.finditer(re.escape(term), text):
                entities.append({
                    'text': term,
                    'type': 'FINANCIAL_CONCEPT',
                    'position': match.start()
                })
        
        return entities
    
    def extract_relations(self, text: str, entities: List[Dict]) -> List[Dict]:
        """从文本中抽取实体间的关系"""
        relations = []
        
        # 常见关系模式
        relation_patterns = [
            {
                'pattern': r'(.+?)是(.+?)的',
                'relations': [('is_a', 1, 2)]
            },
            {
                'pattern': r'(.+?)包括(.+?)',
                'relations': [('includes', 1, 2)]
            },
            {
                'pattern': r'(.+?)属于(.+?)',
                'relations': [('belongs_to', 1, 2)]
            },
            {
                'pattern': r'(.+?)通过(.+?)进行',
                'relations': [('performed_by', 2, 1)]  # 反转关系
            },
            {
                'pattern': r'(.+?)用于(.+?)',
                'relations': [('used_for', 1, 2)]
            },
            {
                'pattern': r'(.+?)基于(.+?)',
                'relations': [('based_on', 1, 2)]
            }
        ]
        
        for pattern_info in relation_patterns:
            for match in re.finditer(pattern_info['pattern'], text):
                for rel_type, subj_idx, obj_idx in pattern_info['relations']:
                    if len(match.groups()) >= max(subj_idx, obj_idx):
                        subj = match.group(subj_idx)
                        obj = match.group(obj_idx)
                        
                        # 检查实体是否存在于实体列表中
                        subj_entity = next((e for e in entities if e['text'] == subj), None)
                        obj_entity = next((e for e in entities if e['text'] == obj), None)
                        
                        if subj_entity and obj_entity:
                            relations.append({
                                'subject': subj_entity['text'],
                                'predicate': rel_type,
                                'object': obj_entity['text'],
                                'confidence': 0.8,  # 简化的置信度
                                'context': text[match.start():match.end()]
                            })
        
        return relations