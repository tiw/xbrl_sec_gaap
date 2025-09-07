#!/usr/bin/env python3
"""
XBRL 2025 GAAP and SEC Taxonomy Knowledge Base Generator

这个工具将XBRL分类法转换为适合大模型Agent使用的结构化知识库。
不使用向量数据库，而是生成精确的结构化JSON和Markdown文档。

主要功能:
1. 解析XBRL分类法的XSD和XML文件
2. 提取元素、标签、概念、层次结构
3. 生成结构化的知识库文件
4. 支持US-GAAP和SRT分类法
"""

import os
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, asdict
from collections import defaultdict
import re

# XML命名空间
NAMESPACES = {
    'xs': 'http://www.w3.org/2001/XMLSchema',
    'xbrli': 'http://www.xbrl.org/2003/instance',
    'link': 'http://www.xbrl.org/2003/linkbase',
    'xlink': 'http://www.w3.org/1999/xlink',
    'us-gaap': 'http://fasb.org/us-gaap/2025',
    'srt': 'http://fasb.org/srt/2025',
    'us-types': 'http://fasb.org/us-types/2025',
    'srt-types': 'http://fasb.org/srt-types/2025',
    'dtr-types': 'http://www.xbrl.org/dtr/type/2024-01-31',
    'xbrldt': 'http://xbrl.org/2005/xbrldt',
    'ref': 'http://www.xbrl.org/2006/ref'
}

@dataclass
class XBRLElement:
    """XBRL元素定义"""
    name: str
    id: str
    type: str
    abstract: bool
    nillable: bool
    substitution_group: str
    period_type: str
    balance: Optional[str] = None
    namespace: str = ""
    description: str = ""
    labels: Dict[str, str] = None
    references: List[Dict[str, str]] = None
    
    def __post_init__(self):
        if self.labels is None:
            self.labels = {}
        if self.references is None:
            self.references = []

@dataclass
class XBRLConcept:
    """XBRL概念 - 包含元素及其相关信息"""
    element: XBRLElement
    calculation_relationships: List[Dict[str, Any]] = None
    presentation_relationships: List[Dict[str, Any]] = None
    definition_relationships: List[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.calculation_relationships is None:
            self.calculation_relationships = []
        if self.presentation_relationships is None:
            self.presentation_relationships = []
        if self.definition_relationships is None:
            self.definition_relationships = []

@dataclass
class XBRLTaxonomy:
    """XBRL分类法"""
    name: str
    version: str
    namespace: str
    concepts: Dict[str, XBRLConcept]
    roles: Dict[str, str]
    
    def __init__(self, name: str, version: str, namespace: str):
        self.name = name
        self.version = version
        self.namespace = namespace
        self.concepts = {}
        self.roles = {}

class XBRLParser:
    """XBRL分类法解析器"""
    
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.taxonomies = {}
        
    def parse_all_taxonomies(self) -> Dict[str, XBRLTaxonomy]:
        """解析所有分类法"""
        print("开始解析XBRL分类法...")
        
        # 解析US-GAAP 2025
        us_gaap_path = self.base_path / "us-gaap-2025"
        if us_gaap_path.exists():
            print("解析US-GAAP 2025分类法...")
            self.taxonomies['us-gaap-2025'] = self._parse_taxonomy(
                us_gaap_path, "US-GAAP", "2025", "http://fasb.org/us-gaap/2025"
            )
        
        # 解析SRT 2025
        srt_path = self.base_path / "srt-2025"
        if srt_path.exists():
            print("解析SRT 2025分类法...")
            self.taxonomies['srt-2025'] = self._parse_taxonomy(
                srt_path, "SRT", "2025", "http://fasb.org/srt/2025"
            )
        
        return self.taxonomies
    
    def _parse_taxonomy(self, taxonomy_path: Path, name: str, version: str, namespace: str) -> XBRLTaxonomy:
        """解析单个分类法"""
        taxonomy = XBRLTaxonomy(name, version, namespace)
        
        # 1. 解析元素定义 (XSD文件)
        self._parse_elements(taxonomy_path, taxonomy)
        
        # 2. 解析标签 (label linkbase)
        self._parse_labels(taxonomy_path, taxonomy)
        
        # 3. 解析引用 (reference linkbase)
        self._parse_references(taxonomy_path, taxonomy)
        
        # 4. 解析表示关系 (presentation linkbase)
        self._parse_presentation(taxonomy_path, taxonomy)
        
        # 5. 解析定义关系 (definition linkbase)
        self._parse_definition(taxonomy_path, taxonomy)
        
        # 6. 解析计算关系 (calculation linkbase)
        self._parse_calculation(taxonomy_path, taxonomy)
        
        print(f"完成解析 {name} 分类法，包含 {len(taxonomy.concepts)} 个概念")
        return taxonomy
    
    def _parse_elements(self, taxonomy_path: Path, taxonomy: XBRLTaxonomy):
        """解析元素定义"""
        elts_path = taxonomy_path / "elts"
        
        # 查找主要的schema文件
        for schema_file in elts_path.glob("*.xsd"):
            if any(pattern in schema_file.name for pattern in [
                taxonomy.name.lower().replace("-", "-"),
                f"{taxonomy.name.lower()}-2025.xsd",
                f"{taxonomy.name.lower().split('-')[0]}-2025.xsd"
            ]):
                print(f"解析schema文件: {schema_file}")
                self._parse_schema_file(schema_file, taxonomy)
    
    def _parse_schema_file(self, schema_file: Path, taxonomy: XBRLTaxonomy):
        """解析XSD schema文件"""
        try:
            tree = ET.parse(schema_file)
            root = tree.getroot()
            
            # 解析xs:element定义
            for element in root.findall('.//xs:element', NAMESPACES):
                xbrl_element = self._parse_element_definition(element, taxonomy.namespace)
                if xbrl_element:
                    concept = XBRLConcept(xbrl_element)
                    taxonomy.concepts[xbrl_element.name] = concept
                    
        except ET.ParseError as e:
            print(f"解析文件 {schema_file} 时出错: {e}")
        except Exception as e:
            print(f"处理文件 {schema_file} 时出错: {e}")
    
    def _parse_element_definition(self, element, namespace: str) -> Optional[XBRLElement]:
        """解析单个元素定义"""
        name = element.get('name')
        if not name:
            return None
            
        return XBRLElement(
            name=name,
            id=element.get('id', ''),
            type=element.get('type', ''),
            abstract=element.get('abstract', 'false').lower() == 'true',
            nillable=element.get('nillable', 'false').lower() == 'true',
            substitution_group=element.get('substitutionGroup', ''),
            period_type=element.get('{http://www.xbrl.org/2003/instance}periodType', ''),
            balance=element.get('{http://www.xbrl.org/2003/instance}balance'),
            namespace=namespace
        )
    
    def _parse_labels(self, taxonomy_path: Path, taxonomy: XBRLTaxonomy):
        """解析标签linkbase"""
        elts_path = taxonomy_path / "elts"
        
        for label_file in elts_path.glob("*-lab-*.xml"):
            print(f"解析标签文件: {label_file}")
            self._parse_label_file(label_file, taxonomy)
    
    def _parse_label_file(self, label_file: Path, taxonomy: XBRLTaxonomy):
        """解析单个标签文件"""
        try:
            tree = ET.parse(label_file)
            root = tree.getroot()
            
            # 找到所有labelLink
            for label_link in root.findall('.//link:labelLink', NAMESPACES):
                self._parse_label_link(label_link, taxonomy)
                
        except ET.ParseError as e:
            print(f"解析标签文件 {label_file} 时出错: {e}")
        except Exception as e:
            print(f"处理标签文件 {label_file} 时出错: {e}")
    
    def _parse_label_link(self, label_link, taxonomy: XBRLTaxonomy):
        """解析labelLink"""
        # 构建locator映射
        locators = {}
        for loc in label_link.findall('.//link:loc', NAMESPACES):
            label = loc.get('{http://www.w3.org/1999/xlink}label')
            href = loc.get('{http://www.w3.org/1999/xlink}href')
            if href and '#' in href:
                element_name = href.split('#')[-1]
                # 移除命名空间前缀
                if '_' in element_name:
                    element_name = element_name.split('_', 1)[1]
                locators[label] = element_name
        
        # 构建标签映射
        labels = {}
        for label in label_link.findall('.//link:label', NAMESPACES):
            label_id = label.get('{http://www.w3.org/1999/xlink}label')
            role = label.get('{http://www.w3.org/1999/xlink}role', 'standard')
            lang = label.get('{http://www.w3.org/XML/1998/namespace}lang', 'en-US')
            text = label.text if label.text else ''
            labels[label_id] = {'role': role, 'lang': lang, 'text': text}
        
        # 连接locator和label
        for arc in label_link.findall('.//link:labelArc', NAMESPACES):
            from_label = arc.get('{http://www.w3.org/1999/xlink}from')
            to_label = arc.get('{http://www.w3.org/1999/xlink}to')
            
            if from_label in locators and to_label in labels:
                element_name = locators[from_label]
                label_info = labels[to_label]
                
                if element_name in taxonomy.concepts:
                    concept = taxonomy.concepts[element_name]
                    role_key = self._extract_role_name(label_info['role'])
                    concept.element.labels[role_key] = label_info['text']
    
    def _parse_references(self, taxonomy_path: Path, taxonomy: XBRLTaxonomy):
        """解析引用linkbase"""
        elts_path = taxonomy_path / "elts"
        
        for ref_file in elts_path.glob("*-ref-*.xml"):
            print(f"解析引用文件: {ref_file}")
            self._parse_reference_file(ref_file, taxonomy)
    
    def _parse_reference_file(self, ref_file: Path, taxonomy: XBRLTaxonomy):
        """解析单个引用文件"""
        try:
            tree = ET.parse(ref_file)
            root = tree.getroot()
            
            for ref_link in root.findall('.//link:referenceLink', NAMESPACES):
                self._parse_reference_link(ref_link, taxonomy)
                
        except ET.ParseError as e:
            print(f"解析引用文件 {ref_file} 时出错: {e}")
        except Exception as e:
            print(f"处理引用文件 {ref_file} 时出错: {e}")
    
    def _parse_reference_link(self, ref_link, taxonomy: XBRLTaxonomy):
        """解析referenceLink"""
        # 构建locator映射
        locators = {}
        for loc in ref_link.findall('.//link:loc', NAMESPACES):
            label = loc.get('{http://www.w3.org/1999/xlink}label')
            href = loc.get('{http://www.w3.org/1999/xlink}href')
            if href and '#' in href:
                element_name = href.split('#')[-1]
                if '_' in element_name:
                    element_name = element_name.split('_', 1)[1]
                locators[label] = element_name
        
        # 构建引用映射
        references = {}
        for reference in ref_link.findall('.//link:reference', NAMESPACES):
            ref_id = reference.get('{http://www.w3.org/1999/xlink}label')
            ref_data = {}
            
            # 提取引用部分
            for child in reference:
                if child.tag.startswith('{http://www.xbrl.org/2006/ref}'):
                    part_name = child.tag.split('}')[1]
                    ref_data[part_name] = child.text if child.text else ''
            
            references[ref_id] = ref_data
        
        # 连接locator和reference
        for arc in ref_link.findall('.//link:referenceArc', NAMESPACES):
            from_label = arc.get('{http://www.w3.org/1999/xlink}from')
            to_label = arc.get('{http://www.w3.org/1999/xlink}to')
            
            if from_label in locators and to_label in references:
                element_name = locators[from_label]
                ref_info = references[to_label]
                
                if element_name in taxonomy.concepts:
                    concept = taxonomy.concepts[element_name]
                    concept.element.references.append(ref_info)
    
    def _parse_presentation(self, taxonomy_path: Path, taxonomy: XBRLTaxonomy):
        """解析表示linkbase"""
        # 解析主要表示文件和特定主题的表示文件
        self._parse_linkbase_files(taxonomy_path, "*-pre-*.xml", taxonomy, "presentation")
    
    def _parse_definition(self, taxonomy_path: Path, taxonomy: XBRLTaxonomy):
        """解析定义linkbase"""
        self._parse_linkbase_files(taxonomy_path, "*-def-*.xml", taxonomy, "definition")
    
    def _parse_calculation(self, taxonomy_path: Path, taxonomy: XBRLTaxonomy):
        """解析计算linkbase"""
        self._parse_linkbase_files(taxonomy_path, "*-cal-*.xml", taxonomy, "calculation")
    
    def _parse_linkbase_files(self, taxonomy_path: Path, pattern: str, taxonomy: XBRLTaxonomy, linkbase_type: str):
        """解析linkbase文件的通用方法"""
        # 解析elts目录中的文件
        elts_path = taxonomy_path / "elts"
        for file in elts_path.glob(pattern):
            self._parse_linkbase_file(file, taxonomy, linkbase_type)
        
        # 解析dis目录中的文件
        dis_path = taxonomy_path / "dis"
        if dis_path.exists():
            for file in dis_path.glob(pattern):
                self._parse_linkbase_file(file, taxonomy, linkbase_type)
    
    def _parse_linkbase_file(self, file: Path, taxonomy: XBRLTaxonomy, linkbase_type: str):
        """解析linkbase文件"""
        try:
            tree = ET.parse(file)
            root = tree.getroot()
            
            if linkbase_type == "presentation":
                for link in root.findall('.//link:presentationLink', NAMESPACES):
                    self._parse_presentation_link(link, taxonomy)
            elif linkbase_type == "definition":
                for link in root.findall('.//link:definitionLink', NAMESPACES):
                    self._parse_definition_link(link, taxonomy)
            elif linkbase_type == "calculation":
                for link in root.findall('.//link:calculationLink', NAMESPACES):
                    self._parse_calculation_link(link, taxonomy)
                    
        except ET.ParseError as e:
            print(f"解析{linkbase_type}文件 {file} 时出错: {e}")
        except Exception as e:
            print(f"处理{linkbase_type}文件 {file} 时出错: {e}")
    
    def _parse_presentation_link(self, pres_link, taxonomy: XBRLTaxonomy):
        """解析presentationLink"""
        role = pres_link.get('{http://www.w3.org/1999/xlink}role')
        if role:
            taxonomy.roles[role] = self._extract_role_name(role)
        
        # 构建关系
        self._parse_linkbase_relationships(pres_link, taxonomy, "presentation")
    
    def _parse_definition_link(self, def_link, taxonomy: XBRLTaxonomy):
        """解析definitionLink"""
        role = def_link.get('{http://www.w3.org/1999/xlink}role')
        if role:
            taxonomy.roles[role] = self._extract_role_name(role)
        
        self._parse_linkbase_relationships(def_link, taxonomy, "definition")
    
    def _parse_calculation_link(self, calc_link, taxonomy: XBRLTaxonomy):
        """解析calculationLink"""
        role = calc_link.get('{http://www.w3.org/1999/xlink}role')
        if role:
            taxonomy.roles[role] = self._extract_role_name(role)
        
        self._parse_linkbase_relationships(calc_link, taxonomy, "calculation")
    
    def _parse_linkbase_relationships(self, link, taxonomy: XBRLTaxonomy, relationship_type: str):
        """解析linkbase关系的通用方法"""
        # 构建locator映射
        locators = {}
        for loc in link.findall('.//link:loc', NAMESPACES):
            label = loc.get('{http://www.w3.org/1999/xlink}label')
            href = loc.get('{http://www.w3.org/1999/xlink}href')
            if href and '#' in href:
                element_name = href.split('#')[-1]
                if '_' in element_name:
                    element_name = element_name.split('_', 1)[1]
                locators[label] = element_name
        
        # 解析弧关系
        arc_tag = f"link:{relationship_type}Arc"
        for arc in link.findall(f'.//{arc_tag}', NAMESPACES):
            from_label = arc.get('{http://www.w3.org/1999/xlink}from')
            to_label = arc.get('{http://www.w3.org/1999/xlink}to')
            order = arc.get('order', '1.0')
            weight = arc.get('weight', '1.0') if relationship_type == "calculation" else None
            
            if from_label in locators and to_label in locators:
                from_element = locators[from_label]
                to_element = locators[to_label]
                
                relationship = {
                    'from': from_element,
                    'to': to_element,
                    'order': float(order),
                    'role': link.get('{http://www.w3.org/1999/xlink}role', '')
                }
                
                if weight is not None:
                    relationship['weight'] = float(weight)
                
                # 添加关系到对应概念
                if from_element in taxonomy.concepts:
                    concept = taxonomy.concepts[from_element]
                    if relationship_type == "presentation":
                        concept.presentation_relationships.append(relationship)
                    elif relationship_type == "definition":
                        concept.definition_relationships.append(relationship)
                    elif relationship_type == "calculation":
                        concept.calculation_relationships.append(relationship)
    
    def _extract_role_name(self, role_uri: str) -> str:
        """从角色URI中提取角色名称"""
        if '/' in role_uri:
            return role_uri.split('/')[-1]
        return role_uri

class KnowledgeBaseGenerator:
    """知识库生成器"""
    
    def __init__(self, taxonomies: Dict[str, XBRLTaxonomy], output_dir: str):
        self.taxonomies = taxonomies
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
    
    def generate_all(self):
        """生成所有知识库文件"""
        print("生成知识库文件...")
        
        # 1. 生成主索引文件
        self._generate_index()
        
        # 2. 为每个分类法生成详细文件
        for tax_name, taxonomy in self.taxonomies.items():
            self._generate_taxonomy_files(tax_name, taxonomy)
        
        # 3. 生成交叉索引和搜索文件
        self._generate_search_indices()
        
        # 4. 生成Agent使用指南
        self._generate_agent_guide()
        
        print(f"知识库生成完成，输出目录: {self.output_dir}")
    
    def _generate_index(self):
        """生成主索引文件"""
        index = {
            "version": "2025",
            "generated_date": "2025",
            "description": "XBRL 2025 GAAP and SEC Reporting Taxonomy Knowledge Base",
            "taxonomies": {},
            "statistics": {}
        }
        
        for tax_name, taxonomy in self.taxonomies.items():
            index["taxonomies"][tax_name] = {
                "name": taxonomy.name,
                "version": taxonomy.version,
                "namespace": taxonomy.namespace,
                "concept_count": len(taxonomy.concepts),
                "role_count": len(taxonomy.roles)
            }
            
            # 统计信息
            stats = self._calculate_statistics(taxonomy)
            index["statistics"][tax_name] = stats
        
        # 保存JSON索引
        with open(self.output_dir / "index.json", 'w', encoding='utf-8') as f:
            json.dump(index, f, indent=2, ensure_ascii=False)
        
        # 生成Markdown索引
        self._generate_markdown_index(index)
    
    def _generate_markdown_index(self, index: Dict[str, Any]):
        """生成Markdown格式的索引"""
        md_content = """# XBRL 2025 Financial Reporting Taxonomy Knowledge Base

这是一个为大模型Agent设计的XBRL分类法知识库，包含2025年版本的US-GAAP和SEC报告分类法。

## 分类法概览

"""
        
        for tax_name, tax_info in index["taxonomies"].items():
            md_content += f"""### {tax_info['name']} {tax_info['version']}

- **命名空间**: `{tax_info['namespace']}`
- **概念数量**: {tax_info['concept_count']:,}
- **角色数量**: {tax_info['role_count']:,}
- **详细文件**: [`{tax_name}.json`](./{tax_name}.json)

"""
        
        md_content += """## 文件结构

```
knowledge_base/
├── index.json                 # 主索引文件
├── index.md                  # 本文件
├── us-gaap-2025.json         # US-GAAP 2025 完整数据
├── srt-2025.json             # SRT 2025 完整数据
├── concepts/                 # 按主题分类的概念
├── search/                   # 搜索索引文件
└── agent_guide.md           # Agent使用指南
```

## 使用方法

1. 查看 [`agent_guide.md`](./agent_guide.md) 了解如何使用这个知识库
2. 使用 `search/` 目录中的索引文件快速查找概念
3. 通过主题浏览 `concepts/` 目录中的结构化数据

## 数据结构

每个概念包含以下信息:
- 元素定义 (名称、类型、属性)
- 多语言标签
- 权威引用 (GAAP条目、法规等)
- 层次关系 (表示、定义、计算)
- 业务语义

## 统计信息

"""
        
        for tax_name, stats in index["statistics"].items():
            md_content += f"""### {tax_name.upper()}

- **抽象概念**: {stats.get('abstract_count', 0):,}
- **具体概念**: {stats.get('concrete_count', 0):,}
- **货币类型**: {stats.get('monetary_count', 0):,}
- **文本类型**: {stats.get('text_count', 0):,}
- **表示关系**: {stats.get('presentation_relationships', 0):,}
- **计算关系**: {stats.get('calculation_relationships', 0):,}

"""
        
        with open(self.output_dir / "index.md", 'w', encoding='utf-8') as f:
            f.write(md_content)
    
    def _calculate_statistics(self, taxonomy: XBRLTaxonomy) -> Dict[str, int]:
        """计算分类法统计信息"""
        stats = {
            'abstract_count': 0,
            'concrete_count': 0,
            'monetary_count': 0,
            'text_count': 0,
            'presentation_relationships': 0,
            'calculation_relationships': 0,
            'definition_relationships': 0
        }
        
        for concept in taxonomy.concepts.values():
            element = concept.element
            
            if element.abstract:
                stats['abstract_count'] += 1
            else:
                stats['concrete_count'] += 1
            
            if 'monetary' in element.type.lower():
                stats['monetary_count'] += 1
            elif 'text' in element.type.lower():
                stats['text_count'] += 1
            
            stats['presentation_relationships'] += len(concept.presentation_relationships)
            stats['calculation_relationships'] += len(concept.calculation_relationships)
            stats['definition_relationships'] += len(concept.definition_relationships)
        
        return stats
    
    def _generate_taxonomy_files(self, tax_name: str, taxonomy: XBRLTaxonomy):
        """为单个分类法生成文件"""
        print(f"生成 {tax_name} 分类法文件...")
        
        # 转换为可序列化的格式
        taxonomy_data = {
            'name': taxonomy.name,
            'version': taxonomy.version,
            'namespace': taxonomy.namespace,
            'roles': taxonomy.roles,
            'concepts': {}
        }
        
        for name, concept in taxonomy.concepts.items():
            taxonomy_data['concepts'][name] = {
                'element': asdict(concept.element),
                'presentation_relationships': concept.presentation_relationships,
                'calculation_relationships': concept.calculation_relationships,
                'definition_relationships': concept.definition_relationships
            }
        
        # 保存完整的JSON文件
        output_file = self.output_dir / f"{tax_name}.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(taxonomy_data, f, indent=2, ensure_ascii=False)
        
        # 生成按主题分类的文件
        self._generate_thematic_files(tax_name, taxonomy)
    
    def _generate_thematic_files(self, tax_name: str, taxonomy: XBRLTaxonomy):
        """按主题生成分类文件"""
        concepts_dir = self.output_dir / "concepts" / tax_name
        concepts_dir.mkdir(parents=True, exist_ok=True)
        
        # 按前缀分组概念
        theme_groups = defaultdict(list)
        
        for name, concept in taxonomy.concepts.items():
            # 根据概念名称确定主题
            theme = self._determine_theme(name, concept)
            theme_groups[theme].append((name, concept))
        
        # 为每个主题生成文件
        for theme, concepts in theme_groups.items():
            theme_file = concepts_dir / f"{theme}.json"
            
            theme_data = {
                'theme': theme,
                'taxonomy': tax_name,
                'concept_count': len(concepts),
                'concepts': {}
            }
            
            for name, concept in concepts:
                theme_data['concepts'][name] = {
                    'element': asdict(concept.element),
                    'presentation_relationships': concept.presentation_relationships,
                    'calculation_relationships': concept.calculation_relationships,
                    'definition_relationships': concept.definition_relationships
                }
            
            with open(theme_file, 'w', encoding='utf-8') as f:
                json.dump(theme_data, f, indent=2, ensure_ascii=False)
    
    def _determine_theme(self, name: str, concept: XBRLConcept) -> str:
        """根据概念名称和属性确定主题"""
        name_lower = name.lower()
        
        # 定义主题关键词
        themes = {
            'cash': ['cash', 'cashequivalent', 'cashflow'],
            'revenue': ['revenue', 'sales', 'income'],
            'assets': ['asset', 'investment', 'property', 'inventory'],
            'liabilities': ['liability', 'payable', 'debt', 'loan'],
            'equity': ['equity', 'stock', 'share', 'capital'],
            'expenses': ['expense', 'cost', 'depreciation', 'amortization'],
            'tax': ['tax', 'deferred', 'provision'],
            'disclosure': ['disclosure', 'textblock', 'policy'],
            'segment': ['segment', 'geographic', 'business'],
            'financial_instruments': ['derivative', 'fair', 'value', 'instrument'],
            'employee': ['employee', 'pension', 'benefit', 'compensation'],
            'lease': ['lease', 'rent', 'operating', 'finance'],
            'acquisition': ['acquisition', 'merger', 'business', 'combination'],
            'other': []
        }
        
        for theme, keywords in themes.items():
            if any(keyword in name_lower for keyword in keywords):
                return theme
        
        return 'other'
    
    def _generate_search_indices(self):
        """生成搜索索引文件"""
        search_dir = self.output_dir / "search"
        search_dir.mkdir(exist_ok=True)
        
        print("生成搜索索引...")
        
        # 1. 名称索引
        name_index = {}
        
        # 2. 标签索引  
        label_index = {}
        
        # 3. 类型索引
        type_index = defaultdict(list)
        
        for tax_name, taxonomy in self.taxonomies.items():
            for concept_name, concept in taxonomy.concepts.items():
                element = concept.element
                
                # 名称索引
                name_index[concept_name] = {
                    'taxonomy': tax_name,
                    'type': element.type,
                    'abstract': element.abstract,
                    'namespace': element.namespace
                }
                
                # 标签索引
                for role, label in element.labels.items():
                    if label:
                        label_key = label.lower()
                        if label_key not in label_index:
                            label_index[label_key] = []
                        label_index[label_key].append({
                            'concept': concept_name,
                            'taxonomy': tax_name,
                            'role': role
                        })
                
                # 类型索引
                type_index[element.type].append({
                    'concept': concept_name,
                    'taxonomy': tax_name
                })
        
        # 保存索引文件
        with open(search_dir / "name_index.json", 'w', encoding='utf-8') as f:
            json.dump(name_index, f, indent=2, ensure_ascii=False)
        
        with open(search_dir / "label_index.json", 'w', encoding='utf-8') as f:
            json.dump(label_index, f, indent=2, ensure_ascii=False)
        
        with open(search_dir / "type_index.json", 'w', encoding='utf-8') as f:
            json.dump(dict(type_index), f, indent=2, ensure_ascii=False)
        
        # 生成搜索API说明
        self._generate_search_api_doc(search_dir)
    
    def _generate_search_api_doc(self, search_dir: Path):
        """生成搜索API文档"""
        api_doc = """# 搜索API文档

这个目录包含预构建的搜索索引，可以快速查找XBRL概念。

## 索引文件

### name_index.json
按概念名称索引，支持精确匹配查找。

```json
{
  "ConceptName": {
    "taxonomy": "us-gaap-2025",
    "type": "xbrli:monetaryItemType",
    "abstract": false,
    "namespace": "http://fasb.org/us-gaap/2025"
  }
}
```

### label_index.json  
按标签文本索引，支持模糊匹配查找。

```json
{
  "cash and cash equivalents": [
    {
      "concept": "CashAndCashEquivalentsAtCarryingValue",
      "taxonomy": "us-gaap-2025", 
      "role": "label"
    }
  ]
}
```

### type_index.json
按数据类型索引，快速找到相同类型的概念。

```json
{
  "xbrli:monetaryItemType": [
    {
      "concept": "Assets",
      "taxonomy": "us-gaap-2025"
    }
  ]
}
```

## 使用示例

### Python示例

```python
import json

# 加载索引
with open('search/name_index.json') as f:
    name_index = json.load(f)

# 查找概念
concept_info = name_index.get('Assets')
if concept_info:
    print(f"Found in taxonomy: {concept_info['taxonomy']}")

# 标签搜索
with open('search/label_index.json') as f:
    label_index = json.load(f)

results = label_index.get('total assets', [])
for result in results:
    print(f"Concept: {result['concept']}")
```

### 查询策略

1. **精确查找**: 使用name_index按概念名称查找
2. **语义查找**: 使用label_index按业务术语查找  
3. **类型查找**: 使用type_index按数据类型分组查找
4. **组合查找**: 结合多个索引进行复杂查询

### 常用查询模式

- 找到所有货币类型的概念
- 查找包含特定关键词的标签
- 获取某个分类法中的所有抽象概念
- 查找具有特定业务含义的概念
"""
        
        with open(search_dir / "README.md", 'w', encoding='utf-8') as f:
            f.write(api_doc)
    
    def _generate_agent_guide(self):
        """生成Agent使用指南"""
        guide_content = """# XBRL Taxonomy Knowledge Base - Agent Usage Guide

这是一个为大模型Agent设计的XBRL分类法知识库使用指南。

## 概述

本知识库包含2025年版本的US-GAAP和SEC报告分类法(SRT)的完整信息，经过结构化处理，便于AI系统理解和使用。

## 核心概念

### XBRL元素(Element)
每个XBRL元素代表一个财务报告概念，包含：
- **名称**: 标准化的概念名称
- **类型**: 数据类型(货币、文本、百分比等)
- **属性**: 抽象性、时期类型、借贷方向等
- **标签**: 多种角色的人类可读标签
- **引用**: 指向GAAP条目和法规的权威引用

### 关系类型
- **表示关系**: 定义财务报表中的层次结构和显示顺序
- **计算关系**: 定义数值计算规则(如资产=负债+权益)
- **定义关系**: 定义维度和成员关系

## 文件结构导航

```
knowledge_base/
├── index.json              # 快速概览和统计
├── us-gaap-2025.json       # US-GAAP完整数据
├── srt-2025.json           # SRT完整数据  
├── concepts/               # 按主题分类
│   ├── us-gaap-2025/
│   │   ├── assets.json
│   │   ├── revenue.json
│   │   └── ...
│   └── srt-2025/
└── search/                 # 预建索引
    ├── name_index.json
    ├── label_index.json
    └── type_index.json
```

## 使用场景和策略

### 1. 概念查找
**场景**: 用户询问特定财务概念
**策略**: 
1. 优先使用search/name_index.json进行精确匹配
2. 使用search/label_index.json进行语义匹配
3. 查看concepts/目录中的主题分类

**示例**: 
```
用户: "什么是现金和现金等价物?"
步骤:
1. 在label_index.json中搜索"cash and cash equivalents"
2. 找到CashAndCashEquivalentsAtCarryingValue概念
3. 从主数据文件获取完整定义和引用
```

### 2. 层次关系分析
**场景**: 理解财务报表结构
**策略**: 使用presentation_relationships追踪父子关系

**示例**:
```
用户: "资产负债表的结构是什么?"
步骤:
1. 查找BalanceSheetAbstract概念
2. 遍历其presentation_relationships
3. 按order排序构建层次树
```

### 3. 计算验证
**场景**: 验证财务数据的计算逻辑
**策略**: 使用calculation_relationships检查公式

**示例**:
```
用户: "如何计算总资产?"
步骤:
1. 查找Assets概念的calculation_relationships
2. 找到所有weight为正数的子项
3. 构建计算公式
```

### 4. 合规性检查
**场景**: 确认报告要求和披露规则
**策略**: 检查元素的references字段

**示例**:
```
用户: "收入确认的GAAP要求是什么?"
步骤:
1. 查找Revenue相关概念
2. 检查references字段中的ASC引用
3. 提供权威出处
```

## 数据格式说明

### 元素结构
```json
{
  "element": {
    "name": "Assets",
    "type": "xbrli:monetaryItemType",
    "abstract": false,
    "period_type": "instant",
    "balance": "debit",
    "labels": {
      "label": "Assets",
      "documentation": "Sum of the carrying amounts..."
    },
    "references": [
      {
        "Name": "Accounting Standards Codification",
        "Number": "210",
        "Section": "10"
      }
    ]
  }
}
```

### 关系结构
```json
{
  "presentation_relationships": [
    {
      "from": "Assets",
      "to": "CurrentAssets", 
      "order": 1.0,
      "role": "http://fasb.org/us-gaap/role/statement/StatementOfFinancialPositionClassified"
    }
  ]
}
```

## 最佳实践

### 1. 性能优化
- 优先使用索引文件进行查找
- 按需加载主题分类文件
- 缓存常用查询结果

### 2. 准确性保证
- 始终检查namespace确认分类法来源
- 优先使用official标签而非其他角色
- 验证引用的权威性

### 3. 用户体验
- 提供多级别的信息详细度
- 包含实际示例和使用场景
- 解释专业术语和缩写

## 常见查询模式

### 查找同类概念
```python
# 查找所有货币类型概念
monetary_concepts = type_index.get('xbrli:monetaryItemType', [])
```

### 构建财务报表骨架
```python
# 获取资产负债表结构
def get_balance_sheet_structure():
    concept = get_concept('BalanceSheetAbstract')
    return build_hierarchy(concept.presentation_relationships)
```

### 验证计算关系
```python
# 检查计算一致性
def validate_calculation(parent_concept):
    relationships = concept.calculation_relationships
    return sum(r['weight'] for r in relationships if r['weight'] > 0)
```

## 错误处理

### 概念不存在
- 提供相似概念建议
- 检查拼写和命名变化
- 考虑不同分类法(US-GAAP vs SRT)

### 关系缺失
- 某些概念可能没有所有类型的关系
- 提供替代的查找路径
- 说明数据限制

### 版本差异
- 明确指出这是2025版本数据
- 提醒可能的年度更新
- 建议验证最新版本

## 扩展建议

1. **多语言支持**: 目前主要是英文标签
2. **行业扩展**: 可添加特定行业的扩展分类法
3. **实例数据**: 结合实际公司报告数据
4. **可视化**: 生成关系图和层次图
5. **API接口**: 提供RESTful查询接口

这个知识库为Agent提供了全面、准确、结构化的XBRL分类法信息，支持各种财务报告相关的查询和分析任务。
"""
        
        with open(self.output_dir / "agent_guide.md", 'w', encoding='utf-8') as f:
            f.write(guide_content)

def main():
    """主函数"""
    base_path = "/Users/tingwang/work/xbrl_sec_gaap"
    output_path = "/Users/tingwang/work/xbrl_sec_gaap/knowledge_base"
    
    print("XBRL 2025 分类法知识库生成器")
    print("=" * 50)
    
    # 1. 解析分类法
    parser = XBRLParser(base_path)
    taxonomies = parser.parse_all_taxonomies()
    
    if not taxonomies:
        print("错误: 未找到任何分类法数据")
        return
    
    # 2. 生成知识库
    generator = KnowledgeBaseGenerator(taxonomies, output_path)
    generator.generate_all()
    
    print("\n知识库生成成功!")
    print(f"输出目录: {output_path}")
    print("\n生成的文件:")
    print("- index.json/md: 主索引和概览")
    print("- {taxonomy}.json: 完整分类法数据")
    print("- concepts/: 按主题分类的概念")
    print("- search/: 搜索索引文件")
    print("- agent_guide.md: Agent使用指南")

if __name__ == "__main__":
    main()


