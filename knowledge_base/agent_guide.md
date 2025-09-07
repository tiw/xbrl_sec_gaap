# XBRL Taxonomy Knowledge Base - Agent Usage Guide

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
