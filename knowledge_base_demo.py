#!/usr/bin/env python3
"""
XBRL Knowledge Base Demo

演示如何使用XBRL分类法知识库进行查询和分析。
这个脚本展示了大模型Agent可以如何使用这个知识库。
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Any, Optional
import re

class XBRLKnowledgeBase:
    """XBRL知识库查询接口"""
    
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self._load_indices()
    
    def _load_indices(self):
        """加载搜索索引"""
        search_dir = self.base_path / "search"
        
        with open(search_dir / "name_index.json", 'r', encoding='utf-8') as f:
            self.name_index = json.load(f)
        
        with open(search_dir / "label_index.json", 'r', encoding='utf-8') as f:
            self.label_index = json.load(f)
        
        with open(search_dir / "type_index.json", 'r', encoding='utf-8') as f:
            self.type_index = json.load(f)
        
        # 加载主索引
        with open(self.base_path / "index.json", 'r', encoding='utf-8') as f:
            self.index = json.load(f)
        
        print(f"知识库加载完成: {len(self.name_index)} 个概念")
    
    def find_concept_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """按概念名称精确查找"""
        if name in self.name_index:
            info = self.name_index[name]
            return self._get_full_concept(name, info['taxonomy'])
        return None
    
    def search_by_label(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """按标签模糊查找"""
        query_lower = query.lower()
        results = []
        
        for label, concepts in self.label_index.items():
            if query_lower in label:
                for concept_info in concepts:
                    if len(results) >= limit:
                        break
                    
                    full_concept = self._get_full_concept(
                        concept_info['concept'], 
                        concept_info['taxonomy']
                    )
                    if full_concept:
                        results.append({
                            'concept': full_concept,
                            'matched_label': label,
                            'role': concept_info['role']
                        })
                        
                if len(results) >= limit:
                    break
        
        return results
    
    def find_concepts_by_type(self, type_name: str) -> List[Dict[str, Any]]:
        """按数据类型查找概念"""
        if type_name in self.type_index:
            results = []
            for concept_info in self.type_index[type_name]:
                full_concept = self._get_full_concept(
                    concept_info['concept'], 
                    concept_info['taxonomy']
                )
                if full_concept:
                    results.append(full_concept)
            return results
        return []
    
    def _get_full_concept(self, name: str, taxonomy: str) -> Optional[Dict[str, Any]]:
        """获取概念的完整信息"""
        taxonomy_file = self.base_path / f"{taxonomy}.json"
        
        if not taxonomy_file.exists():
            return None
        
        try:
            with open(taxonomy_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if name in data['concepts']:
                concept = data['concepts'][name]
                concept['taxonomy'] = taxonomy
                return concept
        except Exception as e:
            print(f"加载概念 {name} 时出错: {e}")
        
        return None
    
    def get_calculation_tree(self, concept_name: str) -> Dict[str, Any]:
        """获取计算关系树"""
        concept = self.find_concept_by_name(concept_name)
        if not concept:
            return {}
        
        tree = {
            'concept': concept_name,
            'children': [],
            'calculation_weight': 1.0
        }
        
        for rel in concept.get('calculation_relationships', []):
            if rel['from'] == concept_name:
                child_tree = {
                    'concept': rel['to'],
                    'weight': rel.get('weight', 1.0),
                    'order': rel.get('order', 1.0)
                }
                tree['children'].append(child_tree)
        
        return tree
    
    def get_presentation_hierarchy(self, concept_name: str) -> Dict[str, Any]:
        """获取表示层次结构"""
        concept = self.find_concept_by_name(concept_name)
        if not concept:
            return {}
        
        hierarchy = {
            'concept': concept_name,
            'children': []
        }
        
        # 按order排序
        relationships = sorted(
            concept.get('presentation_relationships', []),
            key=lambda x: x.get('order', 1.0)
        )
        
        for rel in relationships:
            if rel['from'] == concept_name:
                child = {
                    'concept': rel['to'],
                    'order': rel.get('order', 1.0),
                    'role': rel.get('role', '')
                }
                hierarchy['children'].append(child)
        
        return hierarchy
    
    def get_gaap_references(self, concept_name: str) -> List[Dict[str, str]]:
        """获取GAAP权威引用"""
        concept = self.find_concept_by_name(concept_name)
        if not concept:
            return []
        
        references = concept.get('element', {}).get('references', [])
        
        # 过滤有效引用
        valid_refs = []
        for ref in references:
            if ref and 'Name' in ref and ref['Name']:
                valid_refs.append(ref)
        
        return valid_refs
    
    def analyze_concept(self, concept_name: str) -> Dict[str, Any]:
        """全面分析一个概念"""
        concept = self.find_concept_by_name(concept_name)
        if not concept:
            return {'error': f'概念 {concept_name} 未找到'}
        
        element = concept.get('element', {})
        
        analysis = {
            'basic_info': {
                'name': element.get('name', ''),
                'type': element.get('type', ''),
                'abstract': element.get('abstract', False),
                'period_type': element.get('period_type', ''),
                'balance': element.get('balance', ''),
                'namespace': element.get('namespace', '')
            },
            'labels': element.get('labels', {}),
            'references': self.get_gaap_references(concept_name),
            'calculation_tree': self.get_calculation_tree(concept_name),
            'presentation_hierarchy': self.get_presentation_hierarchy(concept_name),
            'relationship_counts': {
                'presentation': len(concept.get('presentation_relationships', [])),
                'calculation': len(concept.get('calculation_relationships', [])),
                'definition': len(concept.get('definition_relationships', []))
            }
        }
        
        return analysis

def demo_queries():
    """演示常见查询"""
    
    # 初始化知识库
    kb = XBRLKnowledgeBase("/Users/tingwang/work/xbrl_sec_gaap/knowledge_base")
    
    print("=" * 80)
    print("XBRL Knowledge Base Demo - 常见查询示例")
    print("=" * 80)
    
    # 1. 按名称查找概念
    print("\n1. 按名称查找概念: Assets")
    print("-" * 40)
    concept = kb.find_concept_by_name("Assets")
    if concept:
        element = concept['element']
        print(f"名称: {element['name']}")
        print(f"类型: {element['type']}")
        print(f"标签: {element.get('labels', {})}")
        print(f"引用数量: {len(element.get('references', []))}")
    
    # 2. 按标签搜索
    print("\n2. 按标签搜索: 'cash'")
    print("-" * 40)
    results = kb.search_by_label("cash", limit=3)
    for i, result in enumerate(results, 1):
        concept = result['concept']['element']
        print(f"{i}. {concept['name']}")
        print(f"   匹配标签: {result['matched_label']}")
        print(f"   类型: {concept['type']}")
    
    # 3. 按类型查找
    print("\n3. 按类型查找: 货币类型概念(前3个)")
    print("-" * 40)
    monetary_concepts = kb.find_concepts_by_type("xbrli:monetaryItemType")[:3]
    for i, concept in enumerate(monetary_concepts, 1):
        element = concept['element']
        print(f"{i}. {element['name']}")
        print(f"   余额: {element.get('balance', 'N/A')}")
    
    # 4. 分析特定概念
    print("\n4. 全面分析概念: Assets")
    print("-" * 40)
    analysis = kb.analyze_concept("Assets")
    if 'error' not in analysis:
        basic = analysis['basic_info']
        print(f"名称: {basic['name']}")
        print(f"类型: {basic['type']}")
        print(f"时期类型: {basic['period_type']}")
        print(f"借贷方向: {basic['balance']}")
        print(f"抽象: {basic['abstract']}")
        print(f"权威引用: {len(analysis['references'])} 条")
        print(f"关系数量:")
        for rel_type, count in analysis['relationship_counts'].items():
            print(f"  - {rel_type}: {count}")
    
    # 5. 展示GAAP引用
    print("\n5. GAAP权威引用 (前3条)")
    print("-" * 40)
    references = kb.get_gaap_references("Assets")[:3]
    for i, ref in enumerate(references, 1):
        if ref:
            print(f"{i}. {ref.get('Name', '')}")
            if 'Section' in ref:
                print(f"   Section: {ref['Section']}")
            if 'Paragraph' in ref:
                print(f"   Paragraph: {ref['Paragraph']}")
    
    print("\n" + "=" * 80)
    print("Demo 完成! 知识库包含丰富的XBRL分类法信息，支持多种查询方式。")
    print("=" * 80)

def interactive_query():
    """交互式查询界面"""
    
    kb = XBRLKnowledgeBase("/Users/tingwang/work/xbrl_sec_gaap/knowledge_base")
    
    print("\n交互式XBRL知识库查询")
    print("支持的查询类型:")
    print("1. name: <概念名称> - 按名称查找")
    print("2. label: <标签文本> - 按标签搜索")
    print("3. type: <数据类型> - 按类型查找")
    print("4. analyze: <概念名称> - 全面分析")
    print("5. quit - 退出")
    
    while True:
        try:
            query = input("\n请输入查询 (格式: 类型: 关键词): ").strip()
            
            if query.lower() == 'quit':
                break
            
            if ':' not in query:
                print("格式错误! 请使用 '类型: 关键词' 格式")
                continue
            
            query_type, keyword = query.split(':', 1)
            query_type = query_type.strip().lower()
            keyword = keyword.strip()
            
            if query_type == 'name':
                concept = kb.find_concept_by_name(keyword)
                if concept:
                    element = concept['element']
                    print(f"\n找到概念: {element['name']}")
                    print(f"类型: {element['type']}")
                    print(f"标签: {element.get('labels', {})}")
                else:
                    print(f"未找到概念: {keyword}")
            
            elif query_type == 'label':
                results = kb.search_by_label(keyword, limit=5)
                print(f"\n找到 {len(results)} 个匹配结果:")
                for i, result in enumerate(results, 1):
                    concept = result['concept']['element']
                    print(f"{i}. {concept['name']}")
                    print(f"   匹配: {result['matched_label']}")
            
            elif query_type == 'type':
                concepts = kb.find_concepts_by_type(keyword)
                print(f"\n找到 {len(concepts)} 个 {keyword} 类型的概念 (显示前5个):")
                for i, concept in enumerate(concepts[:5], 1):
                    element = concept['element']
                    print(f"{i}. {element['name']}")
            
            elif query_type == 'analyze':
                analysis = kb.analyze_concept(keyword)
                if 'error' in analysis:
                    print(analysis['error'])
                else:
                    print(f"\n概念分析: {keyword}")
                    basic = analysis['basic_info']
                    print(f"类型: {basic['type']}")
                    print(f"余额: {basic.get('balance', 'N/A')}")
                    print(f"关系数量: 表示({analysis['relationship_counts']['presentation']}) "
                          f"计算({analysis['relationship_counts']['calculation']}) "
                          f"定义({analysis['relationship_counts']['definition']})")
            
            else:
                print(f"不支持的查询类型: {query_type}")
        
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"查询出错: {e}")
    
    print("\n感谢使用XBRL知识库!")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == '--interactive':
        interactive_query()
    else:
        demo_queries()


