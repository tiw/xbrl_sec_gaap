"""Tests for API functionality."""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch
import json

from taxonomy_kb.api.app import app
from taxonomy_kb.api.routes import initialize_api_components
from taxonomy_kb.models.base import Concept, PeriodType, BalanceType
from taxonomy_kb.core.semantic_indexer import SearchResult


class TestAPI:
    """Test cases for API endpoints."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.client = TestClient(app)
        
        # Mock components
        self.mock_search_engine = Mock()
        self.mock_query_engine = Mock()
        self.mock_database = Mock()
        self.mock_cache_coordinator = Mock()
        
        # Initialize API with mocked components
        initialize_api_components(
            self.mock_search_engine,
            self.mock_query_engine,
            self.mock_database,
            self.mock_cache_coordinator
        )
    
    def test_root_endpoint(self):
        """Test root endpoint."""
        response = self.client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Taxonomy Knowledge Base API"
        assert data["version"] == "0.1.0"
    
    def test_health_endpoint(self):
        """Test health check endpoint."""
        response = self.client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
    
    def test_get_concept_success(self):
        """Test successful concept retrieval."""
        # Mock concept
        mock_concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP',
            labels={'standard': 'Assets'}
        )
        
        self.mock_database.query_concept.return_value = mock_concept
        
        response = self.client.get("/api/v1/concepts/gaap:Assets")
        assert response.status_code == 200
        
        data = response.json()
        assert data["id"] == "gaap:Assets"
        assert data["name"] == "Assets"
        assert data["data_type"] == "monetary"
        assert data["period_type"] == "instant"
        assert data["balance_type"] == "debit"
        assert data["taxonomy_source"] == "GAAP"
    
    def test_get_concept_not_found(self):
        """Test concept not found."""
        self.mock_database.query_concept.return_value = None
        
        response = self.client.get("/api/v1/concepts/nonexistent:concept")
        assert response.status_code == 404
        
        data = response.json()
        assert "not found" in data["error"].lower()
    
    def test_list_concepts(self):
        """Test listing concepts."""
        # Mock concepts
        mock_concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                balance_type=BalanceType.DEBIT,
                taxonomy_source='GAAP'
            ),
            Concept(
                id='gaap:Revenue',
                name='Revenue',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.DURATION,
                balance_type=BalanceType.CREDIT,
                taxonomy_source='GAAP'
            )
        ]
        
        self.mock_database.query_concepts.return_value = mock_concepts
        
        response = self.client.get("/api/v1/concepts/")
        assert response.status_code == 200
        
        data = response.json()
        assert len(data) == 2
        assert data[0]["id"] == "gaap:Assets"
        assert data[1]["id"] == "gaap:Revenue"
    
    def test_list_concepts_with_filters(self):
        """Test listing concepts with filters."""
        mock_concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                balance_type=BalanceType.DEBIT,
                taxonomy_source='GAAP'
            )
        ]
        
        self.mock_database.query_concepts.return_value = mock_concepts
        
        response = self.client.get("/api/v1/concepts/?taxonomy_source=GAAP&data_type=monetary")
        assert response.status_code == 200
        
        data = response.json()
        assert len(data) == 1
        assert data[0]["taxonomy_source"] == "GAAP"
        assert data[0]["data_type"] == "monetary"
    
    def test_search_concepts(self):
        """Test concept search."""
        # Mock search response
        mock_concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP'
        )
        
        mock_search_result = SearchResult(
            concept=mock_concept,
            score=0.95,
            matched_fields=['name'],
            matched_terms=['assets'],
            snippet='Assets concept'
        )
        
        mock_response = Mock()
        mock_response.results = [mock_search_result]
        mock_response.total_results = 1
        mock_response.search_time_ms = 25.5
        mock_response.query_info = Mock()
        mock_response.query_info.original_query = 'assets'
        mock_response.query_info.query_type = Mock(value='concept_search')
        mock_response.query_info.intent = Mock(value='find')
        mock_response.query_info.search_terms = ['assets']
        mock_response.query_info.filters = {}
        mock_response.query_info.confidence = 0.8
        mock_response.suggestions = ['current assets']
        mock_response.related_queries = ['assets hierarchy']
        
        self.mock_search_engine.search.return_value = mock_response
        
        search_request = {
            "query": "assets",
            "filters": {},
            "limit": 10,
            "include_suggestions": True
        }
        
        response = self.client.post("/api/v1/search/", json=search_request)
        assert response.status_code == 200
        
        data = response.json()
        assert len(data["results"]) == 1
        assert data["results"][0]["concept"]["id"] == "gaap:Assets"
        assert data["results"][0]["score"] == 0.95
        assert data["total_results"] == 1
        assert data["search_time_ms"] == 25.5
        assert data["suggestions"] == ['current assets']
    
    def test_get_search_suggestions(self):
        """Test search suggestions."""
        self.mock_search_engine.get_suggestions.return_value = ['assets', 'asset', 'current assets']
        
        response = self.client.get("/api/v1/search/suggestions?q=ass&limit=5")
        assert response.status_code == 200
        
        data = response.json()
        assert data["suggestions"] == ['assets', 'asset', 'current assets']
    
    def test_get_concept_relationships(self):
        """Test getting concept relationships."""
        from taxonomy_kb.models.base import Relationship, RelationshipType
        
        mock_relationships = [
            Relationship(
                from_concept='gaap:Assets',
                to_concept='gaap:CurrentAssets',
                relationship_type=RelationshipType.PARENT_CHILD,
                role='test_role',
                order=1.0
            )
        ]
        
        self.mock_database.query_relationships.return_value = mock_relationships
        
        response = self.client.get("/api/v1/relationships/gaap:Assets")
        assert response.status_code == 200
        
        data = response.json()
        assert len(data) == 1
        assert data[0]["from_concept"] == "gaap:Assets"
        assert data[0]["to_concept"] == "gaap:CurrentAssets"
        assert data[0]["relationship_type"] == "parent-child"
    
    def test_validate_calculation(self):
        """Test calculation validation."""
        from taxonomy_kb.core.query_engine import ValidationResult
        
        mock_validation = ValidationResult(
            is_valid=True,
            parent_concept='gaap:Assets',
            child_concepts=['gaap:CurrentAssets', 'gaap:NoncurrentAssets'],
            expected_weights={'gaap:CurrentAssets': 1.0, 'gaap:NoncurrentAssets': 1.0},
            actual_weights={'gaap:CurrentAssets': 1.0, 'gaap:NoncurrentAssets': 1.0},
            errors=[],
            warnings=[]
        )
        
        self.mock_query_engine.validate_calculation.return_value = mock_validation
        
        validation_request = {
            "parent_concept": "gaap:Assets",
            "child_concepts": ["gaap:CurrentAssets", "gaap:NoncurrentAssets"]
        }
        
        response = self.client.post("/api/v1/calculations/validate", json=validation_request)
        assert response.status_code == 200
        
        data = response.json()
        assert data["is_valid"] is True
        assert data["parent_concept"] == "gaap:Assets"
        assert len(data["child_concepts"]) == 2
        assert len(data["errors"]) == 0
    
    def test_get_concept_hierarchy(self):
        """Test getting concept hierarchy."""
        mock_hierarchy = {
            'concept_id': 'gaap:Assets',
            'hierarchies': [{
                'role': 'test_role',
                'traversal': {
                    'concept_id': 'gaap:Assets',
                    'level': 0,
                    'children': []
                }
            }]
        }
        
        self.mock_query_engine.get_concept_hierarchy.return_value = mock_hierarchy
        
        response = self.client.get("/api/v1/hierarchies/gaap:Assets")
        assert response.status_code == 200
        
        data = response.json()
        assert data["concept_id"] == "gaap:Assets"
        assert len(data["hierarchies"]) == 1
    
    def test_execute_query(self):
        """Test executing a complex query."""
        from taxonomy_kb.core.query_engine import QueryResult
        from taxonomy_kb.core.query_parser import ParsedQuery, QueryType, QueryIntent
        
        mock_concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP'
        )
        
        mock_query_info = ParsedQuery(
            original_query='find assets',
            query_type=QueryType.CONCEPT_SEARCH,
            intent=QueryIntent.FIND,
            search_terms=['assets'],
            filters={},
            modifiers={},
            confidence=0.8
        )
        
        mock_result = QueryResult(
            concepts=[mock_concept],
            relationships=[],
            calculation_rules=[],
            metadata={'search_terms': ['assets']},
            query_info=mock_query_info,
            execution_time_ms=45.2
        )
        
        self.mock_query_engine.execute_query.return_value = mock_result
        
        query_request = {
            "query": "find assets",
            "use_cache": True
        }
        
        response = self.client.post("/api/v1/query/", json=query_request)
        assert response.status_code == 200
        
        data = response.json()
        assert len(data["concepts"]) == 1
        assert data["concepts"][0]["id"] == "gaap:Assets"
        assert data["execution_time_ms"] == 45.2
        assert data["query_info"]["original_query"] == "find assets"
    
    def test_get_system_statistics(self):
        """Test getting system statistics."""
        mock_db_stats = {
            'total_concepts': 1000,
            'total_relationships': 2000
        }
        
        mock_cache_stats = {
            'totals': {
                'total_size': 500,
                'overall_hit_rate': 85.5
            }
        }
        
        mock_search_stats = {
            'indexed': True,
            'total_concepts': 1000
        }
        
        self.mock_database.get_statistics.return_value = mock_db_stats
        self.mock_cache_coordinator.get_all_statistics.return_value = mock_cache_stats
        self.mock_search_engine.get_search_statistics.return_value = mock_search_stats
        
        response = self.client.get("/api/v1/system/statistics")
        assert response.status_code == 200
        
        data = response.json()
        assert data["database_statistics"]["total_concepts"] == 1000
        assert data["cache_statistics"]["totals"]["overall_hit_rate"] == 85.5
        assert data["search_statistics"]["indexed"] is True
    
    def test_batch_concepts(self):
        """Test batch concept retrieval."""
        mock_concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP'
            ),
            Concept(
                id='gaap:Revenue',
                name='Revenue',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.DURATION,
                taxonomy_source='GAAP'
            )
        ]
        
        self.mock_database.query_concept.side_effect = mock_concepts
        self.mock_database.query_relationships.return_value = []
        self.mock_database.get_calculation_chain.return_value = []
        
        batch_request = {
            "concept_ids": ["gaap:Assets", "gaap:Revenue"],
            "include_relationships": False,
            "include_calculations": False
        }
        
        response = self.client.post("/api/v1/concepts/batch", json=batch_request)
        assert response.status_code == 200
        
        data = response.json()
        assert len(data["concepts"]) == 2
        assert data["concepts"][0]["id"] == "gaap:Assets"
        assert data["concepts"][1]["id"] == "gaap:Revenue"
        assert "processing_time_ms" in data
    
    def test_error_handling(self):
        """Test API error handling."""
        # Test database error
        self.mock_database.query_concept.side_effect = Exception("Database error")
        
        response = self.client.get("/api/v1/concepts/gaap:Assets")
        assert response.status_code == 500
        
        data = response.json()
        assert "error" in data
    
    def test_openapi_schema(self):
        """Test OpenAPI schema generation."""
        response = self.client.get("/openapi.json")
        assert response.status_code == 200
        
        schema = response.json()
        assert schema["info"]["title"] == "Taxonomy Knowledge Base API"
        assert schema["info"]["version"] == "0.1.0"
        assert "paths" in schema
        assert "components" in schema


class TestAgentInterface:
    """Test cases for Agent Interface."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.client = TestClient(app)
        
        # Mock components
        self.mock_search_engine = Mock()
        self.mock_query_engine = Mock()
        self.mock_database = Mock()
        self.mock_cache_coordinator = Mock()
        
        # Initialize API with mocked components
        initialize_api_components(
            self.mock_search_engine,
            self.mock_query_engine,
            self.mock_database,
            self.mock_cache_coordinator
        )
    
    def test_agent_query(self):
        """Test agent query endpoint."""
        # Mock search response
        mock_concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP',
            labels={'standard': 'Assets'},
            documentation='Sum of all assets'
        )
        
        mock_search_result = SearchResult(
            concept=mock_concept,
            score=0.95,
            matched_fields=['name'],
            matched_terms=['assets'],
            snippet='Assets concept'
        )
        
        mock_response = Mock()
        mock_response.results = [mock_search_result]
        mock_response.total_results = 1
        mock_response.search_time_ms = 25.5
        mock_response.query_info = Mock()
        mock_response.query_info.original_query = 'what is assets'
        mock_response.query_info.query_type = Mock(value='concept_search')
        mock_response.query_info.intent = Mock(value='define')
        mock_response.query_info.search_terms = ['assets']
        mock_response.query_info.filters = {}
        mock_response.query_info.confidence = 0.8
        
        self.mock_search_engine.search.return_value = mock_response
        self.mock_query_engine.db = self.mock_database
        self.mock_database.query_relationships.return_value = []
        self.mock_query_engine.get_calculation_chain.return_value = []
        
        agent_request = {
            "query": "what is assets",
            "context": {},
            "max_results": 10,
            "include_explanations": True
        }
        
        response = self.client.post("/api/v1/agent/query", json=agent_request)
        assert response.status_code == 200
        
        data = response.json()
        assert "answer" in data
        assert "concepts" in data
        assert "confidence" in data
        assert data["confidence"] > 0
        assert len(data["concepts"]) > 0
    
    def test_simple_search(self):
        """Test simple search endpoint."""
        mock_concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP',
            labels={'standard': 'Assets'}
        )
        
        mock_search_result = SearchResult(
            concept=mock_concept,
            score=0.95,
            matched_fields=['name'],
            matched_terms=['assets'],
            snippet='Assets concept'
        )
        
        mock_response = Mock()
        mock_response.results = [mock_search_result]
        
        self.mock_search_engine.search.return_value = mock_response
        
        response = self.client.get("/api/v1/agent/search/simple?q=assets&limit=5")
        assert response.status_code == 200
        
        data = response.json()
        assert data["query"] == "assets"
        assert len(data["results"]) == 1
        assert data["results"][0]["id"] == "gaap:Assets"
        assert data["results"][0]["name"] == "Assets"


def test_api_integration():
    """Integration test for API."""
    client = TestClient(app)
    
    # Test that the app starts without errors
    response = client.get("/")
    assert response.status_code == 200
    
    # Test health endpoint
    response = client.get("/health")
    assert response.status_code == 200
    
    # Test OpenAPI docs
    response = client.get("/openapi.json")
    assert response.status_code == 200