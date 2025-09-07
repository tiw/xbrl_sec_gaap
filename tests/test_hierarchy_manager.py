"""Tests for hierarchy manager functionality."""

import pytest
from unittest.mock import Mock

from taxonomy_kb.core.hierarchy_manager import HierarchyManager
from taxonomy_kb.models.base import Concept, HierarchyNode, PeriodType, BalanceType


class TestHierarchyManager:
    """Test cases for HierarchyManager class."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.manager = HierarchyManager()
    
    def test_init(self):
        """Test manager initialization."""
        assert self.manager.hierarchies == {}
        assert self.manager.concept_to_nodes == {}
        assert self.manager.role_hierarchies == {}
    
    def test_add_hierarchy(self):
        """Test adding a hierarchy."""
        # Create a simple hierarchy
        root_concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP'
        )
        
        child_concept = Concept(
            id='gaap:CurrentAssets',
            name='CurrentAssets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP'
        )
        
        root_node = HierarchyNode(concept=root_concept, level=0)
        child_node = HierarchyNode(concept=child_concept, level=1)
        root_node.add_child(child_node)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, root_node)
        
        assert role in self.manager.hierarchies
        assert self.manager.hierarchies[role] == root_node
        assert role in self.manager.role_hierarchies
    
    def test_get_hierarchy(self):
        """Test getting a hierarchy."""
        root_node = HierarchyNode(concept=Mock(id='test'), level=0)
        role = 'test_role'
        
        self.manager.add_hierarchy(role, root_node)
        
        retrieved = self.manager.get_hierarchy(role)
        assert retrieved == root_node
        
        # Test non-existent role
        assert self.manager.get_hierarchy('non_existent') is None
    
    def test_find_concept_nodes(self):
        """Test finding concept nodes."""
        concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP'
        )
        
        node = HierarchyNode(concept=concept, level=0)
        role = 'test_role'
        
        self.manager.add_hierarchy(role, node)
        
        found_nodes = self.manager.find_concept_nodes('gaap:Assets')
        
        assert len(found_nodes) == 1
        assert found_nodes[0][0] == role
        assert found_nodes[0][1] == node
    
    def test_get_concept_path(self):
        """Test getting concept path."""
        # Create a hierarchy: Root -> Parent -> Child
        root_concept = Mock(id='root')
        parent_concept = Mock(id='parent')
        child_concept = Mock(id='child')
        
        root_node = HierarchyNode(concept=root_concept, level=0)
        parent_node = HierarchyNode(concept=parent_concept, level=1)
        child_node = HierarchyNode(concept=child_concept, level=2)
        
        root_node.add_child(parent_node)
        parent_node.add_child(child_node)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, root_node)
        
        path = self.manager.get_concept_path('child', role)
        
        assert path == ['root', 'parent', 'child']
    
    def test_get_concept_children(self):
        """Test getting concept children."""
        parent_concept = Mock(id='parent')
        child1_concept = Mock(id='child1')
        child2_concept = Mock(id='child2')
        
        parent_node = HierarchyNode(concept=parent_concept, level=0)
        child1_node = HierarchyNode(concept=child1_concept, level=1)
        child2_node = HierarchyNode(concept=child2_concept, level=1)
        
        parent_node.add_child(child1_node)
        parent_node.add_child(child2_node)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, parent_node)
        
        children = self.manager.get_concept_children('parent', role)
        
        assert len(children) == 2
        child_ids = [child.concept.id for child in children]
        assert 'child1' in child_ids
        assert 'child2' in child_ids
    
    def test_get_concept_ancestors(self):
        """Test getting concept ancestors."""
        # Create hierarchy: Root -> Parent -> Child
        root_concept = Mock(id='root')
        parent_concept = Mock(id='parent')
        child_concept = Mock(id='child')
        
        root_node = HierarchyNode(concept=root_concept, level=0)
        parent_node = HierarchyNode(concept=parent_concept, level=1)
        child_node = HierarchyNode(concept=child_concept, level=2)
        
        root_node.add_child(parent_node)
        parent_node.add_child(child_node)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, root_node)
        
        ancestors = self.manager.get_concept_ancestors('child', role)
        
        assert len(ancestors) == 2
        ancestor_ids = [ancestor.concept.id for ancestor in ancestors]
        assert 'parent' in ancestor_ids
        assert 'root' in ancestor_ids
    
    def test_get_concept_siblings(self):
        """Test getting concept siblings."""
        parent_concept = Mock(id='parent')
        child1_concept = Mock(id='child1')
        child2_concept = Mock(id='child2')
        child3_concept = Mock(id='child3')
        
        parent_node = HierarchyNode(concept=parent_concept, level=0)
        child1_node = HierarchyNode(concept=child1_concept, level=1)
        child2_node = HierarchyNode(concept=child2_concept, level=1)
        child3_node = HierarchyNode(concept=child3_concept, level=1)
        
        parent_node.add_child(child1_node)
        parent_node.add_child(child2_node)
        parent_node.add_child(child3_node)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, parent_node)
        
        siblings = self.manager.get_concept_siblings('child1', role)
        
        assert len(siblings) == 2
        sibling_ids = [sibling.concept.id for sibling in siblings]
        assert 'child2' in sibling_ids
        assert 'child3' in sibling_ids
        assert 'child1' not in sibling_ids
    
    def test_traverse_hierarchy_breadth_first(self):
        """Test breadth-first hierarchy traversal."""
        # Create hierarchy: Root -> [Child1, Child2] -> [Grandchild1, Grandchild2]
        root = HierarchyNode(concept=Mock(id='root'), level=0)
        child1 = HierarchyNode(concept=Mock(id='child1'), level=1)
        child2 = HierarchyNode(concept=Mock(id='child2'), level=1)
        grandchild1 = HierarchyNode(concept=Mock(id='grandchild1'), level=2)
        grandchild2 = HierarchyNode(concept=Mock(id='grandchild2'), level=2)
        
        root.add_child(child1)
        root.add_child(child2)
        child1.add_child(grandchild1)
        child2.add_child(grandchild2)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, root)
        
        nodes = list(self.manager.traverse_hierarchy(role, 'breadth_first'))
        node_ids = [node.concept.id for node in nodes]
        
        # Should visit root, then children, then grandchildren
        assert node_ids == ['root', 'child1', 'child2', 'grandchild1', 'grandchild2']
    
    def test_traverse_hierarchy_depth_first(self):
        """Test depth-first hierarchy traversal."""
        # Create hierarchy: Root -> [Child1, Child2] -> [Grandchild1, Grandchild2]
        root = HierarchyNode(concept=Mock(id='root'), level=0)
        child1 = HierarchyNode(concept=Mock(id='child1'), level=1)
        child2 = HierarchyNode(concept=Mock(id='child2'), level=1)
        grandchild1 = HierarchyNode(concept=Mock(id='grandchild1'), level=2)
        
        root.add_child(child1)
        root.add_child(child2)
        child1.add_child(grandchild1)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, root)
        
        nodes = list(self.manager.traverse_hierarchy(role, 'depth_first'))
        node_ids = [node.concept.id for node in nodes]
        
        # Should visit in depth-first order
        assert len(node_ids) == 4
        assert node_ids[0] == 'root'
    
    def test_get_hierarchy_statistics(self):
        """Test hierarchy statistics."""
        # Create a simple hierarchy
        root = HierarchyNode(concept=Mock(id='root', abstract=True), level=0)
        child1 = HierarchyNode(concept=Mock(id='child1', abstract=False), level=1)
        child2 = HierarchyNode(concept=Mock(id='child2', abstract=False), level=1)
        
        root.add_child(child1)
        root.add_child(child2)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, root)
        
        stats = self.manager.get_hierarchy_statistics(role)
        
        assert stats['total_hierarchies'] == 1
        assert 'hierarchy_details' in stats
        assert role in stats['hierarchy_details']
        
        role_stats = stats['hierarchy_details'][role]
        assert role_stats['total_nodes'] == 3
        assert role_stats['max_depth'] == 1
        assert role_stats['leaf_nodes'] == 2
        assert role_stats['abstract_nodes'] == 1
        assert role_stats['concrete_nodes'] == 2
    
    def test_validate_hierarchies(self):
        """Test hierarchy validation."""
        # Create a valid hierarchy
        root = HierarchyNode(concept=Mock(id='root'), level=0)
        child = HierarchyNode(concept=Mock(id='child'), level=1)
        root.add_child(child)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, root)
        
        warnings, errors = self.manager.validate_hierarchies()
        
        # Should have no errors for a simple valid hierarchy
        assert isinstance(warnings, list)
        assert isinstance(errors, list)
    
    def test_export_hierarchy_json(self):
        """Test JSON export of hierarchy."""
        concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP'
        )
        
        root = HierarchyNode(concept=concept, level=0)
        role = 'test_role'
        
        self.manager.add_hierarchy(role, root)
        
        json_output = self.manager.export_hierarchy(role, 'json')
        
        assert isinstance(json_output, str)
        assert 'gaap:Assets' in json_output
        assert 'Assets' in json_output
        
        # Verify it's valid JSON
        import json
        data = json.loads(json_output)
        assert 'concept' in data
        assert data['concept']['id'] == 'gaap:Assets'
    
    def test_export_hierarchy_text(self):
        """Test text export of hierarchy."""
        concept = Mock(id='gaap:Assets', name='Assets')
        root = HierarchyNode(concept=concept, level=0)
        role = 'test_role'
        
        self.manager.add_hierarchy(role, root)
        
        text_output = self.manager.export_hierarchy(role, 'text')
        
        assert isinstance(text_output, str)
        assert 'Assets' in text_output
        assert 'gaap:Assets' in text_output
    
    def test_merge_hierarchies(self):
        """Test merging multiple hierarchies."""
        # Create two hierarchies
        root1 = HierarchyNode(concept=Mock(id='root1'), level=0)
        root2 = HierarchyNode(concept=Mock(id='root2'), level=0)
        
        self.manager.add_hierarchy('role1', root1)
        self.manager.add_hierarchy('role2', root2)
        
        merged = self.manager.merge_hierarchies(['role1', 'role2'], 'merged_role')
        
        assert 'merged_role' in self.manager.hierarchies
        assert len(merged.children) == 2
    
    def test_get_hierarchy_depth(self):
        """Test getting hierarchy depth."""
        # Create hierarchy with depth 2
        root = HierarchyNode(concept=Mock(id='root'), level=0)
        child = HierarchyNode(concept=Mock(id='child'), level=1)
        grandchild = HierarchyNode(concept=Mock(id='grandchild'), level=2)
        
        root.add_child(child)
        child.add_child(grandchild)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, root)
        
        depth = self.manager.get_hierarchy_depth(role)
        assert depth == 2
    
    def test_find_common_ancestor(self):
        """Test finding common ancestor."""
        # Create hierarchy: Root -> Parent -> [Child1, Child2]
        root = HierarchyNode(concept=Mock(id='root'), level=0)
        parent = HierarchyNode(concept=Mock(id='parent'), level=1)
        child1 = HierarchyNode(concept=Mock(id='child1'), level=2)
        child2 = HierarchyNode(concept=Mock(id='child2'), level=2)
        
        root.add_child(parent)
        parent.add_child(child1)
        parent.add_child(child2)
        
        role = 'test_role'
        self.manager.add_hierarchy(role, root)
        
        ancestor = self.manager.find_common_ancestor(['child1', 'child2'], role)
        
        assert ancestor is not None
        assert ancestor.concept.id == 'parent'


@pytest.fixture
def sample_hierarchy():
    """Sample hierarchy for testing."""
    root_concept = Concept(
        id='gaap:StatementAbstract',
        name='StatementAbstract',
        namespace='http://fasb.org/us-gaap/2025',
        data_type='string',
        period_type=PeriodType.INSTANT,
        abstract=True,
        taxonomy_source='GAAP'
    )
    
    assets_concept = Concept(
        id='gaap:Assets',
        name='Assets',
        namespace='http://fasb.org/us-gaap/2025',
        data_type='monetary',
        period_type=PeriodType.INSTANT,
        balance_type=BalanceType.DEBIT,
        taxonomy_source='GAAP'
    )
    
    current_assets_concept = Concept(
        id='gaap:CurrentAssets',
        name='CurrentAssets',
        namespace='http://fasb.org/us-gaap/2025',
        data_type='monetary',
        period_type=PeriodType.INSTANT,
        balance_type=BalanceType.DEBIT,
        taxonomy_source='GAAP'
    )
    
    root_node = HierarchyNode(concept=root_concept, level=0)
    assets_node = HierarchyNode(concept=assets_concept, level=1)
    current_assets_node = HierarchyNode(concept=current_assets_concept, level=2)
    
    root_node.add_child(assets_node)
    assets_node.add_child(current_assets_node)
    
    return root_node


def test_hierarchy_manager_integration(sample_hierarchy):
    """Integration test for hierarchy manager."""
    manager = HierarchyManager()
    role = 'http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition'
    
    manager.add_hierarchy(role, sample_hierarchy)
    
    # Test finding concepts
    nodes = manager.find_concept_nodes('gaap:Assets')
    assert len(nodes) == 1
    assert nodes[0][0] == role
    
    # Test getting path
    path = manager.get_concept_path('gaap:CurrentAssets', role)
    assert len(path) == 3
    assert path[-1] == 'gaap:CurrentAssets'
    
    # Test getting children
    children = manager.get_concept_children('gaap:Assets', role)
    assert len(children) == 1
    assert children[0].concept.id == 'gaap:CurrentAssets'
    
    # Test statistics
    stats = manager.get_hierarchy_statistics(role)
    assert stats['hierarchy_details'][role]['total_nodes'] == 3