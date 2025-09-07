# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a specialized XBRL taxonomy knowledge base system for Large Language Model Agents. It processes 2025 GAAP and SEC Reporting taxonomies, maintaining precise XML structure and relationships rather than using vector databases. The system provides structured financial concept queries, semantic search, and relationship mapping.

## Development Commands

### Testing
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=taxonomy_kb

# Run specific test types
pytest -m unit          # Unit tests only
pytest -m integration  # Integration tests only
```

### Code Quality
```bash
# Format code
black taxonomy_kb tests
isort taxonomy_kb tests

# Lint code
flake8 taxonomy_kb tests
mypy taxonomy_kb
```

### Running the API Server
```bash
# Start the API server
python start_api_server.py

# Start with safe mode (error handling)
python start_server_safe.py

# Test basic API functionality
python test_api_basic.py
```

### Development Setup
```bash
# Install in development mode
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install
```

## Architecture Overview

### Core Components

**Knowledge Graph Database** (`taxonomy_kb/storage/knowledge_graph_db.py`):
- SQLite-based storage for taxonomy concepts and relationships
- Manages concepts, relationships, calculation rules, and hierarchies
- Uses NetworkX for graph operations

**API Layer** (`taxonomy_kb/api/`):
- FastAPI-based REST API with OpenAPI documentation
- Agent-optimized endpoints for LLM integration
- Batch operations for efficiency
- Semantic search and natural language querying

**Core Processing** (`taxonomy_kb/core/`):
- XML parsing for XBRL taxonomies
- Concept extraction and classification
- Relationship building and hierarchy management
- Semantic indexing for natural language queries

**Data Models** (`taxonomy_kb/models/`):
- Typed dataclasses for concepts, relationships, and taxonomies
- XBRL-specific enumerations (period types, balance types, etc.)

### Key Data Flow

1. **Taxonomy Processing**: XML files → Concept extraction → Relationship building → Storage
2. **Query Processing**: Natural language → Semantic indexing → Concept mapping → Results
3. **API Requests**: REST endpoints → Query engine → Database → Structured responses

### Database Schema

The system uses SQLite with these main tables:
- `concepts`: Financial concept definitions and metadata
- `relationships`: Concept relationships (parent-child, summation, etc.)
- `calculation_rules`: Mathematical relationships between concepts
- `hierarchies`: Hierarchical structure data

## Project Structure

```
taxonomy_kb/
├── api/              # FastAPI application and routes
├── core/             # Core processing components
├── models/           # Data models and types
├── storage/          # Database and caching
└── parsers/          # XML parsing utilities

tests/                # Test suite
fastmcp-taxonomy-wrapper/  # MCP server integration
deployment/           # Deployment configuration
```

## Development Notes

- The system maintains precise XBRL structure, not vector embeddings
- Agent interfaces are optimized for LLM consumption with simplified responses
- Uses Pydantic for API validation and serialization
- Implements comprehensive caching for performance
- Supports both GAAP and SRT taxonomies with version management

## Configuration

- Main configuration in `pyproject.toml`
- Code formatting: Black (100 char line length), isort
- Type checking: mypy with strict settings
- Testing: pytest with unit/integration markers