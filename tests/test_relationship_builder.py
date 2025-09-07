"""Tests for relationship builder functionality."""

import pytest
import networkx as nx
from unittest.mock import Mock

from taxonomy_kb.core.relationship_builder import RelationshipBuilder
from taxonomy_kb.models.base import (
    Concept, Relationship, CalculationRule, HierarchyNode, 
    LinkbaseData, RelationshipType, PeriodType, BalanceType
)


class TestRelationshipBuilder:
    """Test cases for RelationshipBuilder class."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.builder = RelationshipBuilder()
    
    def test_init(self):
        """Test builder initialization."""
        assert isinstance(self.builder.presentation_graph, nx.DiGraph)
        assert isinstance(self.builder.calculation_graph, nx.DiGraph)
        assert isinstance(self.builder.definition_graph, nx.DiGraph)
        assert isinstance(self.builder.unified_graph, nx.DiGraph)
        assert self.builder.relationships == []
        assert self.builder.calculation_rules == []
        assert self.builder.hierarchies == {}
    
    def test_extract_concept_id(self):
        """Test concept ID extraction from href."""
        assert self.builder._extract_concept_id('us-gaap-2025.xsd#us-gaap_Assets') == 'us-gaap_Assets'
        assert self.builder._extract_concept_id('#Assets') == 'Assets'
        assert self.builder._extract_concept_id('file.xsd') == 'file'
        assert self.builder._extract_concept_id('path/to/file.xsd') == 'file'
    
    def test_extract_presentation_relationships(self):
        """Test presentation relationship extraction."""
        presentation_links = [{
            'type': 'presentationLink',
            'role': 'http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition',
            'locators': [
                {'label': 'loc_Assets', 'href': 'us-gaap-2025.xsd#us-gaap_Assets'},
                {'label': 'loc_CurrentAssets', 'href': 'us-gaap-2025.xsd#us-gaap_CurrentAssets'}
            ],
            'arcs': [{
                'type': 'presentationArc',
                'from': 'loc_Assets',
                'to': 'loc_CurrentAssets',
                'order': 1.0,
                'use': 'optional',
                'priority': 0
            }],
            'resources': []
        }]
        
        relationships = self.builder._extract_presentation_relationships(presentation_links)
        
        assert len(relationships) == 1
        rel = relationships[0]
        assert rel.from_concept == 'us-gaap_Assets'
        assert rel.to_concept == 'us-gaap_CurrentAssets'
        assert rel.relationship_type == RelationshipType.PARENT_CHILD
        assert rel.order == 1.0
    
    def test_extract_calculation_relationships(self):
        """Test calculation relationship extraction."""
        calculation_links = [{
            'type': 'calculationLink',
            'role': 'http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition',
            'locators': [
                {'label': 'loc_Assets', 'href': 'us-gaap-2025.xsd#us-gaap_Assets'},
                {'label': 'loc_CurrentAssets', 'href': 'us-gaap-2025.xsd#us-gaap_CurrentAssets'},
                {'label': 'loc_NoncurrentAssets', 'href': 'us-gaap-2025.xsd#us-gaap_NoncurrentAssets'}
            ],
            'arcs': [
                {
                    'type': 'calculationArc',
                    'from': 'loc_Assets',
                    'to': 'loc_CurrentAssets',
                    'weight': '1.0',
                    'order': 1.0
                },
                {
                    'type': 'calculationArc',
                    'from': 'loc_Assets',
                    'to': 'loc_NoncurrentAssets',
                    'weight': '1.0',
                    'order': 2.0
                }
            ],
            'resources': []
        }]
        
        relationships = self.builder._extract_calculation_relationships(calculation_links)
        
        assert len(relationships) == 2
        
        # Check first relationship
        rel1 = relationships[0]
        assert rel1.from_concept == 'us-gaap_Assets'
        assert rel1.to_concept == 'us-gaap_CurrentAssets'
        assert rel1.relationship_type == RelationshipType.SUMMATION_ITEM
        assert rel1.weight == 1.0
        
        # Check second relationship
        rel2 = relationships[1]
        assert rel2.from_concept == 'us-gaap_Assets'
        assert rel2.to_concept == 'us-gaap_NoncurrentAssets'
        assert rel2.weight == 1.0
    
    def test_create_calculation_rules(self):
        """Test calculation rule creation."""
        relationships = [
            Relationship(
                from_concept='us-gaap_Assets',
                to_concept='us-gaap_CurrentAssets',
                relationship_type=RelationshipType.SUMMATION_ITEM,
                role='http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition',
                weight=1.0
            ),
            Relationship(
                from_concept='us-gaap_Assets',
                to_concept='us-gaap_NoncurrentAssets',
                relationship_type=RelationshipType.SUMMATION_ITEM,
                role='http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition',
                weight=1.0
            )
        ]
        
        rules = self.builder._create_calculation_rules(relationships)
        
        assert len(rules) == 1
        rule = rules[0]
        assert rule.parent_concept == 'us-gaap_Assets'
        assert len(rule.child_concepts) == 2
        assert 'us-gaap_CurrentAssets' in rule.child_concepts
        assert 'us-gaap_NoncurrentAssets' in rule.child_concepts
        assert rule.weights['us-gaap_CurrentAssets'] == 1.0
        assert rule.weights['us-gaap_NoncurrentAssets'] == 1.0
    
    def test_build_presentation_hierarchy(self):
        """Test presentation hierarchy building."""
        presentation_links = [{
            'type': 'presentationLink',
            'role': 'http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition',
            'locators': [
                {'label': 'loc_StatementAbstract', 'href': '#StatementAbstract'},
                {'label': 'loc_Assets', 'href': '#Assets'},
                {'label': 'loc_CurrentAssets', 'href': '#CurrentAssets'}
            ],
            'arcs': [
                {
                    'type': 'presentationArc',
                    'from': 'loc_StatementAbstract',
                    'to': 'loc_Assets',
                    'order': 1.0
                },
                {
                    'type': 'presentationArc',
                    'from': 'loc_Assets',
                    'to': 'loc_CurrentAssets',
                    'order': 1.0
                }
            ],
            'resources': []
        }]
        
        hierarchies = self.builder.build_presentation_hierarchy(presentation_links)
        
        assert len(hierarchies) == 1
        role = 'http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition'
        assert role in hierarchies
        
        # Check graph structure
        assert self.builder.presentation_graph.number_of_nodes() == 3
        assert self.builder.presentation_graph.number_of_edges() == 2
    
    def test_build_calculation_relationships(self):
        """Test calculation relationship building."""
        calculation_links = [{
            'type': 'calculationLink',
            'role': 'http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition',
            'locators': [
                {'label': 'loc_Assets', 'href': '#Assets'},
                {'label': 'loc_CurrentAssets', 'href': '#CurrentAssets'}
            ],
            'arcs': [{
                'type': 'calculationArc',
                'from': 'loc_Assets',
                'to': 'loc_CurrentAssets',
                'weight': '1.0',
                'order': 1.0
            }],
            'resources': []
        }]
        
        rules = self.builder.build_calculation_relationships(calculation_links)
        
        assert len(rules) == 1
        assert rules[0].parent_concept == 'Assets'
        assert 'CurrentAssets' in rules[0].child_concepts
        
        # Check graph structure
        assert self.builder.calculation_graph.number_of_nodes() == 2
        assert self.builder.calculation_graph.number_of_edges() == 1
    
    def test_get_concept_children(self):
        """Test getting concept children."""
        # Add some relationships to the presentation graph
        self.builder.presentation_graph.add_edge('Assets', 'CurrentAssets', 
                                                relationship=Mock(relationship_type=RelationshipType.PARENT_CHILD))
        self.builder.presentation_graph.add_edge('Assets', 'NoncurrentAssets',
                                                relationship=Mock(relationship_type=RelationshipType.PARENT_CHILD))
        
        children = self.builder.get_concept_children('Assets', RelationshipType.PARENT_CHILD)
        
        assert len(children) == 2
        assert 'CurrentAssets' in children
        assert 'NoncurrentAssets' in children
    
    def test_get_concept_parents(self):
        """Test getting concept parents."""
        # Add some relationships to the presentation graph
        self.builder.presentation_graph.add_edge('Assets', 'CurrentAssets',
                                                relationship=Mock(relationship_type=RelationshipType.PARENT_CHILD))
        
        parents = self.builder.get_concept_parents('CurrentAssets', RelationshipType.PARENT_CHILD)
        
        assert len(parents) == 1
        assert 'Assets' in parents
    
    def test_detect_circular_references(self):
        """Test circular reference detection."""
        # Create a circular reference
        self.builder.presentation_graph.add_edge('A', 'B')
        self.builder.presentation_graph.add_edge('B', 'C')
        self.builder.presentation_graph.add_edge('C', 'A')  # Creates cycle
        
        cycles = self.builder.detect_circular_references()
        
        assert len(cycles) > 0
        # Should detect the cycle A -> B -> C -> A
    
    def test_validate_calculation_rules(self):
        """Test calculation rule validation."""
        valid_rule = CalculationRule(
            parent_concept='Assets',
            child_concepts=['CurrentAssets', 'NoncurrentAssets'],
            weights={'CurrentAssets': 1.0, 'NoncurrentAssets': 1.0},
            role='test_role'
        )
        
        invalid_rule = CalculationRule(
            parent_concept='Liabilities',
            child_concepts=['CurrentLiabilities'],
            weights={},  # Missing weights
            role='test_role'
        )
        
        self.builder.calculation_rules = [valid_rule, invalid_rule]
        
        valid_rules, errors = self.builder.validate_calculation_rules()
        
        assert len(valid_rules) == 1
        assert len(errors) == 1
        assert valid_rules[0].parent_concept == 'Assets'
    
    def test_get_relationship_statistics(self):
        """Test relationship statistics."""
        # Add some test relationships
        self.builder.relationships = [
            Mock(relationship_type=RelationshipType.PARENT_CHILD),
            Mock(relationship_type=RelationshipType.SUMMATION_ITEM),
            Mock(relationship_type=RelationshipType.PARENT_CHILD)
        ]
        
        self.builder.calculation_rules = [Mock(), Mock()]
        self.builder.hierarchies = {'role1': Mock(), 'role2': Mock()}
        
        stats = self.builder.get_relationship_statistics()
        
        assert stats['total_relationships'] == 3
        assert stats['calculation_rules'] == 2
        assert stats['hierarchies'] == 2
        assert 'relationship_types' in stats
    
    def test_merge_relationships(self):
        """Test relationship merging."""
        # Add nodes to different graphs
        self.builder.presentation_graph.add_edge('A', 'B')
        self.builder.calculation_graph.add_edge('B', 'C')
        self.builder.definition_graph.add_edge('C', 'D')
        
        unified = self.builder.merge_relationships([])
        
        assert unified.number_of_nodes() == 4
        assert unified.number_of_edges() == 3
        assert unified.has_edge('A', 'B')
        assert unified.has_edge('B', 'C')
        assert unified.has_edge('C', 'D')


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
        ),
        Concept(
            id='gaap:NoncurrentAssets',
            name='NoncurrentAssets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP'
        )
    ]


def test_relationship_builder_integration(sample_concepts):
    """Integration test for relationship builder."""
    builder = RelationshipBuilder()
    
    # Create test linkbase data
    presentation_links = [{
        'type': 'presentationLink',
        'role': 'test_role',
        'locators': [
            {'label': 'loc_Assets', 'href': '#Assets'},
            {'label': 'loc_CurrentAssets', 'href': '#CurrentAssets'}
        ],
        'arcs': [{
            'type': 'presentationArc',
            'from': 'loc_Assets',
            'to': 'loc_CurrentAssets',
            'order': 1.0
        }],
        'resources': []
    }]
    
    # Build hierarchy
    hierarchies = builder.build_presentation_hierarchy(presentation_links)
    
    assert len(hierarchies) == 1
    assert 'test_role' in hierarchies
    
    # Test concept lookup
    children = builder.get_concept_children('Assets')
    assert 'CurrentAssets' in children