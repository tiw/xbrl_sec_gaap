# MCP Tool Usage Examples

## Correct MCP Tool Call Syntax

### 1. Health Check (No parameters)
```
@taxonomy-kb health_check
```

### 2. Search Concepts
```
@taxonomy-kb search_concepts query="revenue" limit=5
@taxonomy-kb search_concepts query="assets" limit=10
@taxonomy-kb search_concepts query="liabilities" limit=3
```

### 3. Get Concept Details
```
@taxonomy-kb get_concept_details concept_id="us-gaap:Assets"
@taxonomy-kb get_concept_details concept_id="us-gaap:Revenue" include_related=true
@taxonomy-kb get_concept_details concept_id="us-gaap:Liabilities" include_hierarchy=true include_calculations=true
```

### 4. Query Relationships
```
@taxonomy-kb query_relationships concept_id="us-gaap:Assets"
@taxonomy-kb query_relationships concept_id="us-gaap:Revenue" relationship_type="summation-item"
```

### 5. Explain Concept
```
@taxonomy-kb explain_concept concept_id="us-gaap:Assets"
@taxonomy-kb explain_concept concept_id="us-gaap:Revenue"
```

### 6. Natural Language Query
```
@taxonomy-kb natural_language_query query="what is revenue?" max_results=5
@taxonomy-kb natural_language_query query="what are the components of total assets?" include_explanations=true
@taxonomy-kb natural_language_query query="explain the calculation of net income" max_results=3
```

### 7. Validate Calculation
```
@taxonomy-kb validate_calculation parent_concept="us-gaap:Assets" child_concepts="us-gaap:CurrentAssets,us-gaap:NoncurrentAssets"
```

## Common Errors and Solutions

### ❌ Error: "Unexpected keyword argument"
**Wrong:** `@taxonomy-kb/health_check random_string`
**Correct:** `@taxonomy-kb health_check`

### ❌ Error: Missing required parameters
**Wrong:** `@taxonomy-kb search_concepts`
**Correct:** `@taxonomy-kb search_concepts query="revenue"`

### ❌ Error: Invalid parameter format
**Wrong:** `@taxonomy-kb search_concepts query revenue`
**Correct:** `@taxonomy-kb search_concepts query="revenue"`

## Quick Test Commands

Try these to verify your MCP setup:

```bash
# Basic health check
@taxonomy-kb health_check

# Simple search
@taxonomy-kb search_concepts query="revenue" limit=3

# Get concept details
@taxonomy-kb get_concept_details concept_id="us-gaap:Assets"

# Natural language query
@taxonomy-kb natural_language_query query="what are assets?" max_results=5
```

## Expected Output Examples

### Health Check Response
```json
{
  "mcp_server": {
    "status": "healthy",
    "name": "Taxonomy Knowledge Base",
    "version": "0.2.0"
  },
  "taxonomy_api": {
    "status": "healthy",
    "type": "direct_python_integration",
    "response": {
      "status": "healthy",
      "database": {
        "concept_count": 17967,
        "relationship_count": 0,
        "connected": true
      }
    }
  }
}
```

### Search Response
```json
{
  "query": "revenue",
  "total_results": 3,
  "concepts": [
    {
      "id": "AccruedFeesAndOtherRevenueReceivable",
      "name": "AccruedFeesAndOtherRevenueReceivable",
      "taxonomy": "us-gaap-2025",
      "type": "string",
      "score": 0.8
    }
  ]
}
```