# 搜索API文档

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
