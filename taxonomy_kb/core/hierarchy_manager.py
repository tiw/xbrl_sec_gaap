"""Hierarchy manager for managing concept hierarchies and traversal."""

from typing import Dict, List, Optional, Set, Tuple, Any, Iterator
from collections import deque
import json

from ..models.base import Concept, HierarchyNode, Relationship, RelationshipType
from ..core.logging_config import LoggerMixin
from ..core.exceptions import ConceptNotFoundError, CircularReferenceError


class HierarchyManager(LoggerMixin):
    """Manages concept hierarchies and provides traversal operations."""
    
    def __init__(self):
        """Initialize the hierarchy manager."""
        self.hierarchies: Dict[str, HierarchyNode] = {}
        self.concept_to_nodes: Dict[str, List[HierarchyNode]] = {}
        self.role_hierarchies: Dict[str, Dict[str, HierarchyNode]] = {}
    
    def add_hierarchy(self, role: str, hierarchy: HierarchyNode) -> None:
        """Add a hierarchy for a specific role."""
        self.hierarchies[role] = hierarchy
        
        if role not in self.role_hierarchies:
            self.role_hierarchies[role] = {}
        
        # Index all nodes in the hierarchy
        self._index_hierarchy_nodes(hierarchy, role)
        
        self.logger.info(f"Added hierarchy for role {role}")
    
    def get_hierarchy(self, role: str) -> Optional[HierarchyNode]:
        """Get hierarchy for a specific role."""
        return self.hierarchies.get(role)
    
    def find_concept_nodes(self, concept_id: str) -> List[Tuple[str, HierarchyNode]]:
        """Find all nodes containing a specific concept across all hierarchies."""
        nodes = []
        
        for role, hierarchy in self.hierarchies.items():
            node = self._find_concept_in_hierarchy(hierarchy, concept_id)
            if node:
                nodes.append((role, node))
        
        return nodes
    
    def get_concept_path(self, concept_id: str, role: str = None) -> List[str]:
        """Get the path from root to a concept."""
        if role:
            hierarchy = self.hierarchies.get(role)
            if hierarchy:
                node = self._find_concept_in_hierarchy(hierarchy, concept_id)
                if node:
                    return node.get_path()
        else:
            # Search all hierarchies
            for hierarchy in self.hierarchies.values():
                node = self._find_concept_in_hierarchy(hierarchy, concept_id)
                if node:
                    return node.get_path()
        
        return []
    
    def get_concept_children(self, concept_id: str, role: str = None, 
                           max_depth: int = 1) -> List[HierarchyNode]:
        """Get children of a concept up to specified depth."""
        children = []
        
        hierarchies_to_search = [self.hierarchies[role]] if role and role in self.hierarchies else self.hierarchies.values()
        
        for hierarchy in hierarchies_to_search:
            node = self._find_concept_in_hierarchy(hierarchy, concept_id)
            if node:
                children.extend(self._get_descendants(node, max_depth))
        
        return children
    
    def get_concept_ancestors(self, concept_id: str, role: str = None) -> List[HierarchyNode]:
        """Get all ancestors of a concept."""
        ancestors = []
        
        hierarchies_to_search = [self.hierarchies[role]] if role and role in self.hierarchies else self.hierarchies.values()
        
        for hierarchy in hierarchies_to_search:
            node = self._find_concept_in_hierarchy(hierarchy, concept_id)
            if node:
                current = node.parent
                while current:
                    ancestors.append(current)
                    current = current.parent
        
        return ancestors
    
    def get_concept_siblings(self, concept_id: str, role: str = None) -> List[HierarchyNode]:
        """Get siblings of a concept."""
        siblings = []
        
        hierarchies_to_search = [self.hierarchies[role]] if role and role in self.hierarchies else self.hierarchies.values()
        
        for hierarchy in hierarchies_to_search:
            node = self._find_concept_in_hierarchy(hierarchy, concept_id)
            if node and node.parent:
                siblings.extend([child for child in node.parent.children if child != node])
        
        return siblings
    
    def traverse_hierarchy(self, role: str, traversal_type: str = 'breadth_first') -> Iterator[HierarchyNode]:
        """Traverse hierarchy using specified traversal method."""
        hierarchy = self.hierarchies.get(role)
        if not hierarchy:
            return
        
        if traversal_type == 'breadth_first':
            yield from self._breadth_first_traversal(hierarchy)
        elif traversal_type == 'depth_first':
            yield from self._depth_first_traversal(hierarchy)
        elif traversal_type == 'pre_order':
            yield from self._pre_order_traversal(hierarchy)
        elif traversal_type == 'post_order':
            yield from self._post_order_traversal(hierarchy)
        else:
            raise ValueError(f"Unknown traversal type: {traversal_type}")
    
    def get_hierarchy_statistics(self, role: str = None) -> Dict[str, Any]:
        """Get statistics about hierarchies."""
        if role:
            hierarchies = {role: self.hierarchies[role]} if role in self.hierarchies else {}
        else:
            hierarchies = self.hierarchies
        
        stats = {
            'total_hierarchies': len(hierarchies),
            'hierarchy_details': {}
        }
        
        for role_name, hierarchy in hierarchies.items():
            hierarchy_stats = self._calculate_hierarchy_stats(hierarchy)
            stats['hierarchy_details'][role_name] = hierarchy_stats
        
        return stats
    
    def validate_hierarchies(self) -> Tuple[List[str], List[str]]:
        """Validate all hierarchies for consistency."""
        warnings = []
        errors = []
        
        for role, hierarchy in self.hierarchies.items():
            try:
                hierarchy_warnings, hierarchy_errors = self._validate_hierarchy(hierarchy, role)
                warnings.extend(hierarchy_warnings)
                errors.extend(hierarchy_errors)
            except Exception as e:
                errors.append(f"Error validating hierarchy {role}: {str(e)}")
        
        self.logger.info(f"Hierarchy validation: {len(warnings)} warnings, {len(errors)} errors")
        return warnings, errors
    
    def export_hierarchy(self, role: str, format: str = 'json') -> str:
        """Export hierarchy in specified format."""
        hierarchy = self.hierarchies.get(role)
        if not hierarchy:
            raise ConceptNotFoundError(f"Hierarchy not found for role: {role}")
        
        if format == 'json':
            return self._export_hierarchy_json(hierarchy)
        elif format == 'xml':
            return self._export_hierarchy_xml(hierarchy)
        elif format == 'text':
            return self._export_hierarchy_text(hierarchy)
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    def merge_hierarchies(self, roles: List[str], new_role: str) -> HierarchyNode:
        """Merge multiple hierarchies into a new one."""
        hierarchies_to_merge = []
        
        for role in roles:
            if role in self.hierarchies:
                hierarchies_to_merge.append(self.hierarchies[role])
        
        if not hierarchies_to_merge:
            raise ValueError("No valid hierarchies found to merge")
        
        # Create a new root node
        merged_root = HierarchyNode(
            concept=None,  # Virtual root
            level=0
        )
        
        # Add all hierarchies as children
        for hierarchy in hierarchies_to_merge:
            merged_root.add_child(hierarchy)
        
        # Add to manager
        self.add_hierarchy(new_role, merged_root)
        
        self.logger.info(f"Merged {len(hierarchies_to_merge)} hierarchies into role {new_role}")
        return merged_root
    
    def find_common_ancestor(self, concept_ids: List[str], role: str = None) -> Optional[HierarchyNode]:
        """Find the lowest common ancestor of multiple concepts."""
        if len(concept_ids) < 2:
            return None
        
        hierarchies_to_search = [self.hierarchies[role]] if role and role in self.hierarchies else self.hierarchies.values()
        
        for hierarchy in hierarchies_to_search:
            # Find all nodes
            nodes = []
            for concept_id in concept_ids:
                node = self._find_concept_in_hierarchy(hierarchy, concept_id)
                if node:
                    nodes.append(node)
            
            if len(nodes) == len(concept_ids):
                # All concepts found in this hierarchy
                return self._find_lowest_common_ancestor(nodes)
        
        return None
    
    def get_hierarchy_depth(self, role: str) -> int:
        """Get the maximum depth of a hierarchy."""
        hierarchy = self.hierarchies.get(role)
        if not hierarchy:
            return 0
        
        return self._calculate_max_depth(hierarchy)
    
    def _index_hierarchy_nodes(self, node: HierarchyNode, role: str) -> None:
        """Index all nodes in a hierarchy for quick lookup."""
        if node.concept:
            concept_id = node.concept.id
            if concept_id not in self.concept_to_nodes:
                self.concept_to_nodes[concept_id] = []
            self.concept_to_nodes[concept_id].append(node)
            
            self.role_hierarchies[role][concept_id] = node
        
        for child in node.children:
            self._index_hierarchy_nodes(child, role)
    
    def _find_concept_in_hierarchy(self, hierarchy: HierarchyNode, concept_id: str) -> Optional[HierarchyNode]:
        """Find a concept in the hierarchy tree."""
        if hierarchy.concept and hierarchy.concept.id == concept_id:
            return hierarchy
        
        for child in hierarchy.children:
            result = self._find_concept_in_hierarchy(child, concept_id)
            if result:
                return result
        
        return None
    
    def _get_descendants(self, node: HierarchyNode, max_depth: int) -> List[HierarchyNode]:
        """Get descendants up to specified depth."""
        descendants = []
        
        if max_depth <= 0:
            return descendants
        
        for child in node.children:
            descendants.append(child)
            if max_depth > 1:
                descendants.extend(self._get_descendants(child, max_depth - 1))
        
        return descendants
    
    def _breadth_first_traversal(self, root: HierarchyNode) -> Iterator[HierarchyNode]:
        """Breadth-first traversal of hierarchy."""
        queue = deque([root])
        
        while queue:
            node = queue.popleft()
            yield node
            queue.extend(node.children)
    
    def _depth_first_traversal(self, root: HierarchyNode) -> Iterator[HierarchyNode]:
        """Depth-first traversal of hierarchy."""
        stack = [root]
        
        while stack:
            node = stack.pop()
            yield node
            # Add children in reverse order to maintain left-to-right traversal
            stack.extend(reversed(node.children))
    
    def _pre_order_traversal(self, node: HierarchyNode) -> Iterator[HierarchyNode]:
        """Pre-order traversal of hierarchy."""
        yield node
        for child in node.children:
            yield from self._pre_order_traversal(child)
    
    def _post_order_traversal(self, node: HierarchyNode) -> Iterator[HierarchyNode]:
        """Post-order traversal of hierarchy."""
        for child in node.children:
            yield from self._post_order_traversal(child)
        yield node
    
    def _calculate_hierarchy_stats(self, hierarchy: HierarchyNode) -> Dict[str, Any]:
        """Calculate statistics for a hierarchy."""
        stats = {
            'total_nodes': 0,
            'max_depth': 0,
            'leaf_nodes': 0,
            'abstract_nodes': 0,
            'concrete_nodes': 0
        }
        
        for node in self._breadth_first_traversal(hierarchy):
            stats['total_nodes'] += 1
            stats['max_depth'] = max(stats['max_depth'], node.level)
            
            if not node.children:
                stats['leaf_nodes'] += 1
            
            if node.concept:
                if node.concept.abstract:
                    stats['abstract_nodes'] += 1
                else:
                    stats['concrete_nodes'] += 1
        
        return stats
    
    def _validate_hierarchy(self, hierarchy: HierarchyNode, role: str) -> Tuple[List[str], List[str]]:
        """Validate a single hierarchy."""
        warnings = []
        errors = []
        
        visited = set()
        
        for node in self._breadth_first_traversal(hierarchy):
            # Check for circular references
            if node.concept and node.concept.id in visited:
                errors.append(f"Circular reference detected in hierarchy {role}: {node.concept.id}")
            elif node.concept:
                visited.add(node.concept.id)
            
            # Check parent-child consistency
            for child in node.children:
                if child.parent != node:
                    errors.append(f"Parent-child inconsistency in hierarchy {role}")
            
            # Check level consistency
            expected_level = node.parent.level + 1 if node.parent else 0
            if node.level != expected_level:
                warnings.append(f"Level inconsistency in hierarchy {role}: expected {expected_level}, got {node.level}")
        
        return warnings, errors
    
    def _export_hierarchy_json(self, hierarchy: HierarchyNode) -> str:
        """Export hierarchy as JSON."""
        def node_to_dict(node: HierarchyNode) -> Dict[str, Any]:
            result = {
                'level': node.level,
                'order': node.order,
                'children': [node_to_dict(child) for child in node.children]
            }
            
            if node.concept:
                result['concept'] = {
                    'id': node.concept.id,
                    'name': node.concept.name,
                    'abstract': node.concept.abstract,
                    'data_type': node.concept.data_type,
                    'period_type': node.concept.period_type.value,
                    'balance_type': node.concept.balance_type.value if node.concept.balance_type else None
                }
            
            return result
        
        return json.dumps(node_to_dict(hierarchy), indent=2, ensure_ascii=False)
    
    def _export_hierarchy_xml(self, hierarchy: HierarchyNode) -> str:
        """Export hierarchy as XML."""
        def node_to_xml(node: HierarchyNode, indent: int = 0) -> str:
            spaces = "  " * indent
            xml_lines = []
            
            if node.concept:
                xml_lines.append(f'{spaces}<concept id="{node.concept.id}" name="{node.concept.name}" level="{node.level}">')
            else:
                xml_lines.append(f'{spaces}<node level="{node.level}">')
            
            for child in node.children:
                xml_lines.append(node_to_xml(child, indent + 1))
            
            if node.concept:
                xml_lines.append(f'{spaces}</concept>')
            else:
                xml_lines.append(f'{spaces}</node>')
            
            return '\n'.join(xml_lines)
        
        return f'<?xml version="1.0" encoding="UTF-8"?>\n<hierarchy>\n{node_to_xml(hierarchy, 1)}\n</hierarchy>'
    
    def _export_hierarchy_text(self, hierarchy: HierarchyNode) -> str:
        """Export hierarchy as indented text."""
        def node_to_text(node: HierarchyNode, indent: int = 0) -> str:
            spaces = "  " * indent
            lines = []
            
            if node.concept:
                lines.append(f'{spaces}{node.concept.name} ({node.concept.id})')
            else:
                lines.append(f'{spaces}[Root]')
            
            for child in node.children:
                lines.append(node_to_text(child, indent + 1))
            
            return '\n'.join(lines)
        
        return node_to_text(hierarchy)
    
    def _find_lowest_common_ancestor(self, nodes: List[HierarchyNode]) -> Optional[HierarchyNode]:
        """Find the lowest common ancestor of multiple nodes."""
        if not nodes:
            return None
        
        if len(nodes) == 1:
            return nodes[0]
        
        # Get all ancestor paths
        ancestor_paths = []
        for node in nodes:
            path = []
            current = node
            while current:
                path.insert(0, current)
                current = current.parent
            ancestor_paths.append(path)
        
        # Find common prefix
        min_length = min(len(path) for path in ancestor_paths)
        common_ancestor = None
        
        for i in range(min_length):
            current_nodes = [path[i] for path in ancestor_paths]
            if all(node == current_nodes[0] for node in current_nodes):
                common_ancestor = current_nodes[0]
            else:
                break
        
        return common_ancestor
    
    def _calculate_max_depth(self, node: HierarchyNode) -> int:
        """Calculate maximum depth of a hierarchy."""
        if not node.children:
            return node.level
        
        return max(self._calculate_max_depth(child) for child in node.children)