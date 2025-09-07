"""Tests for knowledge graph database functionality."""

import pytest
import tempfile
import os
from unittest.mock import Mock

from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB
from taxonomy_kb.models.base import (
    Concept, Relationship, CalculationRule, HierarchyNode,
    PeriodType, BalanceType, RelationshipType
)
from taxonomy_kb.core.exceptions import StorageError, ConceptNotFoundError


class TestKnowledgeGraphDB:
    """Test cases for KnowledgeGraphDB class."""
    
    def setup_method(self):
        """Setup test fixtures."""
        # Use in-memory database for testing
        self.db = KnowledgeGraphDB(":memory:")
    
    def teardown_method(self):
        """Cleanup after tests."""
        if self.db:
            self.db.close()
    
    def test_init_memory_db(self):
        """Test initialization with in-memory database."""
        assert self.db.db_path == ":memory:"
        assert self.db.connection is not None
    
    def test_init_file_db(self):
        """Test initialization with file database."""
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            db_path = tmp.name
        
        try:
            db = KnowledgeGraphDB(db_path)
            assert db.db_path == db_path
            assert db.connection is not None
            db.close()
        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)
    
    def test_store_concepts(self):
        """Test storing concepts."""
        concepts = [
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
        
        result = self.db.store_concepts(concepts)
        assert result is True
        
        # Verify concepts were stored
        stored_concept = self.db.query_concept('gaap:Assets')
        assert stored_concept is not None
        assert stored_concept.name == 'Assets'
        assert stored_concept.period_type == PeriodType.INSTANT
        assert stored_concept.balance_type == BalanceType.DEBIT
        assert stored_concept.labels['standard'] == 'Assets'
    
    def test_store_relationships(self):
        """Test storing relationships."""
        # First store concepts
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
                id='gaap:CurrentAssets',
                name='CurrentAssets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP'
            )
        ]
        self.db.store_concepts(concepts)
        
        # Store relationships
        relationships = [
            Relationship(
                from_concept='gaap:Assets',
                to_concept='gaap:CurrentAssets',
                relationship_type=RelationshipType.PARENT_CHILD,
                role='http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition',
                order=1.0
            )
        ]
        
        result = self.db.store_relationships(relationships)
        assert result is True
        
        # Verify relationships were stored
        stored_relationships = self.db.query_relationships('gaap:Assets')
        assert len(stored_relationships) == 1
        assert stored_relationships[0].from_concept == 'gaap:Assets'
        assert stored_relationships[0].to_concept == 'gaap:CurrentAssets'
        assert stored_relationships[0].relationship_type == RelationshipType.PARENT_CHILD
    
    def test_store_calculation_rules(self):
        """Test storing calculation rules."""
        # First store concepts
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
                id='gaap:CurrentAssets',
                name='CurrentAssets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP'
            )
        ]
        self.db.store_concepts(concepts)
        
        # Store calculation rules
        rules = [
            CalculationRule(
                parent_concept='gaap:Assets',
                child_concepts=['gaap:CurrentAssets'],
                weights={'gaap:CurrentAssets': 1.0},
                role='http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition'
            )
        ]
        
        result = self.db.store_calculation_rules(rules)
        assert result is True
        
        # Verify calculation rules were stored
        stored_rules = self.db.get_calculation_chain('gaap:Assets')
        assert len(stored_rules) == 1
        assert stored_rules[0].parent_concept == 'gaap:Assets'
        assert 'gaap:CurrentAssets' in stored_rules[0].child_concepts
        assert stored_rules[0].weights['gaap:CurrentAssets'] == 1.0
    
    def test_query_concept_not_found(self):
        """Test querying non-existent concept."""
        result = self.db.query_concept('nonexistent:concept')
        assert result is None
    
    def test_query_concepts_with_filters(self):
        """Test querying concepts with filters."""
        # Store test concepts
        concepts = [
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
            ),
            Concept(
                id='srt:CustomConcept',
                name='CustomConcept',
                namespace='http://fasb.org/srt/2025',
                data_type='string',
                period_type=PeriodType.INSTANT,
                taxonomy_source='SRT'
            )
        ]
        self.db.store_concepts(concepts)
        
        # Test filter by taxonomy source
        gaap_concepts = self.db.query_concepts({'taxonomy_source': 'GAAP'})
        assert len(gaap_concepts) == 2
        assert all(c.taxonomy_source == 'GAAP' for c in gaap_concepts)
        
        # Test filter by data type
        monetary_concepts = self.db.query_concepts({'data_type': 'monetary'})
        assert len(monetary_concepts) == 2
        assert all(c.data_type == 'monetary' for c in monetary_concepts)
        
        # Test filter by period type
        instant_concepts = self.db.query_concepts({'period_type': 'instant'})
        assert len(instant_concepts) == 2
        assert all(c.period_type == PeriodType.INSTANT for c in instant_concepts)
        
        # Test filter by balance type
        debit_concepts = self.db.query_concepts({'balance_type': 'debit'})
        assert len(debit_concepts) == 1
        assert debit_concepts[0].balance_type == BalanceType.DEBIT
        
        # Test filter by abstract
        concrete_concepts = self.db.query_concepts({'abstract': False})
        assert len(concrete_concepts) == 3
        assert all(not c.abstract for c in concrete_concepts)
    
    def test_query_concepts_with_limit(self):
        """Test querying concepts with limit."""
        # Store test concepts
        concepts = [
            Concept(
                id=f'gaap:Concept{i}',
                name=f'Concept{i}',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='string',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP'
            ) for i in range(10)
        ]
        self.db.store_concepts(concepts)
        
        # Test limit
        limited_concepts = self.db.query_concepts(limit=5)
        assert len(limited_concepts) == 5
        
        # Test limit with offset
        offset_concepts = self.db.query_concepts(limit=3, offset=2)
        assert len(offset_concepts) == 3
    
    def test_search_concepts_by_text(self):
        """Test text search functionality."""
        # Store test concepts
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': 'Total Assets'},
                documentation='Sum of all assets'
            ),
            Concept(
                id='gaap:CurrentAssets',
                name='CurrentAssets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': 'Current Assets'}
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
        self.db.store_concepts(concepts)
        
        # Test search by name
        results = self.db.search_concepts_by_text('Assets')
        assert len(results) >= 2
        assert any(c.name == 'Assets' for c in results)
        assert any(c.name == 'CurrentAssets' for c in results)
        
        # Test search by label
        results = self.db.search_concepts_by_text('Total')
        assert len(results) >= 1
        assert any(c.name == 'Assets' for c in results)
        
        # Test search by documentation
        results = self.db.search_concepts_by_text('Sum')
        assert len(results) >= 1
        assert any(c.name == 'Assets' for c in results)
    
    def test_store_hierarchy(self):
        """Test storing hierarchy."""
        # Create test concepts
        root_concept = Concept(
            id='gaap:StatementAbstract',
            name='StatementAbstract',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='string',
            period_type=PeriodType.INSTANT,
            abstract=True,
            taxonomy_source='GAAP'
        )
        
        child_concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP'
        )
        
        # Store concepts first
        self.db.store_concepts([root_concept, child_concept])
        
        # Create hierarchy
        root_node = HierarchyNode(concept=root_concept, level=0)
        child_node = HierarchyNode(concept=child_concept, level=1)
        root_node.add_child(child_node)
        
        # Store hierarchy
        role = 'http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition'
        result = self.db.store_hierarchy(role, root_node)
        assert result is True
        
        # Test hierarchy traversal
        traversal_result = self.db.traverse_hierarchy('gaap:StatementAbstract')
        assert traversal_result['concept_id'] == 'gaap:StatementAbstract'
        assert len(traversal_result['hierarchies']) >= 1
    
    def test_get_statistics(self):
        """Test getting database statistics."""
        # Store some test data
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
                id='srt:CustomConcept',
                name='CustomConcept',
                namespace='http://fasb.org/srt/2025',
                data_type='string',
                period_type=PeriodType.INSTANT,
                taxonomy_source='SRT'
            )
        ]
        self.db.store_concepts(concepts)
        
        relationships = [
            Relationship(
                from_concept='gaap:Assets',
                to_concept='srt:CustomConcept',
                relationship_type=RelationshipType.PARENT_CHILD,
                role='test_role'
            )
        ]
        self.db.store_relationships(relationships)
        
        # Get statistics
        stats = self.db.get_statistics()
        
        assert stats['total_concepts'] == 2
        assert 'GAAP' in stats['concepts_by_taxonomy']
        assert 'SRT' in stats['concepts_by_taxonomy']
        assert stats['concepts_by_taxonomy']['GAAP'] == 1
        assert stats['concepts_by_taxonomy']['SRT'] == 1
        assert stats['total_relationships'] == 1
        assert 'parent-child' in stats['relationships_by_type']
    
    def test_transaction_rollback(self):
        """Test transaction rollback on error."""
        # Create a concept with invalid data to trigger an error
        invalid_concept = Mock()
        invalid_concept.id = None  # This should cause an error
        
        with pytest.raises(StorageError):
            self.db.store_concepts([invalid_concept])
        
        # Verify no data was stored
        stats = self.db.get_statistics()
        assert stats['total_concepts'] == 0
    
    def test_close_connection(self):
        """Test closing database connection."""
        self.db.close()
        assert self.db.connection is None
        
        # Attempting operations after close should fail
        with pytest.raises(AttributeError):
            self.db.query_concept('test')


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
            labels={'standard': 'Revenue'}
        )
    ]


def test_knowledge_graph_db_integration(sample_concepts):
    """Integration test for knowledge graph database."""
    db = KnowledgeGraphDB(":memory:")
    
    try:
        # Store concepts
        result = db.store_concepts(sample_concepts)
        assert result is True
        
        # Query concepts
        all_concepts = db.query_concepts()
        assert len(all_concepts) == len(sample_concepts)
        
        # Filter concepts
        gaap_concepts = db.query_concepts({'taxonomy_source': 'GAAP'})
        assert len(gaap_concepts) == len(sample_concepts)
        
        monetary_concepts = db.query_concepts({'data_type': 'monetary'})
        assert len(monetary_concepts) == len(sample_concepts)
        
        # Search concepts
        search_results = db.search_concepts_by_text('Assets')
        assert len(search_results) >= 2
        
        # Get statistics
        stats = db.get_statistics()
        assert stats['total_concepts'] == len(sample_concepts)
        assert stats['concepts_by_taxonomy']['GAAP'] == len(sample_concepts)
        
    finally:
        db.close()