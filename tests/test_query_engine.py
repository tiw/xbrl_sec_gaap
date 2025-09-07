"""Tests for query engine functionality."""

import pytest
from unittest.mock import Mock, patch

from taxonomy_kb.core.query_engine import QueryEngine, QueryResult, ValidationResult
from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB
from taxonomy_kb.core.semantic_indexer import SemanticIndexer, SearchResult
from taxonomy_kb.core.query_parser import QueryParser, ParsedQuery, QueryType, QueryIntent
from taxonomy_kb.models.base import Concept, Relationship, CalculationRule, PeriodType, BalanceType, RelationshipType
from taxonomy_kb.core.exceptions import QueryError, ConceptNotFoundError


class TestQueryEngine:
    """Test cases for QueryEngine class."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.mock_db = Mock(spec=KnowledgeGraphDB)
        self.mock_indexer = Mock(spec=SemanticIndexer)
        self.mock_parser = Mock(spec=QueryParser)
        
        self.engine = QueryEngine(
            db=self.mock_db,
            indexer=self.mock_indexer,
            parser=self.mock_parser
        )
    
    def test_init(self):
        """Test query engine initialization."""
        assert self.engine.db == self.mock_db
        assert self.engine.indexer == self.mock_indexer
        assert self.engine.parser == self.mock_parser
        assert self.engine.query_cache == {}
        assert self.engine.cache_enabled is True
    
    def test_init_with_defaults(self):
        """Test initialization with default components."""
        engine = QueryEngine(self.mock_db)
        assert engine.db == self.mock_db
        assert isinstance(engine.indexer, SemanticIndexer)
        assert isinstance(engine.parser, QueryParser)
    
    @patch('time.time')
    def test_execute_query_concept_search(self, mock_time):
        """Test executing a concept search query."""
        # Setup time mocking
        mock_time.side_effect = [0.0, 0.1]  # Start and end times
        
        # Setup parsed query
        parsed_query = ParsedQuery(
            original_query='find assets',
            query_type=QueryType.CONCEPT_SEARCH,
            intent=QueryIntent.FIND,
            search_terms=['assets'],
            filters={},
            modifiers={},
            confidence=0.8
        )
        self.mock_parser.parse_query.return_value = parsed_query
        
        # Setup search results
        mock_concept = Mock(id='gaap:Assets', name='Assets')
        search_result = SearchResult(
            concept=mock_concept,
            score=0.9,
            matched_fields=['name'],
            matched_terms=['assets'],
            snippet='Assets concept'
        )
        self.mock_indexer.search_concepts.return_value = [search_result]
        
        # Execute query
        result = self.engine.execute_query('find assets')
        
        assert isinstance(result, QueryResult)
        assert len(result.concepts) == 1
        assert result.concepts[0] == mock_concept
        assert result.execution_time_ms == 100.0
        assert result.query_info == parsed_query
    
    def test_execute_query_with_cache(self):
        """Test query execution with caching."""
        # Setup parsed query
        parsed_query = Mock(query_type=QueryType.CONCEPT_SEARCH, modifiers={})
        self.mock_parser.parse_query.return_value = parsed_query
        
        # Setup search results
        mock_concept = Mock()
        search_result = SearchResult(
            concept=mock_concept,
            score=0.9,
            matched_fields=[],
            matched_terms=[],
            snippet=''
        )
        self.mock_indexer.search_concepts.return_value = [search_result]
        
        # First execution - should cache result
        result1 = self.engine.execute_query('test query')
        
        # Second execution - should return cached result
        result2 = self.engine.execute_query('test query', use_cache=True)
        
        # Should be the same object (cached)
        assert result1 is result2
        
        # Parser should only be called once
        assert self.mock_parser.parse_query.call_count == 1
    
    def test_search_concepts_with_indexer(self):
        """Test concept search using semantic indexer."""
        # Setup search results
        mock_concept = Mock(id='gaap:Assets', name='Assets')
        search_result = SearchResult(
            concept=mock_concept,
            score=0.9,
            matched_fields=['name'],
            matched_terms=['assets'],
            snippet='Assets concept'
        )
        self.mock_indexer.search_concepts.return_value = [search_result]
        
        # Execute search
        results = self.engine.search_concepts('assets', {'taxonomy_source': 'GAAP'})
        
        assert len(results) == 1
        assert results[0] == mock_concept
        self.mock_indexer.search_concepts.assert_called_once_with(
            'assets', filters={'taxonomy_source': 'GAAP'}
        )
    
    def test_search_concepts_fallback_to_db(self):
        """Test concept search fallback to database."""
        # Remove search_concepts method from indexer to trigger fallback
        del self.mock_indexer.search_concepts
        
        # Setup database search results
        mock_concepts = [Mock(id='gaap:Assets', name='Assets')]
        self.mock_db.search_concepts_by_text.return_value = mock_concepts
        
        # Execute search
        results = self.engine.search_concepts('assets')
        
        assert len(results) == 1
        assert results[0] == mock_concepts[0]
        self.mock_db.search_concepts_by_text.assert_called_once_with('assets')
    
    def test_get_concept_hierarchy(self):
        """Test getting concept hierarchy."""
        # Setup concept
        mock_concept = Mock(id='gaap:Assets', name='Assets')
        self.mock_db.query_concept.return_value = mock_concept
        
        # Setup hierarchy result
        hierarchy_result = {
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
        self.mock_db.traverse_hierarchy.return_value = hierarchy_result
        
        # Execute
        result = self.engine.get_concept_hierarchy('gaap:Assets', max_depth=3)
        
        assert result['concept_id'] == 'gaap:Assets'
        assert len(result['hierarchies']) == 1
        self.mock_db.query_concept.assert_called_once_with('gaap:Assets')
        self.mock_db.traverse_hierarchy.assert_called_once_with('gaap:Assets', 3)
    
    def test_get_concept_hierarchy_not_found(self):
        """Test getting hierarchy for non-existent concept."""
        self.mock_db.query_concept.return_value = None
        
        with pytest.raises(ConceptNotFoundError):
            self.engine.get_concept_hierarchy('nonexistent:concept')
    
    def test_get_calculation_chain(self):
        """Test getting calculation chain."""
        # Setup calculation rules
        mock_rules = [
            CalculationRule(
                parent_concept='gaap:Assets',
                child_concepts=['gaap:CurrentAssets'],
                weights={'gaap:CurrentAssets': 1.0},
                role='test_role'
            )
        ]
        self.mock_db.get_calculation_chain.return_value = mock_rules
        
        # Execute
        result = self.engine.get_calculation_chain('gaap:Assets')
        
        assert len(result) == 1
        assert result[0].parent_concept == 'gaap:Assets'
        self.mock_db.get_calculation_chain.assert_called_once_with('gaap:Assets')
    
    def test_find_related_concepts(self):
        """Test finding related concepts."""
        # Setup relationships
        mock_relationships = [
            Relationship(
                from_concept='gaap:Assets',
                to_concept='gaap:CurrentAssets',
                relationship_type=RelationshipType.PARENT_CHILD,
                role='test_role'
            )
        ]
        self.mock_db.query_relationships.return_value = mock_relationships
        
        # Setup related concept
        mock_related_concept = Mock(id='gaap:CurrentAssets', name='CurrentAssets')
        self.mock_db.query_concept.return_value = mock_related_concept
        
        # Execute
        result = self.engine.find_related_concepts('gaap:Assets')
        
        assert len(result) == 1
        assert result[0] == mock_related_concept
        self.mock_db.query_relationships.assert_called_once_with('gaap:Assets')
    
    def test_find_related_concepts_with_filter(self):
        """Test finding related concepts with relationship type filter."""
        # Setup relationships
        mock_relationships = [
            Relationship(
                from_concept='gaap:Assets',
                to_concept='gaap:CurrentAssets',
                relationship_type=RelationshipType.PARENT_CHILD,
                role='test_role'
            ),
            Relationship(
                from_concept='gaap:Assets',
                to_concept='gaap:TotalAssets',
                relationship_type=RelationshipType.SUMMATION_ITEM,
                role='test_role'
            )
        ]
        self.mock_db.query_relationships.return_value = mock_relationships
        
        # Setup related concept
        mock_related_concept = Mock(id='gaap:CurrentAssets', name='CurrentAssets')
        self.mock_db.query_concept.return_value = mock_related_concept
        
        # Execute with filter
        result = self.engine.find_related_concepts('gaap:Assets', ['parent-child'])
        
        assert len(result) == 1
        assert result[0] == mock_related_concept
    
    def test_validate_calculation_valid(self):
        """Test calculation validation with valid calculation."""
        # Setup calculation rules
        mock_rules = [
            CalculationRule(
                parent_concept='gaap:Assets',
                child_concepts=['gaap:CurrentAssets', 'gaap:NoncurrentAssets'],
                weights={'gaap:CurrentAssets': 1.0, 'gaap:NoncurrentAssets': 1.0},
                role='test_role'
            )
        ]
        self.mock_db.get_calculation_chain.return_value = mock_rules
        
        # Execute validation
        result = self.engine.validate_calculation(
            'gaap:Assets', 
            ['gaap:CurrentAssets', 'gaap:NoncurrentAssets']
        )
        
        assert isinstance(result, ValidationResult)
        assert result.is_valid is True
        assert result.parent_concept == 'gaap:Assets'
        assert len(result.errors) == 0
        assert result.expected_weights['gaap:CurrentAssets'] == 1.0
        assert result.expected_weights['gaap:NoncurrentAssets'] == 1.0
    
    def test_validate_calculation_invalid(self):
        """Test calculation validation with invalid calculation."""
        # Setup - no calculation rules found
        self.mock_db.get_calculation_chain.return_value = []
        
        # Execute validation
        result = self.engine.validate_calculation('gaap:Assets', ['gaap:CurrentAssets'])
        
        assert isinstance(result, ValidationResult)
        assert result.is_valid is False
        assert len(result.errors) == 1
        assert 'No calculation rules found' in result.errors[0]
    
    def test_get_concept_usage(self):
        """Test getting concept usage statistics."""
        # Setup concept
        mock_concept = Mock(id='gaap:Assets', name='Assets')
        self.mock_db.query_concept.return_value = mock_concept
        
        # Setup relationships
        mock_relationships = [
            Mock(
                relationship_type=Mock(value='parent-child'),
                from_concept='gaap:Assets',
                to_concept='gaap:CurrentAssets'
            ),
            Mock(
                relationship_type=Mock(value='summation-item'),
                from_concept='gaap:TotalAssets',
                to_concept='gaap:Assets'
            )
        ]
        self.mock_db.query_relationships.return_value = mock_relationships
        
        # Setup calculation rules
        mock_calc_rules = [
            Mock(parent_concept='gaap:Assets', child_concepts=['gaap:CurrentAssets']),
            Mock(parent_concept='gaap:TotalAssets', child_concepts=['gaap:Assets'])
        ]
        self.mock_db.get_calculation_chain.return_value = mock_calc_rules
        
        # Execute
        result = self.engine.get_concept_usage('gaap:Assets')
        
        assert result['concept'] == mock_concept
        assert result['total_relationships'] == 2
        assert result['relationship_counts']['parent-child'] == 1
        assert result['relationship_counts']['summation-item'] == 1
        assert result['parent_relationships'] == 1
        assert result['child_relationships'] == 1
        assert result['parent_in_calculations'] == 1
        assert result['child_in_calculations'] == 1
    
    def test_get_concept_usage_not_found(self):
        """Test getting usage for non-existent concept."""
        self.mock_db.query_concept.return_value = None
        
        with pytest.raises(ConceptNotFoundError):
            self.engine.get_concept_usage('nonexistent:concept')
    
    def test_analyze_taxonomy_coverage(self):
        """Test taxonomy coverage analysis."""
        # Setup concepts
        mock_concepts = [
            Mock(
                abstract=True,
                data_type='string',
                period_type=Mock(value='instant'),
                balance_type=Mock(value='debit'),
                labels={'standard': 'Test'},
                documentation='Test doc'
            ),
            Mock(
                abstract=False,
                data_type='monetary',
                period_type=Mock(value='duration'),
                balance_type=None,
                labels={},
                documentation=None
            )
        ]
        self.mock_db.query_concepts.return_value = mock_concepts
        
        # Setup database statistics
        mock_stats = {
            'total_relationships': 10,
            'total_calculation_rules': 5
        }
        self.mock_db.get_statistics.return_value = mock_stats
        
        # Execute
        result = self.engine.analyze_taxonomy_coverage('GAAP')
        
        assert result['taxonomy_source'] == 'GAAP'
        assert result['concept_statistics']['total_concepts'] == 2
        assert result['concept_statistics']['abstract_concepts'] == 1
        assert result['concept_statistics']['concrete_concepts'] == 1
        assert result['data_type_distribution']['string'] == 1
        assert result['data_type_distribution']['monetary'] == 1
        assert result['label_coverage']['concepts_with_labels'] == 1
        assert result['label_coverage']['concepts_with_documentation'] == 1
    
    def test_clear_cache(self):
        """Test clearing query cache."""
        # Add something to cache
        self.engine.query_cache['test'] = Mock()
        
        # Clear cache
        self.engine.clear_cache()
        
        assert len(self.engine.query_cache) == 0
    
    def test_apply_concept_filters(self):
        """Test applying filters to concepts."""
        # Setup concepts
        concepts = [
            Mock(
                taxonomy_source='GAAP',
                data_type='monetary',
                period_type=Mock(value='instant'),
                balance_type=Mock(value='debit'),
                abstract=False
            ),
            Mock(
                taxonomy_source='SRT',
                data_type='string',
                period_type=Mock(value='duration'),
                balance_type=None,
                abstract=True
            )
        ]
        
        # Test taxonomy filter
        filtered = self.engine._apply_concept_filters(concepts, {'taxonomy_source': 'GAAP'})
        assert len(filtered) == 1
        assert filtered[0].taxonomy_source == 'GAAP'
        
        # Test data type filter
        filtered = self.engine._apply_concept_filters(concepts, {'data_type': 'monetary'})
        assert len(filtered) == 1
        assert filtered[0].data_type == 'monetary'
        
        # Test abstract filter
        filtered = self.engine._apply_concept_filters(concepts, {'abstract': False})
        assert len(filtered) == 1
        assert filtered[0].abstract is False
        
        # Test balance type filter (None)
        filtered = self.engine._apply_concept_filters(concepts, {'balance_type': None})
        assert len(filtered) == 1
        assert filtered[0].balance_type is None
    
    def test_execute_hierarchy_query(self):
        """Test executing hierarchy query."""
        parsed_query = ParsedQuery(
            original_query='show children of assets',
            query_type=QueryType.HIERARCHY_QUERY,
            intent=QueryIntent.SHOW,
            search_terms=['assets'],
            filters={},
            modifiers={'limit': 2},
            confidence=0.8
        )
        
        # Setup search results
        mock_concept = Mock(id='gaap:Assets', name='Assets')
        search_result = SearchResult(
            concept=mock_concept,
            score=0.9,
            matched_fields=['name'],
            matched_terms=['assets'],
            snippet='Assets'
        )
        self.mock_indexer.search_concepts.return_value = [search_result]
        
        # Setup hierarchy result
        hierarchy_result = {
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
        self.mock_db.traverse_hierarchy.return_value = hierarchy_result
        self.mock_db.query_concept.return_value = mock_concept
        self.mock_db.query_relationships.return_value = []
        
        # Execute
        result = self.engine._execute_hierarchy_query(parsed_query)
        
        assert isinstance(result, QueryResult)
        assert result.metadata['target_concept'] == 'gaap:Assets'
        assert result.metadata['hierarchy_depth'] == 2


@pytest.fixture
def sample_concepts():
    """Sample concepts for testing."""
    return [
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
            id='gaap:CurrentAssets',
            name='CurrentAssets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP'
        )
    ]


def test_query_engine_integration(sample_concepts):
    """Integration test for query engine."""
    # Use real database for integration test
    from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB
    
    db = KnowledgeGraphDB(":memory:")
    engine = QueryEngine(db)
    
    try:
        # Store test data
        db.store_concepts(sample_concepts)
        
        # Test concept search
        results = engine.search_concepts('Assets')
        assert len(results) >= 1
        assert any(c.name == 'Assets' for c in results)
        
        # Test getting concept hierarchy
        try:
            hierarchy = engine.get_concept_hierarchy('gaap:Assets')
            assert hierarchy['concept_id'] == 'gaap:Assets'
        except ConceptNotFoundError:
            # Expected if no hierarchy is stored
            pass
        
        # Test calculation chain
        calc_chain = engine.get_calculation_chain('gaap:Assets')
        assert isinstance(calc_chain, list)
        
        # Test related concepts
        related = engine.find_related_concepts('gaap:Assets')
        assert isinstance(related, list)
        
        # Test concept usage
        usage = engine.get_concept_usage('gaap:Assets')
        assert usage['concept'].id == 'gaap:Assets'
        
        # Test taxonomy coverage
        coverage = engine.analyze_taxonomy_coverage('GAAP')
        assert coverage['taxonomy_source'] == 'GAAP'
        assert coverage['concept_statistics']['total_concepts'] >= 2
        
    finally:
        db.close()