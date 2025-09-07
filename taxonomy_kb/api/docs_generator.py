"""API documentation generator."""

import json
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime

from ..core.logging_config import LoggerMixin


class APIDocsGenerator(LoggerMixin):
    """Generates comprehensive API documentation."""
    
    def __init__(self):
        """Initialize the documentation generator."""
        self.examples = self._load_examples()
        self.base_url = "http://localhost:8001/api/v1"
    
    def generate_agent_guide(self) -> str:
        """Generate a comprehensive guide for LLM agents."""
        guide = """
# Taxonomy Knowledge Base API - Agent Guide

## Overview

This API provides access to GAAP and SRT taxonomy data optimized for Large Language Model Agents.
The API offers both simple and complex query capabilities with structured responses.

## Base URL
```
http://localhost:8000/api/v1
```

## Authentication
Currently no authentication required. Future versions will support API keys.

## Core Endpoints for Agents

### 1. Simple Concept Search
```http
GET /agent/search/simple?q={query}&limit={limit}
```

**Use Case**: Quick concept lookup
**Example**: `GET /agent/search/simple?q=assets&limit=5`

**Response**:
```json
{
  "query": "assets",
  "results": [
    {
      "id": "gaap:Assets",
      "name": "Assets",
      "description": "Assets",
      "type": "monetary",
      "taxonomy": "GAAP",
      "score": 0.95
    }
  ],
  "total": 1
}
```

### 2. Natural Language Query
```http
POST /agent/query
```

**Use Case**: Complex questions requiring analysis
**Example Request**:
```json
{
  "query": "What are the components of total assets?",
  "context": {"user_role": "analyst"},
  "max_results": 10,
  "include_explanations": true
}
```

**Response**:
```json
{
  "answer": "Total assets consists of current assets and noncurrent assets...",
  "concepts": [...],
  "relationships": [...],
  "calculations": [...],
  "explanation": "This information comes from...",
  "confidence": 0.95,
  "sources": ["gaap:Assets", "gaap:CurrentAssets"]
}
```

### 3. Concept Lookup
```http
GET /agent/concept/{concept_id}?include_related=true&include_hierarchy=true
```

**Use Case**: Detailed concept information
**Example**: `GET /agent/concept/gaap:Assets?include_related=true`

### 4. Calculation Validation
```http
GET /agent/validate/calculation?parent={parent}&children={children}
```

**Use Case**: Verify calculation relationships
**Example**: `GET /agent/validate/calculation?parent=gaap:Assets&children=gaap:CurrentAssets,gaap:NoncurrentAssets`

## Query Types Supported

### Concept Search Queries
- "find current assets"
- "show me GAAP monetary concepts"
- "list all revenue concepts"

### Hierarchy Queries
- "show children of assets"
- "what is the hierarchy of income statement"
- "show me the structure of balance sheet"

### Calculation Queries
- "what are the components of total assets"
- "how is net income calculated"
- "show me the calculation for total revenue"

### Relationship Queries
- "what is related to assets"
- "show me concepts connected to revenue"
- "find relationships for cash flow"

## Response Formats

All responses include:
- **Structured Data**: Concepts, relationships, calculations
- **Metadata**: Query information, timing, confidence scores
- **Human-Readable**: Summaries and explanations
- **Source References**: Traceable to original taxonomy

## Error Handling

The API uses standard HTTP status codes:
- `200`: Success
- `400`: Bad Request (invalid query)
- `404`: Not Found (concept not found)
- `500`: Internal Server Error

Error responses include:
```json
{
  "error": "Error description",
  "detail": "Detailed error information",
  "error_code": "ERROR_CODE",
  "timestamp": "2025-01-31T12:00:00Z"
}
```

## Performance Considerations

- **Caching**: Results are cached for improved performance
- **Batch Operations**: Use batch endpoints for multiple concepts
- **Pagination**: Large result sets are paginated
- **Rate Limiting**: Future versions will include rate limiting

## Best Practices for Agents

1. **Use Simple Search** for basic concept lookup
2. **Use Natural Language Query** for complex analysis
3. **Cache Results** when possible to reduce API calls
4. **Include Context** in queries for better results
5. **Check Confidence Scores** to assess result quality
6. **Use Batch Operations** for multiple concepts

## Example Agent Workflows

### Workflow 1: Understanding a Financial Concept
```python
# Step 1: Search for the concept
response = requests.get(f"{base_url}/agent/search/simple?q=goodwill")
concept_id = response.json()["results"][0]["id"]

# Step 2: Get detailed information
response = requests.get(f"{base_url}/agent/concept/{concept_id}?include_related=true")
concept_info = response.json()

# Step 3: Get explanation
response = requests.get(f"{base_url}/agent/explain/concept/{concept_id}")
explanation = response.json()["explanation"]
```

### Workflow 2: Validating Financial Calculations
```python
# Step 1: Find the parent concept
response = requests.get(f"{base_url}/agent/search/simple?q=total assets")
parent_id = response.json()["results"][0]["id"]

# Step 2: Get calculation rules
response = requests.get(f"{base_url}/calculations/{parent_id}")
calc_rules = response.json()

# Step 3: Validate specific calculation
children = ",".join(calc_rules[0]["child_concepts"])
response = requests.get(f"{base_url}/agent/validate/calculation?parent={parent_id}&children={children}")
validation = response.json()
```

### Workflow 3: Exploring Concept Relationships
```python
# Step 1: Find the concept
response = requests.get(f"{base_url}/agent/search/simple?q=revenue")
concept_id = response.json()["results"][0]["id"]

# Step 2: Get related concepts
response = requests.get(f"{base_url}/relationships/{concept_id}/related")
related = response.json()

# Step 3: Get hierarchy
response = requests.get(f"{base_url}/hierarchies/{concept_id}")
hierarchy = response.json()
```

## Troubleshooting

### Common Issues

1. **Empty Results**: Check spelling and try broader terms
2. **Low Confidence**: Query may be ambiguous, try more specific terms
3. **Timeout**: Large queries may take time, consider using filters
4. **Cache Issues**: Clear cache using `/system/cache/clear`

### Debug Information

Use the `/query/explain` endpoint to understand how queries are interpreted:
```http
GET /query/explain?q=your query here
```

This returns detailed information about query parsing and execution.
"""
        return guide
    
    def generate_openapi_examples(self) -> Dict[str, Any]:
        """Generate comprehensive OpenAPI examples."""
        examples = {
            "concept_search": {
                "summary": "Search for assets",
                "value": {
                    "query": "current assets",
                    "filters": {"taxonomy_source": "GAAP"},
                    "limit": 10
                }
            },
            "hierarchy_query": {
                "summary": "Get asset hierarchy",
                "value": {
                    "query": "show children of assets",
                    "use_cache": True
                }
            },
            "calculation_query": {
                "summary": "Asset calculation components",
                "value": {
                    "query": "what are the components of total assets",
                    "use_cache": True
                }
            },
            "agent_query": {
                "summary": "Agent question about revenue",
                "value": {
                    "query": "What is revenue and how is it typically calculated?",
                    "context": {"user_role": "financial_analyst"},
                    "max_results": 5,
                    "include_explanations": True
                }
            }
        }
        
        return examples
    
    def generate_postman_collection(self) -> Dict[str, Any]:
        """Generate Postman collection for API testing."""
        collection = {
            "info": {
                "name": "Taxonomy Knowledge Base API",
                "description": "Collection for testing Taxonomy KB API",
                "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
            },
            "variable": [
                {
                    "key": "baseUrl",
                    "value": "http://localhost:8000/api/v1",
                    "type": "string"
                }
            ],
            "item": [
                {
                    "name": "Concepts",
                    "item": [
                        {
                            "name": "Get Concept",
                            "request": {
                                "method": "GET",
                                "header": [],
                                "url": {
                                    "raw": "{{baseUrl}}/concepts/gaap:Assets",
                                    "host": ["{{baseUrl}}"],
                                    "path": ["concepts", "gaap:Assets"]
                                }
                            }
                        },
                        {
                            "name": "List Concepts",
                            "request": {
                                "method": "GET",
                                "header": [],
                                "url": {
                                    "raw": "{{baseUrl}}/concepts?taxonomy_source=GAAP&limit=10",
                                    "host": ["{{baseUrl}}"],
                                    "path": ["concepts"],
                                    "query": [
                                        {"key": "taxonomy_source", "value": "GAAP"},
                                        {"key": "limit", "value": "10"}
                                    ]
                                }
                            }
                        }
                    ]
                },
                {
                    "name": "Search",
                    "item": [
                        {
                            "name": "Search Concepts",
                            "request": {
                                "method": "POST",
                                "header": [{"key": "Content-Type", "value": "application/json"}],
                                "body": {
                                    "mode": "raw",
                                    "raw": json.dumps({
                                        "query": "current assets",
                                        "filters": {"taxonomy_source": "GAAP"},
                                        "limit": 10,
                                        "include_suggestions": True
                                    })
                                },
                                "url": {
                                    "raw": "{{baseUrl}}/search/",
                                    "host": ["{{baseUrl}}"],
                                    "path": ["search"]
                                }
                            }
                        },
                        {
                            "name": "Get Suggestions",
                            "request": {
                                "method": "GET",
                                "header": [],
                                "url": {
                                    "raw": "{{baseUrl}}/search/suggestions?q=ass&limit=5",
                                    "host": ["{{baseUrl}}"],
                                    "path": ["search", "suggestions"],
                                    "query": [
                                        {"key": "q", "value": "ass"},
                                        {"key": "limit", "value": "5"}
                                    ]
                                }
                            }
                        }
                    ]
                },
                {
                    "name": "Agent Interface",
                    "item": [
                        {
                            "name": "Agent Query",
                            "request": {
                                "method": "POST",
                                "header": [{"key": "Content-Type", "value": "application/json"}],
                                "body": {
                                    "mode": "raw",
                                    "raw": json.dumps({
                                        "query": "What are the components of total assets?",
                                        "context": {"user_role": "analyst"},
                                        "max_results": 10,
                                        "include_explanations": True
                                    })
                                },
                                "url": {
                                    "raw": "{{baseUrl}}/agent/query",
                                    "host": ["{{baseUrl}}"],
                                    "path": ["agent", "query"]
                                }
                            }
                        },
                        {
                            "name": "Simple Search",
                            "request": {
                                "method": "GET",
                                "header": [],
                                "url": {
                                    "raw": "{{baseUrl}}/agent/search/simple?q=revenue&limit=5",
                                    "host": ["{{baseUrl}}"],
                                    "path": ["agent", "search", "simple"],
                                    "query": [
                                        {"key": "q", "value": "revenue"},
                                        {"key": "limit", "value": "5"}
                                    ]
                                }
                            }
                        }
                    ]
                }
            ]
        }
        
        return collection
    
    def generate_interactive_test_page(self) -> str:
        """Generate an interactive HTML test page for the API."""
        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Taxonomy Knowledge Base API - Interactive Testing</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }}
        .header h1 {{
            margin: 0;
            font-size: 2.5em;
        }}
        .header p {{
            margin: 10px 0 0 0;
            opacity: 0.9;
        }}
        .content {{
            padding: 30px;
        }}
        .test-section {{
            margin-bottom: 40px;
            border: 1px solid #e1e5e9;
            border-radius: 6px;
            overflow: hidden;
        }}
        .test-section h3 {{
            background: #f8f9fa;
            margin: 0;
            padding: 15px 20px;
            border-bottom: 1px solid #e1e5e9;
            color: #495057;
        }}
        .test-form {{
            padding: 20px;
        }}
        .form-group {{
            margin-bottom: 20px;
        }}
        .form-group label {{
            display: block;
            margin-bottom: 5px;
            font-weight: 600;
            color: #495057;
        }}
        .form-control {{
            width: 100%;
            padding: 10px;
            border: 1px solid #ced4da;
            border-radius: 4px;
            font-size: 14px;
            box-sizing: border-box;
        }}
        .form-control:focus {{
            outline: none;
            border-color: #667eea;
            box-shadow: 0 0 0 2px rgba(102, 126, 234, 0.25);
        }}
        .btn {{
            background: #667eea;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
        }}
        .btn:hover {{
            background: #5a6fd8;
        }}
        .btn:disabled {{
            background: #6c757d;
            cursor: not-allowed;
        }}
        .response-area {{
            margin-top: 20px;
            border: 1px solid #e1e5e9;
            border-radius: 4px;
            background: #f8f9fa;
        }}
        .response-header {{
            padding: 10px 15px;
            background: #e9ecef;
            border-bottom: 1px solid #e1e5e9;
            font-weight: 600;
        }}
        .response-body {{
            padding: 15px;
            max-height: 400px;
            overflow-y: auto;
        }}
        .response-body pre {{
            margin: 0;
            white-space: pre-wrap;
            word-wrap: break-word;
        }}
        .quick-tests {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .quick-test {{
            background: #f8f9fa;
            border: 1px solid #e1e5e9;
            border-radius: 6px;
            padding: 20px;
            cursor: pointer;
            transition: all 0.2s;
        }}
        .quick-test:hover {{
            background: #e9ecef;
            border-color: #667eea;
        }}
        .quick-test h4 {{
            margin: 0 0 10px 0;
            color: #495057;
        }}
        .quick-test p {{
            margin: 0;
            color: #6c757d;
            font-size: 14px;
        }}
        .status-indicator {{
            display: inline-block;
            width: 10px;
            height: 10px;
            border-radius: 50%;
            margin-right: 8px;
        }}
        .status-success {{ background: #28a745; }}
        .status-error {{ background: #dc3545; }}
        .status-loading {{ background: #ffc107; animation: pulse 1s infinite; }}
        @keyframes pulse {{
            0% {{ opacity: 1; }}
            50% {{ opacity: 0.5; }}
            100% {{ opacity: 1; }}
        }}
        .examples {{
            background: #f8f9fa;
            border-left: 4px solid #667eea;
            padding: 15px;
            margin: 15px 0;
        }}
        .examples h5 {{
            margin: 0 0 10px 0;
            color: #495057;
        }}
        .examples ul {{
            margin: 0;
            padding-left: 20px;
        }}
        .examples li {{
            margin-bottom: 5px;
            color: #6c757d;
            cursor: pointer;
        }}
        .examples li:hover {{
            color: #667eea;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔍 Taxonomy Knowledge Base API</h1>
            <p>Interactive Testing Interface</p>
        </div>
        
        <div class="content">
            <!-- Quick Health Check -->
            <div class="quick-tests">
                <div class="quick-test" onclick="testHealth()">
                    <h4><span id="health-status" class="status-indicator"></span>Health Check</h4>
                    <p>Test API availability and system status</p>
                </div>
                <div class="quick-test" onclick="testSimpleSearch()">
                    <h4><span id="search-status" class="status-indicator"></span>Simple Search</h4>
                    <p>Test basic concept search functionality</p>
                </div>
                <div class="quick-test" onclick="testAgentQuery()">
                    <h4><span id="agent-status" class="status-indicator"></span>Agent Query</h4>
                    <p>Test natural language query processing</p>
                </div>
                <div class="quick-test" onclick="testStatistics()">
                    <h4><span id="stats-status" class="status-indicator"></span>Statistics</h4>
                    <p>Get system statistics and metrics</p>
                </div>
            </div>

            <!-- Concept Search -->
            <div class="test-section">
                <h3>🔍 Concept Search</h3>
                <div class="test-form">
                    <div class="form-group">
                        <label for="search-query">Search Query</label>
                        <input type="text" id="search-query" class="form-control" placeholder="Enter search terms (e.g., 'current assets')">
                    </div>
                    <div class="form-group">
                        <label for="search-limit">Limit</label>
                        <input type="number" id="search-limit" class="form-control" value="10" min="1" max="50">
                    </div>
                    <button class="btn" onclick="performSearch()">Search Concepts</button>
                    
                    <div class="examples">
                        <h5>Example Queries:</h5>
                        <ul>
                            <li onclick="setSearchQuery('current assets')">current assets</li>
                            <li onclick="setSearchQuery('revenue')">revenue</li>
                            <li onclick="setSearchQuery('cash flow')">cash flow</li>
                            <li onclick="setSearchQuery('goodwill')">goodwill</li>
                        </ul>
                    </div>
                    
                    <div id="search-response" class="response-area" style="display: none;">
                        <div class="response-header">Search Results</div>
                        <div class="response-body">
                            <pre id="search-result"></pre>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Agent Query -->
            <div class="test-section">
                <h3>🤖 Agent Natural Language Query</h3>
                <div class="test-form">
                    <div class="form-group">
                        <label for="agent-query">Natural Language Query</label>
                        <textarea id="agent-query" class="form-control" rows="3" placeholder="Ask a question about financial concepts (e.g., 'What are the components of total assets?')"></textarea>
                    </div>
                    <div class="form-group">
                        <label for="agent-context">Context (JSON)</label>
                        <textarea id="agent-context" class="form-control" rows="2" placeholder='{{"user_role": "analyst", "report_type": "balance_sheet"}}'>{{"user_role": "analyst"}}</textarea>
                    </div>
                    <button class="btn" onclick="performAgentQuery()">Ask Agent</button>
                    
                    <div class="examples">
                        <h5>Example Questions:</h5>
                        <ul>
                            <li onclick="setAgentQuery('What are the components of total assets?')">What are the components of total assets?</li>
                            <li onclick="setAgentQuery('How is net income calculated?')">How is net income calculated?</li>
                            <li onclick="setAgentQuery('Show me the hierarchy of current assets')">Show me the hierarchy of current assets</li>
                            <li onclick="setAgentQuery('What is goodwill and how is it classified?')">What is goodwill and how is it classified?</li>
                        </ul>
                    </div>
                    
                    <div id="agent-response" class="response-area" style="display: none;">
                        <div class="response-header">Agent Response</div>
                        <div class="response-body">
                            <pre id="agent-result"></pre>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Concept Lookup -->
            <div class="test-section">
                <h3>📋 Concept Lookup</h3>
                <div class="test-form">
                    <div class="form-group">
                        <label for="concept-id">Concept ID</label>
                        <input type="text" id="concept-id" class="form-control" placeholder="Enter concept ID (e.g., 'gaap:Assets')">
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="include-related"> Include Related Concepts
                        </label>
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="include-hierarchy"> Include Hierarchy
                        </label>
                    </div>
                    <button class="btn" onclick="lookupConcept()">Lookup Concept</button>
                    
                    <div class="examples">
                        <h5>Example Concept IDs:</h5>
                        <ul>
                            <li onclick="setConceptId('gaap:Assets')">gaap:Assets</li>
                            <li onclick="setConceptId('gaap:Revenue')">gaap:Revenue</li>
                            <li onclick="setConceptId('gaap:CurrentAssets')">gaap:CurrentAssets</li>
                            <li onclick="setConceptId('gaap:Goodwill')">gaap:Goodwill</li>
                        </ul>
                    </div>
                    
                    <div id="concept-response" class="response-area" style="display: none;">
                        <div class="response-header">Concept Details</div>
                        <div class="response-body">
                            <pre id="concept-result"></pre>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Batch Operations -->
            <div class="test-section">
                <h3>📦 Batch Operations</h3>
                <div class="test-form">
                    <div class="form-group">
                        <label for="batch-concepts">Concept IDs (comma-separated)</label>
                        <textarea id="batch-concepts" class="form-control" rows="3" placeholder="gaap:Assets, gaap:Liabilities, gaap:Equity"></textarea>
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="batch-relationships"> Include Relationships
                        </label>
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="batch-calculations"> Include Calculations
                        </label>
                    </div>
                    <button class="btn" onclick="performBatchQuery()">Batch Query</button>
                    
                    <div id="batch-response" class="response-area" style="display: none;">
                        <div class="response-header">Batch Results</div>
                        <div class="response-body">
                            <pre id="batch-result"></pre>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script>
        const API_BASE = '{self.base_url}';
        
        // Utility functions
        function showResponse(elementId, data, status = 'success') {{
            const responseDiv = document.getElementById(elementId);
            const resultPre = document.getElementById(elementId.replace('-response', '-result'));
            
            responseDiv.style.display = 'block';
            resultPre.textContent = JSON.stringify(data, null, 2);
            
            // Scroll to response
            responseDiv.scrollIntoView({{ behavior: 'smooth', block: 'nearest' }});
        }}
        
        function setStatus(elementId, status) {{
            const element = document.getElementById(elementId);
            element.className = `status-indicator status-${{status}}`;
        }}
        
        async function makeRequest(url, options = {{}}) {{
            try {{
                const response = await fetch(url, {{
                    headers: {{
                        'Content-Type': 'application/json',
                        ...options.headers
                    }},
                    ...options
                }});
                
                if (!response.ok) {{
                    throw new Error(`HTTP ${{response.status}}: ${{response.statusText}}`);
                }}
                
                return await response.json();
            }} catch (error) {{
                throw new Error(`Request failed: ${{error.message}}`);
            }}
        }}
        
        // Quick tests
        async function testHealth() {{
            setStatus('health-status', 'loading');
            try {{
                const data = await makeRequest(`${{API_BASE}}/system/health`);
                setStatus('health-status', 'success');
                showResponse('search-response', data);
            }} catch (error) {{
                setStatus('health-status', 'error');
                showResponse('search-response', {{ error: error.message }});
            }}
        }}
        
        async function testSimpleSearch() {{
            setStatus('search-status', 'loading');
            try {{
                const data = await makeRequest(`${{API_BASE}}/agent/search/simple?q=assets&limit=5`);
                setStatus('search-status', 'success');
                showResponse('search-response', data);
            }} catch (error) {{
                setStatus('search-status', 'error');
                showResponse('search-response', {{ error: error.message }});
            }}
        }}
        
        async function testAgentQuery() {{
            setStatus('agent-status', 'loading');
            try {{
                const data = await makeRequest(`${{API_BASE}}/agent/query`, {{
                    method: 'POST',
                    body: JSON.stringify({{
                        query: "What are the main types of assets?",
                        context: {{ user_role: "analyst" }},
                        max_results: 5,
                        include_explanations: true
                    }})
                }});
                setStatus('agent-status', 'success');
                showResponse('agent-response', data);
            }} catch (error) {{
                setStatus('agent-status', 'error');
                showResponse('agent-response', {{ error: error.message }});
            }}
        }}
        
        async function testStatistics() {{
            setStatus('stats-status', 'loading');
            try {{
                const data = await makeRequest(`${{API_BASE}}/system/statistics`);
                setStatus('stats-status', 'success');
                showResponse('search-response', data);
            }} catch (error) {{
                setStatus('stats-status', 'error');
                showResponse('search-response', {{ error: error.message }});
            }}
        }}
        
        // Form handlers
        function setSearchQuery(query) {{
            document.getElementById('search-query').value = query;
        }}
        
        function setAgentQuery(query) {{
            document.getElementById('agent-query').value = query;
        }}
        
        function setConceptId(conceptId) {{
            document.getElementById('concept-id').value = conceptId;
        }}
        
        async function performSearch() {{
            const query = document.getElementById('search-query').value;
            const limit = document.getElementById('search-limit').value;
            
            if (!query) {{
                alert('Please enter a search query');
                return;
            }}
            
            try {{
                const data = await makeRequest(`${{API_BASE}}/search/`, {{
                    method: 'POST',
                    body: JSON.stringify({{
                        query: query,
                        limit: parseInt(limit),
                        include_suggestions: true
                    }})
                }});
                showResponse('search-response', data);
            }} catch (error) {{
                showResponse('search-response', {{ error: error.message }});
            }}
        }}
        
        async function performAgentQuery() {{
            const query = document.getElementById('agent-query').value;
            const contextText = document.getElementById('agent-context').value;
            
            if (!query) {{
                alert('Please enter a query');
                return;
            }}
            
            let context = {{}};
            try {{
                if (contextText.trim()) {{
                    context = JSON.parse(contextText);
                }}
            }} catch (e) {{
                alert('Invalid JSON in context field');
                return;
            }}
            
            try {{
                const data = await makeRequest(`${{API_BASE}}/agent/query`, {{
                    method: 'POST',
                    body: JSON.stringify({{
                        query: query,
                        context: context,
                        max_results: 10,
                        include_explanations: true
                    }})
                }});
                showResponse('agent-response', data);
            }} catch (error) {{
                showResponse('agent-response', {{ error: error.message }});
            }}
        }}
        
        async function lookupConcept() {{
            const conceptId = document.getElementById('concept-id').value;
            const includeRelated = document.getElementById('include-related').checked;
            const includeHierarchy = document.getElementById('include-hierarchy').checked;
            
            if (!conceptId) {{
                alert('Please enter a concept ID');
                return;
            }}
            
            try {{
                const params = new URLSearchParams();
                if (includeRelated) params.append('include_related', 'true');
                if (includeHierarchy) params.append('include_hierarchy', 'true');
                
                const url = `${{API_BASE}}/agent/concept/${{encodeURIComponent(conceptId)}}?${{params}}`;
                const data = await makeRequest(url);
                showResponse('concept-response', data);
            }} catch (error) {{
                showResponse('concept-response', {{ error: error.message }});
            }}
        }}
        
        async function performBatchQuery() {{
            const conceptsText = document.getElementById('batch-concepts').value;
            const includeRelationships = document.getElementById('batch-relationships').checked;
            const includeCalculations = document.getElementById('batch-calculations').checked;
            
            if (!conceptsText.trim()) {{
                alert('Please enter concept IDs');
                return;
            }}
            
            const conceptIds = conceptsText.split(',').map(id => id.trim()).filter(id => id);
            
            try {{
                const data = await makeRequest(`${{API_BASE}}/concepts/batch`, {{
                    method: 'POST',
                    body: JSON.stringify({{
                        concept_ids: conceptIds,
                        include_relationships: includeRelationships,
                        include_calculations: includeCalculations
                    }})
                }});
                showResponse('batch-response', data);
            }} catch (error) {{
                showResponse('batch-response', {{ error: error.message }});
            }}
        }}
        
        // Initialize page
        document.addEventListener('DOMContentLoaded', function() {{
            // Auto-test health on page load
            setTimeout(testHealth, 1000);
        }});
    </script>
</body>
</html>
        """
        return html_content
    
    def generate_curl_examples(self) -> str:
        """Generate comprehensive curl examples for API testing."""
        examples = f"""
# Taxonomy Knowledge Base API - cURL Examples

## Base URL
export API_BASE="{self.base_url}"

## 1. Health Check
curl -X GET "$API_BASE/system/health" \\
  -H "Accept: application/json"

## 2. Simple Concept Search
curl -X POST "$API_BASE/search/" \\
  -H "Content-Type: application/json" \\
  -d '{{
    "query": "current assets",
    "limit": 10,
    "include_suggestions": true
  }}'

## 3. Agent Natural Language Query
curl -X POST "$API_BASE/agent/query" \\
  -H "Content-Type: application/json" \\
  -d '{{
    "query": "What are the components of total assets?",
    "context": {{"user_role": "analyst"}},
    "max_results": 10,
    "include_explanations": true
  }}'

## 4. Get Specific Concept
curl -X GET "$API_BASE/concepts/gaap:Assets" \\
  -H "Accept: application/json"

## 5. List Concepts with Filters
curl -X GET "$API_BASE/concepts/?taxonomy_source=GAAP&data_type=monetary&limit=20" \\
  -H "Accept: application/json"

## 6. Agent Simple Search
curl -X GET "$API_BASE/agent/search/simple?q=revenue&limit=5" \\
  -H "Accept: application/json"

## 7. Concept Lookup with Details
curl -X GET "$API_BASE/agent/concept/gaap:Assets?include_related=true&include_hierarchy=true" \\
  -H "Accept: application/json"

## 8. Get Concept Relationships
curl -X GET "$API_BASE/relationships/gaap:Assets" \\
  -H "Accept: application/json"

## 9. Get Concept Hierarchy
curl -X GET "$API_BASE/hierarchies/gaap:Assets?max_depth=3" \\
  -H "Accept: application/json"

## 10. Validate Calculation
curl -X POST "$API_BASE/calculations/validate" \\
  -H "Content-Type: application/json" \\
  -d '{{
    "parent_concept": "gaap:Assets",
    "child_concepts": ["gaap:CurrentAssets", "gaap:NoncurrentAssets"]
  }}'

## 11. Batch Concept Query
curl -X POST "$API_BASE/concepts/batch" \\
  -H "Content-Type: application/json" \\
  -d '{{
    "concept_ids": ["gaap:Assets", "gaap:Liabilities", "gaap:Equity"],
    "include_relationships": true,
    "include_calculations": true
  }}'

## 12. Batch Search
curl -X POST "$API_BASE/search/batch" \\
  -H "Content-Type: application/json" \\
  -d '[
    {{
      "query": "current assets",
      "limit": 5,
      "include_suggestions": false
    }},
    {{
      "query": "revenue",
      "limit": 5,
      "include_suggestions": false
    }}
  ]'

## 13. Complex Query
curl -X POST "$API_BASE/query/" \\
  -H "Content-Type: application/json" \\
  -d '{{
    "query": "show me the hierarchy of balance sheet assets",
    "use_cache": true
  }}'

## 14. Get Search Suggestions
curl -X GET "$API_BASE/search/suggestions?q=ass&limit=10" \\
  -H "Accept: application/json"

## 15. Find Similar Concepts
curl -X GET "$API_BASE/search/gaap:Assets/similar?limit=5" \\
  -H "Accept: application/json"

## 16. Get System Statistics
curl -X GET "$API_BASE/system/statistics" \\
  -H "Accept: application/json"

## 17. Explain Concept
curl -X GET "$API_BASE/agent/explain/concept/gaap:Assets" \\
  -H "Accept: application/json"

## 18. Simple Calculation Validation
curl -X GET "$API_BASE/agent/validate/calculation?parent=gaap:Assets&children=gaap:CurrentAssets,gaap:NoncurrentAssets" \\
  -H "Accept: application/json"

## 19. Get Concept Usage
curl -X GET "$API_BASE/concepts/gaap:Assets/usage" \\
  -H "Accept: application/json"

## 20. Clear Cache (Admin)
curl -X POST "$API_BASE/system/cache/clear" \\
  -H "Accept: application/json"

## Error Handling Examples

# Test with invalid concept ID
curl -X GET "$API_BASE/concepts/invalid:concept" \\
  -H "Accept: application/json"

# Test with malformed JSON
curl -X POST "$API_BASE/search/" \\
  -H "Content-Type: application/json" \\
  -d '{{invalid json}}'

# Test with missing required fields
curl -X POST "$API_BASE/agent/query" \\
  -H "Content-Type: application/json" \\
  -d '{{}}'

## Performance Testing

# Large batch request
curl -X POST "$API_BASE/concepts/batch" \\
  -H "Content-Type: application/json" \\
  -d '{{
    "concept_ids": [
      "gaap:Assets", "gaap:CurrentAssets", "gaap:NoncurrentAssets",
      "gaap:Cash", "gaap:AccountsReceivable", "gaap:Inventory",
      "gaap:PropertyPlantAndEquipment", "gaap:Goodwill",
      "gaap:Liabilities", "gaap:CurrentLiabilities"
    ],
    "include_relationships": true,
    "include_calculations": true
  }}'

# Complex search with filters
curl -X POST "$API_BASE/search/" \\
  -H "Content-Type: application/json" \\
  -d '{{
    "query": "financial assets",
    "filters": {{
      "taxonomy_source": "GAAP",
      "data_type": "monetary",
      "period_type": "instant"
    }},
    "limit": 50,
    "include_suggestions": true
  }}'
        """
        return examples
    
    def save_interactive_test_page(self, output_path: str = "api_test.html") -> str:
        """Save the interactive test page to a file."""
        html_content = self.generate_interactive_test_page()
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        self.logger.info(f"Interactive test page saved to {output_path}")
        return output_path
    
    def save_curl_examples(self, output_path: str = "api_examples.sh") -> str:
        """Save curl examples to a shell script file."""
        curl_content = self.generate_curl_examples()
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("#!/bin/bash\n")
            f.write("# Taxonomy Knowledge Base API - cURL Examples\n")
            f.write("# Make this file executable: chmod +x api_examples.sh\n\n")
            f.write(curl_content)
        
        self.logger.info(f"cURL examples saved to {output_path}")
        return output_path
    
    def _load_examples(self) -> Dict[str, Any]:
        """Load example data for documentation."""
        return {
            "sample_concepts": [
                {
                    "id": "gaap:Assets",
                    "name": "Assets",
                    "data_type": "monetary",
                    "period_type": "instant",
                    "balance_type": "debit"
                },
                {
                    "id": "gaap:Revenue",
                    "name": "Revenue", 
                    "data_type": "monetary",
                    "period_type": "duration",
                    "balance_type": "credit"
                }
            ],
            "sample_queries": [
                "find current assets",
                "what are the components of total revenue",
                "show me the hierarchy of balance sheet",
                "validate calculation: Assets = CurrentAssets + NoncurrentAssets"
            ]
        }