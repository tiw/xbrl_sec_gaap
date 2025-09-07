"""Tests for MCP tools."""

import json
import pytest
from unittest.mock import AsyncMock, patch

from taxonomy_mcp.client import TaxonomyAPIClient
from taxonomy_mcp.parsers import ResponseParser


class TestMCPTools:
    """Test cases for MCP tools."""
    
    @pytest.mark.asyncio
    async def test_search_concepts_success(self):
        """Test successful concept search."""
        # Mock API response
        mock_response = {
            "results": [
                {
                    "id": "gaap:Assets",
                    "name": "Assets",
                    "description": "Total assets",
                    "type": "monetary",
                    "taxonomy": "gaap",
                    "score": 0.95
                }
            ]
        }
        
        # Test parser
        concepts = ResponseParser.parse_search_response(mock_response)
        assert len(concepts) == 1
        assert concepts[0].id == "gaap:Assets"
        assert concepts[0].name == "Assets"
        assert concepts[0].score == 0.95
    
    @pytest.mark.asyncio
    async def test_concept_details_parsing(self):
        """Test concept details response parsing."""
        mock_response = {
            "concept": {
                "id": "gaap:Assets",
                "name": "Assets",
                "data_type": "monetary",
                "taxonomy_source": "gaap",
                "labels": {"standard": "Total Assets"}
            },
            "related_concepts": [],
            "hierarchy_info": {"roles": 2},
            "calculation_info": [],
            "summary": "Assets represent economic resources"
        }
        
        details = ResponseParser.parse_concept_details_response(mock_response)
        assert details.concept.id == "gaap:Assets"
        assert details.concept.description == "Total Assets"
        assert details.summary == "Assets represent economic resources"
    
    @pytest.mark.asyncio
    async def test_relationships_parsing(self):
        """Test relationships response parsing."""
        mock_response = [
            {
                "from_concept": "gaap:Assets",
                "to_concept": "gaap:CurrentAssets",
                "relationship_type": "summation-item",
                "role": "http://www.xbrl.org/2003/role/link",
                "weight": 1.0
            }
        ]
        
        relationships = ResponseParser.parse_relationships_response(mock_response)
        assert len(relationships) == 1
        assert relationships[0].from_concept == "gaap:Assets"
        assert relationships[0].to_concept == "gaap:CurrentAssets"
        assert relationships[0].weight == 1.0
    
    @pytest.mark.asyncio
    async def test_validation_parsing(self):
        """Test validation response parsing."""
        mock_response = {
            "valid": True,
            "parent": "gaap:Assets",
            "children": ["gaap:CurrentAssets", "gaap:NoncurrentAssets"],
            "errors": [],
            "warnings": [],
            "summary": "Validation successful"
        }
        
        validation = ResponseParser.parse_validation_response(mock_response)
        assert validation.is_valid is True
        assert validation.parent_concept == "gaap:Assets"
        assert len(validation.child_concepts) == 2
        assert validation.summary == "Validation successful"
    
    @pytest.mark.asyncio
    async def test_client_initialization(self):
        """Test client initialization."""
        client = TaxonomyAPIClient()
        assert client.base_url.endswith('/')
        assert client.timeout == 30
        assert client.max_retries == 3
    
    @pytest.mark.asyncio
    async def test_error_formatting(self):
        """Test error formatting."""
        from taxonomy_mcp.client import ConceptNotFoundError
        
        error = ConceptNotFoundError("Concept not found", status_code=404)
        formatted = ResponseParser.format_error(error)
        
        assert formatted.code == "CONCEPT_NOT_FOUND"
        assert "not found" in formatted.message.lower()
        assert formatted.suggestion is not None


if __name__ == "__main__":
    pytest.main([__file__])