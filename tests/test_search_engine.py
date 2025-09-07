"""Tests for search engine functionality."""

import pytest
from unittest.mock import Mock, patch

from taxonomy_kb.core.search_engine import SearchEngine, SearchResponse
from taxonomy_kb.core.semantic_indexer import SemanticIndexer, SearchResult
from taxonomy_kb.core.query_parser import QueryParser, ParsedQuery, QueryType, QueryIntent
from taxonomy_kb.models.base import Concept, PeriodType, BalanceType


class TestSearchEngine:
    """Test cases for SearchEngine class."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.engine = SearchEngine()
    
    def test_init(self):
        """Test search engine initialization."""
        assert isinstance(self.engine.indexer, SemanticIndexer)
        assert isinstance(self.engine.parser, QueryParser)
        assert self.engine.concepts == []
        assert self.engine.is_indexed == False
    
    def test_init_with_components(self):
        """Test initialization with custom components."""
        indexer = Mock()
        parser = Mock()
        relationship_builder = Mock()
        hierarchy_manager = Mock()
        
        engine = SearchEngine(
            indexer=indexer,
            parser=parser,
            relationship_builder=relationship_builder,
            hierarchy_manager=hierarchy_manager
        )
        
        assert engine.indexer == indexer
        assert engine.parser == parser
        assert engine.relationship_builder == relationship_builder
        assert engine.hierarchy_manager == hierarchy_manager
    
    def test_index_concepts(self):
        """Test concept indexing."""
        concepts = [
            Mock(id='concept1', name='Concept1'),
            Mock(id='concept2', name='Concept2')
        ]
        
        # Mock the indexer
        self.engine.indexer.create_search_index = Mock()
        
        self.engine.index_concepts(concepts)
        
        assert self.engine.concepts == concepts
        assert self.engine.is_indexed == True
        self.engine.indexer.create_search_index.assert_called_once_with(concepts)
    
    def test_search_not_indexed(self):
        """Test search without indexing."""
        with pytest.raises(ValueError, match="Concepts not indexed"):
            self.engine.search("test query")
    
    @patch('time.time')
    def test_search_basic(self, mock_time):
        """Test basic search functionality."""
        # Setup time mocking
        mock_time.side_effect = [0.0, 0.1]  # Start and end times
        
        # Setup concepts
        concepts = [Mock(id='concept1', name='Assets')]
        self.engine.concepts = concepts
        self.engine.is_indexed = True
        
        # Mock parser
        parsed_query = ParsedQuery(
            original_query='find assets',
            query_type=QueryType.CONCEPT_SEARCH,
            intent=QueryIntent.FIND,
            search_terms=['assets'],
            filters={},
            modifiers={},
            confidence=0.8
        )
        self.engine.parser.parse_query = Mock(return_value=parsed_query)
        
        # Mock search results
        search_result = SearchResult(
            concept=concepts[0],
            score=0.9,
            matched_fields=['name'],
            matched_terms=['assets'],
            snippet='Assets concept'
        )
        self.engine.indexer.search_concepts = Mock(return_value=[search_result])
        
        # Perform search
        response = self.engine.search('find assets')
        
        assert isinstance(response, SearchResponse)
        assert len(response.results) == 1
        assert response.results[0] == search_result
        assert response.query_info == parsed_query
        assert response.total_results == 1
        assert response.search_time_ms == 100.0  # 0.1 seconds = 100ms
    
    def test_search_with_suggestions(self):
        """Test search with suggestions enabled."""
        # Setup
        concepts = [Mock(id='concept1', name='Assets')]
        self.engine.concepts = concepts
        self.engine.is_indexed = True
        
        # Mock components
        parsed_query = Mock(
            query_type=QueryType.CONCEPT_SEARCH,
            modifiers={}
        )
        self.engine.parser.parse_query = Mock(return_value=parsed_query)
        self.engine.indexer.search_concepts = Mock(return_value=[])
        
        # Mock suggestion methods
        self.engine._generate_suggestions = Mock(return_value=['suggestion1', 'suggestion2'])
        self.engine._generate_related_queries = Mock(return_value=['related1', 'related2'])
        
        response = self.engine.search('test query', include_suggestions=True)
        
        assert response.suggestions == ['suggestion1', 'suggestion2']
        assert response.related_queries == ['related1', 'related2']
    
    def test_search_without_suggestions(self):
        """Test search without suggestions."""
        # Setup
        concepts = [Mock(id='concept1', name='Assets')]
        self.engine.concepts = concepts
        self.engine.is_indexed = True
        
        # Mock components
        parsed_query = Mock(
            query_type=QueryType.CONCEPT_SEARCH,
            modifiers={}
        )
        self.engine.parser.parse_query = Mock(return_value=parsed_query)
        self.engine.indexer.search_concepts = Mock(return_value=[])
        
        response = self.engine.search('test query', include_suggestions=False)
        
        assert response.suggestions == []
        assert response.related_queries == []
    
    def test_handle_concept_search(self):
        """Test concept search handling."""
        parsed_query = ParsedQuery(
            original_query='find assets',
            query_type=QueryType.CONCEPT_SEARCH,
            intent=QueryIntent.FIND,
            search_terms=['assets'],
            filters={'taxonomy_source': 'GAAP'},
            modifiers={},
            confidence=0.8
        )
        
        # Mock indexer
        expected_results = [Mock()]
        self.engine.indexer.search_concepts = Mock(return_value=expected_results)
        
        results = self.engine._handle_concept_search(parsed_query, 20)
        
        assert results == expected_results
        self.engine.indexer.search_concepts.assert_called_once_with(
            'assets',
            max_results=20,
            filters={'taxonomy_source': 'GAAP'}
        )
    
    def test_handle_hierarchy_query(self):
        """Test hierarchy query handling."""
        parsed_query = ParsedQuery(
            original_query='show children of assets',
            query_type=QueryType.HIERARCHY_QUERY,
            intent=QueryIntent.LIST,
            search_terms=['assets'],
            filters={},
            modifiers={},
            confidence=0.8
        )
        
        # Mock hierarchy manager
        mock_concept = Mock(id='assets_concept', name='Assets')
        mock_child_node = Mock(concept=Mock(id='child1', name='CurrentAssets'))
        
        self.engine.hierarchy_manager = Mock()
        self.engine.hierarchy_manager.get_concept_children = Mock(return_value=[mock_child_node])
        
        # Mock indexer to find the target concept
        search_result = SearchResult(
            concept=mock_concept,
            score=0.9,
            matched_fields=['name'],
            matched_terms=['assets'],
            snippet='Assets'
        )
        self.engine.indexer.search_concepts = Mock(return_value=[search_result])
        
        results = self.engine._handle_hierarchy_query(parsed_query)
        
        assert len(results) == 1
        assert results[0].concept.id == 'child1'
        assert 'child' in results[0].matched_terms
    
    def test_handle_calculation_query(self):
        """Test calculation query handling."""
        parsed_query = ParsedQuery(
            original_query='what includes assets',
            query_type=QueryType.CALCULATION_QUERY,
            intent=QueryIntent.SHOW,
            search_terms=['assets'],
            filters={},
            modifiers={},
            confidence=0.8
        )
        
        # Mock relationship builder
        mock_concept = Mock(id='assets_concept', name='Assets')
        mock_calc_rule = Mock(
            parent_concept='total_assets',
            child_concepts=['current_assets', 'noncurrent_assets'],
            weights={'current_assets': 1.0, 'noncurrent_assets': 1.0}
        )
        
        self.engine.relationship_builder = Mock()
        self.engine.relationship_builder.get_calculation_chain = Mock(return_value=[mock_calc_rule])
        
        # Mock indexer
        search_result = SearchResult(
            concept=mock_concept,
            score=0.9,
            matched_fields=['name'],
            matched_terms=['assets'],
            snippet='Assets'
        )
        self.engine.indexer.search_concepts = Mock(return_value=[search_result])
        self.engine.indexer.concepts_by_id = {
            'total_assets': Mock(id='total_assets', name='TotalAssets'),
            'current_assets': Mock(id='current_assets', name='CurrentAssets'),
            'noncurrent_assets': Mock(id='noncurrent_assets', name='NoncurrentAssets')
        }
        
        results = self.engine._handle_calculation_query(parsed_query)
        
        assert len(results) == 3  # Parent + 2 children
        assert any(r.concept.id == 'total_assets' for r in results)
        assert any(r.concept.id == 'current_assets' for r in results)
        assert any(r.concept.id == 'noncurrent_assets' for r in results)
    
    def test_apply_modifiers(self):
        """Test modifier application."""
        # Create test results
        results = [
            SearchResult(
                concept=Mock(name='ZConcept', abstract=True),
                score=0.9,
                matched_fields=[],
                matched_terms=[]
            ),
            SearchResult(
                concept=Mock(name='AConcept', abstract=False),
                score=0.8,
                matched_fields=[],
                matched_terms=[]
            ),
            SearchResult(
                concept=Mock(name='BConcept', abstract=False),
                score=0.7,
                matched_fields=[],
                matched_terms=[]
            )
        ]
        
        # Test exclude abstract
        modifiers = {'abstract_filter': 'exclude_abstract'}
        filtered = self.engine._apply_modifiers(results, modifiers)
        assert len(filtered) == 2
        assert all(not r.concept.abstract for r in filtered)
        
        # Test sort by name
        modifiers = {'sort_by': 'name'}
        sorted_results = self.engine._apply_modifiers(results, modifiers)
        names = [r.concept.name for r in sorted_results]
        assert names == ['AConcept', 'BConcept', 'ZConcept']
        
        # Test limit
        modifiers = {'limit': 2}
        limited = self.engine._apply_modifiers(results, modifiers)
        assert len(limited) == 2
    
    def test_find_similar(self):
        """Test finding similar concepts."""
        self.engine.is_indexed = True
        
        expected_results = [Mock()]
        self.engine.indexer.find_similar_concepts = Mock(return_value=expected_results)
        
        results = self.engine.find_similar('concept_id')
        
        assert results == expected_results
        self.engine.indexer.find_similar_concepts.assert_called_once_with('concept_id', 10)
    
    def test_get_suggestions(self):
        """Test getting search suggestions."""
        self.engine.is_indexed = True
        
        expected_suggestions = ['suggestion1', 'suggestion2']
        self.engine.indexer.get_search_suggestions = Mock(return_value=expected_suggestions)
        
        suggestions = self.engine.get_suggestions('partial')
        
        assert suggestions == expected_suggestions
        self.engine.indexer.get_search_suggestions.assert_called_once_with('partial', 10)
    
    def test_get_suggestions_not_indexed(self):
        """Test getting suggestions when not indexed."""
        self.engine.is_indexed = False
        
        suggestions = self.engine.get_suggestions('partial')
        
        assert suggestions == []
    
    def test_explain_search(self):
        """Test search explanation."""
        query = "find gaap assets"
        
        # Mock parser methods
        self.engine.parser._normalize_query = Mock(return_value="find gaap assets")
        self.engine.parser.expand_abbreviations = Mock(return_value="find gaap assets")
        self.engine.parser.extract_entity_mentions = Mock(return_value=[])
        
        parsed_query = ParsedQuery(
            original_query=query,
            query_type=QueryType.CONCEPT_SEARCH,
            intent=QueryIntent.FIND,
            search_terms=['assets'],
            filters={'taxonomy_source': 'gaap'},
            modifiers={},
            confidence=0.8
        )
        self.engine.parser.parse_query = Mock(return_value=parsed_query)
        
        explanation = self.engine.explain_search(query)
        
        assert explanation['original_query'] == query
        assert explanation['query_type'] == 'concept_search'
        assert explanation['intent'] == 'find'
        assert explanation['search_terms'] == ['assets']
        assert explanation['filters'] == {'taxonomy_source': 'gaap'}
        assert explanation['confidence'] == 0.8
    
    def test_generate_suggestions(self):
        """Test suggestion generation."""
        query = "find assets"
        parsed_query = Mock(search_terms=['assets'])
        
        # Mock parser and indexer
        self.engine.parser.suggest_corrections = Mock(return_value=['find assetz'])
        self.engine.indexer.get_search_suggestions = Mock(return_value=['assets', 'asset'])
        
        suggestions = self.engine._generate_suggestions(query, parsed_query)
        
        assert isinstance(suggestions, list)
        assert len(suggestions) <= 10
    
    def test_generate_related_queries(self):
        """Test related query generation."""
        query = "find assets"
        results = [
            SearchResult(
                concept=Mock(
                    name='Assets',
                    taxonomy_source='GAAP',
                    data_type='monetary',
                    balance_type=Mock(value='debit')
                ),
                score=0.9,
                matched_fields=[],
                matched_terms=[]
            )
        ]
        
        related_queries = self.engine._generate_related_queries(query, results)
        
        assert isinstance(related_queries, list)
        assert len(related_queries) <= 8
        assert any('similar to Assets' in q for q in related_queries)
        assert any('children of Assets' in q for q in related_queries)
    
    def test_get_search_statistics(self):
        """Test search statistics."""
        # Test not indexed
        stats = self.engine.get_search_statistics()
        assert stats['indexed'] == False
        
        # Test indexed
        self.engine.is_indexed = True
        self.engine.concepts = [Mock(), Mock()]
        self.engine.indexer.text_index = Mock(term_to_concepts={'term1': set(), 'term2': set()})
        self.engine.indexer.synonym_map = Mock(term_to_synonyms={'term1': set()})
        self.engine.indexer.search_cache = {'query1': []}
        
        stats = self.engine.get_search_statistics()
        
        assert stats['indexed'] == True
        assert stats['total_concepts'] == 2
        assert stats['index_statistics']['unique_terms'] == 2
        assert stats['index_statistics']['synonym_mappings'] == 1
        assert stats['cache_statistics']['cached_searches'] == 1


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
            taxonomy_source='GAAP',
            labels={'standard': 'Assets'}
        ),
        Concept(
            id='gaap:CurrentAssets',
            name='CurrentAssets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP',
            labels={'standard': 'Current Assets'}
        ),
        Concept(
            id='gaap:Revenue',
            name='Revenue',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.DURATION,
            balance_type=BalanceType.CREDIT,
            taxonomy_source='GAAP',
            labels={'standard': 'Revenue'}
        )
    ]


def test_search_engine_integration(sample_concepts):
    """Integration test for search engine."""
    engine = SearchEngine()
    
    # Index concepts
    engine.index_concepts(sample_concepts)
    
    # Test basic search
    response = engine.search('assets')
    assert isinstance(response, SearchResponse)
    assert len(response.results) > 0
    assert response.total_results > 0
    assert response.search_time_ms >= 0
    
    # Test search with filters
    response = engine.search('gaap monetary concepts')
    assert isinstance(response, SearchResponse)
    
    # Test similarity search
    similar = engine.find_similar('gaap:Assets')
    assert isinstance(similar, list)
    
    # Test suggestions
    suggestions = engine.get_suggestions('ass')
    assert isinstance(suggestions, list)
    
    # Test explanation
    explanation = engine.explain_search('find assets')
    assert isinstance(explanation, dict)
    assert 'original_query' in explanation
    
    # Test statistics
    stats = engine.get_search_statistics()
    assert stats['indexed'] == True
    assert stats['total_concepts'] == len(sample_concepts)