# FastMCP Taxonomy Wrapper

A FastMCP wrapper service that exposes the Taxonomy Knowledge Base API as MCP (Model Context Protocol) tools for Large Language Model Agents.

## Overview

This service provides a standardized MCP interface for accessing financial taxonomy data from GAAP and SRT taxonomies, making it easy for LLM agents to query concepts, relationships, and calculations.

## Features

- **6 Core MCP Tools**: Search concepts, get details, query relationships, validate calculations, explain concepts, and execute natural language queries
- **Simple Configuration**: Environment variable-based configuration
- **Async Support**: Full async/await support for high performance
- **Error Handling**: Comprehensive error handling and logging
- **Easy Deployment**: Single file deployment with FastMCP

## Installation

```bash
pip install fastmcp httpx pydantic
```

## Quick Start

1. Set up environment variables:
```bash
export TAXONOMY_API_URL="http://localhost:8000"
```

2. Run the MCP server:
```bash
fastmcp run server.py
```

3. Connect from your MCP client (Claude Desktop, etc.)

## Configuration

The service uses environment variables for configuration:

- `TAXONOMY_API_URL`: Base URL for the Taxonomy Knowledge Base API (default: http://localhost:8000)
- `MCP_LOG_LEVEL`: Logging level (default: INFO)
- `MCP_TIMEOUT`: Request timeout in seconds (default: 30)

## Available MCP Tools

### search_concepts
Search for financial concepts using natural language queries.

**Parameters:**
- `query` (string): Natural language search query
- `limit` (integer, optional): Maximum number of results (default: 10)

### get_concept_details
Get comprehensive information about a specific concept.

**Parameters:**
- `concept_id` (string): Concept identifier
- `include_related` (boolean, optional): Include related concepts
- `include_hierarchy` (boolean, optional): Include hierarchy information
- `include_calculations` (boolean, optional): Include calculation rules

### query_relationships
Query relationships for a specific concept.

**Parameters:**
- `concept_id` (string): Concept identifier
- `relationship_type` (string, optional): Filter by relationship type

### validate_calculation
Validate calculation relationships between concepts.

**Parameters:**
- `parent_concept` (string): Parent concept ID
- `child_concepts` (string): Comma-separated child concept IDs

### explain_concept
Get natural language explanation of a concept.

**Parameters:**
- `concept_id` (string): Concept identifier

### natural_language_query
Execute complex natural language queries.

**Parameters:**
- `query` (string): Natural language query
- `max_results` (integer, optional): Maximum results (default: 10)
- `include_explanations` (boolean, optional): Include explanations (default: true)

## Development

### Setup Development Environment

```bash
git clone <repository-url>
cd fastmcp-taxonomy-wrapper
pip install -e ".[dev]"
```

### Running Tests

```bash
pytest
```

### Code Formatting

```bash
black .
isort .
```

## License

MIT License - see LICENSE file for details.