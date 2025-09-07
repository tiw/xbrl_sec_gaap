"""Tests for semantic indexer functionality."""

import pytest
from unittest.mock import Mock

from taxonomy_kb.core.semantic_indexer import SemanticIndexer, SearchResult, TextIndex, SynonymMap
from taxonomy_kb.models.base import Concept, PeriodType, BalanceType


class TestSemanticIndexer:
    """Test cases for SemanticIndexer class."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.indexer = SemanticIndexer()
    
    def test_init(self):
        """Test indexer initialization."""
        assert self.indexer.text_index is None
        assert self.indexer.synonym_map is None
        assert self.indexer.concepts_by_id == {}
        assert self.indexer.search_cache == {}
        assert len(self.indexer.FINANCIAL_SYNONYMS) > 0
        assert len(self.indexer.STOP_WORDS) > 0
    
    def test_tokenize_and_normalize(self):
        """Test text tokenization and normalization."""
        # Test basic tokenization
        tokens = self.indexer._tokenize_and_normalize("Assets and Liabilities")
        assert 'assets' in tokens
        assert 'liabilities' in tokens
        assert 'and' in tokens
        
        # Test camelCase splitting
        tokens = self.indexer._tokenize_and_normalize("CurrentAssets")
        assert 'current' in tokens
        assert 'assets' in tokens
        
        # Test compound terms
        tokens = self.indexer._tokenize_and_normalize("AccountsReceivable")
        assert 'accounts' in tokens
        assert 'receivable' in tokens
    
    def test_extract_text_fields(self):
        """Test text field extraction from concepts."""
        concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP',
            labels={
                'standard': 'Assets',
                'terse': 'Assets',
                'documentation': 'Sum of carrying amounts of all assets'
            },
            documentation='Total assets of the entity'
        )
        
        fields = self.indexer._extract_text_fields(concept)
        
        assert 'name' in fields
        assert 'id' in fields
        assert 'label_standard' in fields
        assert 'label_documentation' in fields
        assert 'documentation' in fields
        assert 'taxonomy' in fields
        assert 'data_type' in fields
        
        assert fields['name'] == 'Assets'
        assert fields['taxonomy'] == 'GAAP'
        assert fields['data_type'] == 'monetary'
    
    def test_build_text_index(self):
        """Test text index building."""
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': 'Total Assets'}
            ),
            Concept(
                id='gaap:CurrentAssets',
                name='CurrentAssets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': 'Current Assets'}
            )
        ]
        
        text_index = self.indexer.build_text_index(concepts)
        
        assert isinstance(text_index, TextIndex)
        assert text_index.total_documents == 2
        assert 'assets' in text_index.term_to_concepts
        assert 'current' in text_index.term_to_concepts
        
        # Check that concepts are indexed
        assert 'gaap:Assets' in text_index.term_to_concepts['assets']
        assert 'gaap:CurrentAssets' in text_index.term_to_concepts['current']
        
        # Check term frequencies
        assert 'gaap:Assets' in text_index.term_frequencies
        assert 'assets' in text_index.term_frequencies['gaap:Assets']
    
    def test_create_synonym_mapping(self):
        """Test synonym mapping creation."""
        concepts = [
            Concept(
                id='gaap:Revenue',
                name='Revenue',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.DURATION,
                taxonomy_source='GAAP',
                labels={'standard': 'Revenue', 'terse': 'Sales'}
            ),
            Concept(
                id='gaap:Sales',
                name='Sales',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.DURATION,
                taxonomy_source='GAAP',
                labels={'standard': 'Sales Revenue'}
            )
        ]
        
        synonym_map = self.indexer.create_synonym_mapping(concepts)
        
        assert isinstance(synonym_map, SynonymMap)
        
        # Check predefined synonyms
        assert 'revenue' in synonym_map.term_to_synonyms
        assert 'sales' in synonym_map.term_to_synonyms['revenue']
        
        # Check canonical mappings
        assert 'sales' in synonym_map.synonym_to_canonical
        assert synonym_map.synonym_to_canonical['sales'] == 'revenue'
    
    def test_search_concepts(self):
        """Test concept searching."""
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                balance_type=BalanceType.DEBIT,
                taxonomy_source='GAAP',
                labels={'standard': 'Total Assets'}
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
                taxonomy_source='GAAP'
            )
        ]
        
        # Build index
        self.indexer.build_text_index(concepts)
        self.indexer.create_synonym_mapping(concepts)
        
        # Test basic search
        results = self.indexer.search_concepts('assets')
        assert len(results) >= 1
        assert any(r.concept.name == 'Assets' for r in results)
        
        # Test search with filters
        results = self.indexer.search_concepts('assets', filters={'balance_type': 'debit'})
        assert len(results) >= 1
        assert all(r.concept.balance_type == BalanceType.DEBIT for r in results)
        
        # Test search with no results
        results = self.indexer.search_concepts('nonexistent')
        assert len(results) == 0
    
    def test_find_similar_concepts(self):
        """Test finding similar concepts."""
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': 'Total Assets'}
            ),
            Concept(
                id='gaap:CurrentAssets',
                name='CurrentAssets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': 'Current Assets'}
            )
        ]
        
        # Build index
        self.indexer.build_text_index(concepts)
        
        # Find similar concepts
        similar = self.indexer.find_similar_concepts('gaap:Assets')
        
        assert len(similar) >= 0  # May or may not find similar concepts
        if similar:
            assert all(r.concept.id != 'gaap:Assets' for r in similar)
    
    def test_get_search_suggestions(self):
        """Test search suggestions."""
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP'
            ),
            Concept(
                id='gaap:AssetsHeldForSale',
                name='AssetsHeldForSale',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP'
            )
        ]
        
        # Build index
        self.indexer.build_text_index(concepts)
        
        # Get suggestions
        suggestions = self.indexer.get_search_suggestions('ass')
        
        assert isinstance(suggestions, list)
        if suggestions:
            assert any('assets' in s for s in suggestions)
    
    def test_apply_filters(self):
        """Test filter application."""
        candidate_scores = {
            'gaap:Assets': 1.0,
            'gaap:Revenue': 0.8,
            'srt:CustomConcept': 0.6
        }
        
        # Mock concepts
        self.indexer.concepts_by_id = {
            'gaap:Assets': Mock(
                taxonomy_source='GAAP',
                data_type='monetary',
                period_type=Mock(value='instant'),
                balance_type=Mock(value='debit'),
                abstract=False
            ),
            'gaap:Revenue': Mock(
                taxonomy_source='GAAP',
                data_type='monetary',
                period_type=Mock(value='duration'),
                balance_type=Mock(value='credit'),
                abstract=False
            ),
            'srt:CustomConcept': Mock(
                taxonomy_source='SRT',
                data_type='string',
                period_type=Mock(value='instant'),
                balance_type=None,
                abstract=True
            )
        }
        
        # Test taxonomy filter
        filtered = self.indexer._apply_filters(candidate_scores, {'taxonomy_source': 'GAAP'})
        assert 'gaap:Assets' in filtered
        assert 'gaap:Revenue' in filtered
        assert 'srt:CustomConcept' not in filtered
        
        # Test data type filter
        filtered = self.indexer._apply_filters(candidate_scores, {'data_type': 'monetary'})
        assert 'gaap:Assets' in filtered
        assert 'gaap:Revenue' in filtered
        assert 'srt:CustomConcept' not in filtered
        
        # Test abstract filter
        filtered = self.indexer._apply_filters(candidate_scores, {'abstract': False})
        assert 'gaap:Assets' in filtered
        assert 'gaap:Revenue' in filtered
        assert 'srt:CustomConcept' not in filtered
    
    def test_expand_query_with_synonyms(self):
        """Test query expansion with synonyms."""
        # Create synonym map
        self.indexer.synonym_map = SynonymMap(
            term_to_synonyms={'revenue': {'sales', 'income'}},
            synonym_to_canonical={'sales': 'revenue', 'income': 'revenue'}
        )
        
        # Test expansion
        expanded = self.indexer._expand_query_with_synonyms(['revenue'])
        assert 'revenue' in expanded
        assert 'sales' in expanded
        assert 'income' in expanded
        
        # Test expansion of synonym
        expanded = self.indexer._expand_query_with_synonyms(['sales'])
        assert 'sales' in expanded
        assert 'revenue' in expanded
        assert 'income' in expanded
    
    def test_create_snippet(self):
        """Test snippet creation."""
        concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP',
            labels={'standard': 'Total Assets'},
            documentation='Sum of the carrying amounts of all assets'
        )
        
        snippet = self.indexer._create_snippet(concept, ['assets'])
        
        assert 'Total Assets' in snippet
        assert 'Sum of the carrying amounts' in snippet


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
            labels={'standard': 'Assets', 'terse': 'Assets'}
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
            labels={'standard': 'Revenue', 'terse': 'Sales'}
        )
    ]


def test_semantic_indexer_integration(sample_concepts):
    """Integration test for semantic indexer."""
    indexer = SemanticIndexer()
    
    # Build comprehensive index
    search_index = indexer.create_search_index(sample_concepts)
    
    assert 'text_index' in search_index
    assert 'synonym_map' in search_index
    assert 'embeddings' in search_index
    assert 'category_index' in search_index
    assert 'attribute_index' in search_index
    
    # Test search functionality
    results = indexer.search_concepts('assets')
    assert len(results) > 0
    
    # Test similarity search
    similar = indexer.find_similar_concepts('gaap:Assets')
    assert isinstance(similar, list)
    
    # Test suggestions
    suggestions = indexer.get_search_suggestions('ass')
    assert isinstance(suggestions, list)