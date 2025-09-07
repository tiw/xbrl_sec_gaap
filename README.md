# Taxonomy Knowledge Base

A specialized knowledge base system for Large Language Model Agents that leverages the precise structured nature of GAAP and SRT taxonomies.

## Overview

This system provides a comprehensive knowledge base built from the 2025 GAAP Financial Reporting Taxonomy and 2025 SEC Reporting Taxonomy. Unlike traditional vector databases, it maintains the precise XML structure and relationships defined in these taxonomies, enabling accurate financial concept queries and relationship mapping.

## Features

- **Precise XML Structure Preservation**: Maintains the exact hierarchical and calculation relationships from XBRL taxonomies
- **Agent-Optimized APIs**: RESTful interfaces designed specifically for LLM agent interaction
- **Semantic Search**: Natural language to taxonomy concept mapping
- **Relationship Traversal**: Efficient querying of concept hierarchies and calculation relationships
- **Version Management**: Support for taxonomy updates and version comparison
- **Multi-format Export**: JSON, XML, and CSV export capabilities

## Architecture

The system consists of several key components:

- **XML Parser**: Processes XSD schemas and linkbase files
- **Concept Extractor**: Extracts and enriches financial concepts
- **Relationship Builder**: Constructs hierarchical and calculation relationships
- **Semantic Indexer**: Enables natural language queries
- **Knowledge Graph DB**: Stores structured taxonomy data
- **Query Engine**: Provides high-level query interfaces

## Installation

```bash
pip install taxonomy-kb
```

For development:

```bash
git clone https://github.com/taxonomy-kb/taxonomy-kb.git
cd taxonomy-kb
pip install -e ".[dev]"
```

## Quick Start

```python
from taxonomy_kb import TaxonomyKB

# Initialize the knowledge base
kb = TaxonomyKB()

# Load GAAP and SRT taxonomies
kb.load_taxonomy("path/to/us-gaap-2025")
kb.load_taxonomy("path/to/srt-2025")

# Query concepts
concept = kb.get_concept("us-gaap:Assets")
print(f"Concept: {concept.name}")
print(f"Labels: {concept.labels}")

# Search for concepts
results = kb.search_concepts("total revenue")
for result in results:
    print(f"Found: {result.concept.name} (score: {result.score})")

# Get hierarchy
hierarchy = kb.get_hierarchy("us-gaap:StatementOfFinancialPositionAbstract")
print(f"Hierarchy depth: {hierarchy.max_depth}")
```

## API Usage

Start the API server:

```bash
taxonomy-kb serve --host 0.0.0.0 --port 8000
```

Query concepts via REST API:

```bash
# Get a specific concept
curl "http://localhost:8000/api/v1/concepts/us-gaap:Assets"

# Search concepts
curl "http://localhost:8000/api/v1/search?q=revenue&limit=10"

# Get concept hierarchy
curl "http://localhost:8000/api/v1/concepts/us-gaap:Assets/hierarchy"
```

## Development

### Setup Development Environment

```bash
# Clone the repository
git clone https://github.com/taxonomy-kb/taxonomy-kb.git
cd taxonomy-kb

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install development dependencies
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=taxonomy_kb

# Run only unit tests
pytest -m unit

# Run only integration tests
pytest -m integration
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

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Add tests for your changes
5. Ensure all tests pass (`pytest`)
6. Commit your changes (`git commit -m 'Add amazing feature'`)
7. Push to the branch (`git push origin feature/amazing-feature`)
8. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- Financial Accounting Standards Board (FASB) for the GAAP taxonomy
- SEC for the SRT taxonomy
- XBRL International for the XBRL specification