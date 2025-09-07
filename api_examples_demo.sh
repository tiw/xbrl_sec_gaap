#!/bin/bash
# Taxonomy Knowledge Base API - cURL Examples
# Make this file executable: chmod +x api_examples.sh


# Taxonomy Knowledge Base API - cURL Examples

## Base URL
export API_BASE="http://localhost:8000/api/v1"

## 1. Health Check
curl -X GET "$API_BASE/system/health" \
  -H "Accept: application/json"

## 2. Simple Concept Search
curl -X POST "$API_BASE/search/" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "current assets",
    "limit": 10,
    "include_suggestions": true
  }'

## 3. Agent Natural Language Query
curl -X POST "$API_BASE/agent/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the components of total assets?",
    "context": {"user_role": "analyst"},
    "max_results": 10,
    "include_explanations": true
  }'

## 4. Get Specific Concept
curl -X GET "$API_BASE/concepts/gaap:Assets" \
  -H "Accept: application/json"

## 5. List Concepts with Filters
curl -X GET "$API_BASE/concepts/?taxonomy_source=GAAP&data_type=monetary&limit=20" \
  -H "Accept: application/json"

## 6. Agent Simple Search
curl -X GET "$API_BASE/agent/search/simple?q=revenue&limit=5" \
  -H "Accept: application/json"

## 7. Concept Lookup with Details
curl -X GET "$API_BASE/agent/concept/gaap:Assets?include_related=true&include_hierarchy=true" \
  -H "Accept: application/json"

## 8. Get Concept Relationships
curl -X GET "$API_BASE/relationships/gaap:Assets" \
  -H "Accept: application/json"

## 9. Get Concept Hierarchy
curl -X GET "$API_BASE/hierarchies/gaap:Assets?max_depth=3" \
  -H "Accept: application/json"

## 10. Validate Calculation
curl -X POST "$API_BASE/calculations/validate" \
  -H "Content-Type: application/json" \
  -d '{
    "parent_concept": "gaap:Assets",
    "child_concepts": ["gaap:CurrentAssets", "gaap:NoncurrentAssets"]
  }'

## 11. Batch Concept Query
curl -X POST "$API_BASE/concepts/batch" \
  -H "Content-Type: application/json" \
  -d '{
    "concept_ids": ["gaap:Assets", "gaap:Liabilities", "gaap:Equity"],
    "include_relationships": true,
    "include_calculations": true
  }'

## 12. Batch Search
curl -X POST "$API_BASE/search/batch" \
  -H "Content-Type: application/json" \
  -d '[
    {
      "query": "current assets",
      "limit": 5,
      "include_suggestions": false
    },
    {
      "query": "revenue",
      "limit": 5,
      "include_suggestions": false
    }
  ]'

## 13. Complex Query
curl -X POST "$API_BASE/query/" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "show me the hierarchy of balance sheet assets",
    "use_cache": true
  }'

## 14. Get Search Suggestions
curl -X GET "$API_BASE/search/suggestions?q=ass&limit=10" \
  -H "Accept: application/json"

## 15. Find Similar Concepts
curl -X GET "$API_BASE/search/gaap:Assets/similar?limit=5" \
  -H "Accept: application/json"

## 16. Get System Statistics
curl -X GET "$API_BASE/system/statistics" \
  -H "Accept: application/json"

## 17. Explain Concept
curl -X GET "$API_BASE/agent/explain/concept/gaap:Assets" \
  -H "Accept: application/json"

## 18. Simple Calculation Validation
curl -X GET "$API_BASE/agent/validate/calculation?parent=gaap:Assets&children=gaap:CurrentAssets,gaap:NoncurrentAssets" \
  -H "Accept: application/json"

## 19. Get Concept Usage
curl -X GET "$API_BASE/concepts/gaap:Assets/usage" \
  -H "Accept: application/json"

## 20. Clear Cache (Admin)
curl -X POST "$API_BASE/system/cache/clear" \
  -H "Accept: application/json"

## Error Handling Examples

# Test with invalid concept ID
curl -X GET "$API_BASE/concepts/invalid:concept" \
  -H "Accept: application/json"

# Test with malformed JSON
curl -X POST "$API_BASE/search/" \
  -H "Content-Type: application/json" \
  -d '{invalid json}'

# Test with missing required fields
curl -X POST "$API_BASE/agent/query" \
  -H "Content-Type: application/json" \
  -d '{}'

## Performance Testing

# Large batch request
curl -X POST "$API_BASE/concepts/batch" \
  -H "Content-Type: application/json" \
  -d '{
    "concept_ids": [
      "gaap:Assets", "gaap:CurrentAssets", "gaap:NoncurrentAssets",
      "gaap:Cash", "gaap:AccountsReceivable", "gaap:Inventory",
      "gaap:PropertyPlantAndEquipment", "gaap:Goodwill",
      "gaap:Liabilities", "gaap:CurrentLiabilities"
    ],
    "include_relationships": true,
    "include_calculations": true
  }'

# Complex search with filters
curl -X POST "$API_BASE/search/" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "financial assets",
    "filters": {
      "taxonomy_source": "GAAP",
      "data_type": "monetary",
      "period_type": "instant"
    },
    "limit": 50,
    "include_suggestions": true
  }'
        