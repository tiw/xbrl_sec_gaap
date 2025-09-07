"""Relationship builder for constructing concept hierarchies and relationships."""

from typing import Dict, List, Optional, Set, Tuple, Any
import networkx as nx
from collections import defaultdict, deque

from ..models.base import (
    Concept, Relationship, CalculationRule, HierarchyNode, 
    LinkbaseData, RelationshipType
)
from ..core.logging_config import LoggerMixin
from ..core.exceptions import CircularReferenceError, RelationshipError


class RelationshipBuilder(LoggerMixin):
    """Builds and manages concept relationships and hierarchies."""
    
    # Standard XBRL arcroles
    ARCROLE_MAPPINGS = {
        'http://www.xbrl.org/2003/arcrole/parent-child': RelationshipType.PARENT_CHILD,
        'http://www.xbrl.org/2003/arcrole/summation-item': RelationshipType.SUMMATION_ITEM,
        'http://xbrl.org/int/dim/arcrole/dimension-domain': RelationshipType.DIMENSION_DOMAIN,
        'http://xbrl.org/int/dim/arcrole/domain-member': RelationshipType.DIMENSION_MEMBER,
        'http://xbrl.org/int/dim/arcrole/hypercube-dimension': RelationshipType.HYPERCUBE_DIMENSION,
        'https://xbrl.org/2023/arcrole/summation-item': RelationshipType.SUMMATION_ITEM
    }
    
    def __init__(self):
        """Initialize the relationship builder."""
        self.presentation_graph = nx.DiGraph()
        self.calculation_graph = nx.DiGraph()
        self.definition_graph = nx.DiGraph()
        self.unified_graph = nx.DiGraph()
        
        self.relationships: List[Relationship] = []
        self.calculation_rules: List[CalculationRule] = []
        self.hierarchies: Dict[str, HierarchyNode] = {}
    
    def build_presentation_hierarchy(self, presentation_links: List[Dict]) -> Dict[str, HierarchyNode]:
        """Build presentation hierarchy from presentation linkbase data."""
        self.logger.info("Building presentation hierarchy")
        
        # Extract relationships from presentation links
        relationships = self._extract_presentation_relationships(presentation_links)
        
        # Build graph
        for rel in relationships:
            self.presentation_graph.add_edge(
                rel.from_concept, 
                rel.to_concept,
                relationship=rel
            )
        
        # Build hierarchies for each role
        hierarchies = {}
        roles = set(rel.role for rel in relationships)
        
        for role in roles:
            role_relationships = [rel for rel in relationships if rel.role == role]
            hierarchy = self._build_hierarchy_for_role(role_relationships, role)
            if hierarchy:
                hierarchies[role] = hierarchy
        
        self.hierarchies.update(hierarchies)
        self.logger.info(f"Built {len(hierarchies)} presentation hierarchies")
        return hierarchies
    
    def build_calculation_relationships(self, calculation_links: List[Dict]) -> List[CalculationRule]:
        """Build calculation relationships from calculation linkbase data."""
        self.logger.info("Building calculation relationships")
        
        # Extract calculation relationships
        relationships = self._extract_calculation_relationships(calculation_links)
        
        # Build calculation graph
        for rel in relationships:
            self.calculation_graph.add_edge(
                rel.from_concept,
                rel.to_concept,
                relationship=rel
            )
        
        # Create calculation rules
        calculation_rules = self._create_calculation_rules(relationships)
        
        self.calculation_rules.extend(calculation_rules)
        self.logger.info(f"Built {len(calculation_rules)} calculation rules")
        return calculation_rules
    
    def build_definition_relationships(self, definition_links: List[Dict]) -> nx.DiGraph:
        """Build definition relationships from definition linkbase data."""
        self.logger.info("Building definition relationships")
        
        # Extract definition relationships
        relationships = self._extract_definition_relationships(definition_links)
        
        # Build definition graph
        for rel in relationships:
            self.definition_graph.add_edge(
                rel.from_concept,
                rel.to_concept,
                relationship=rel
            )
        
        self.logger.info(f"Built definition graph with {len(relationships)} relationships")
        return self.definition_graph
    
    def merge_relationships(self, hierarchies: List[Dict[str, HierarchyNode]]) -> nx.DiGraph:
        """Merge different types of relationships into a unified graph."""
        self.logger.info("Merging relationship graphs")
        
        # Combine all graphs
        self.unified_graph = nx.compose_all([
            self.presentation_graph,
            self.calculation_graph,
            self.definition_graph
        ])
        
        # Detect and handle circular references
        cycles = list(nx.simple_cycles(self.unified_graph))
        if cycles:
            self.logger.warning(f"Detected {len(cycles)} circular references")
            for cycle in cycles[:5]:  # Log first 5 cycles
                self.logger.warning(f"Circular reference: {' -> '.join(cycle)}")
        
        self.logger.info(f"Unified graph has {self.unified_graph.number_of_nodes()} nodes and {self.unified_graph.number_of_edges()} edges")
        return self.unified_graph
    
    def get_concept_hierarchy(self, concept_id: str, role: str = None) -> Optional[HierarchyNode]:
        """Get the hierarchy for a specific concept."""
        if role and role in self.hierarchies:
            return self._find_concept_in_hierarchy(self.hierarchies[role], concept_id)
        
        # Search all hierarchies
        for hierarchy in self.hierarchies.values():
            node = self._find_concept_in_hierarchy(hierarchy, concept_id)
            if node:
                return node
        
        return None
    
    def get_concept_children(self, concept_id: str, relationship_type: RelationshipType = None) -> List[str]:
        """Get direct children of a concept."""
        children = []
        
        graph = self._get_graph_for_relationship_type(relationship_type)
        
        if concept_id in graph:
            for child in graph.successors(concept_id):
                if not relationship_type:
                    children.append(child)
                else:
                    edge_data = graph.get_edge_data(concept_id, child)
                    if edge_data and edge_data.get('relationship'):
                        rel = edge_data['relationship']
                        if rel.relationship_type == relationship_type:
                            children.append(child)
        
        return children
    
    def get_concept_parents(self, concept_id: str, relationship_type: RelationshipType = None) -> List[str]:
        """Get direct parents of a concept."""
        parents = []
        
        graph = self._get_graph_for_relationship_type(relationship_type)
        
        if concept_id in graph:
            for parent in graph.predecessors(concept_id):
                if not relationship_type:
                    parents.append(parent)
                else:
                    edge_data = graph.get_edge_data(parent, concept_id)
                    if edge_data and edge_data.get('relationship'):
                        rel = edge_data['relationship']
                        if rel.relationship_type == relationship_type:
                            parents.append(parent)
        
        return parents
    
    def get_calculation_chain(self, concept_id: str) -> List[CalculationRule]:
        """Get calculation rules where the concept is involved."""
        rules = []
        
        for rule in self.calculation_rules:
            if rule.parent_concept == concept_id or concept_id in rule.child_concepts:
                rules.append(rule)
        
        return rules
    
    def validate_calculation_rules(self) -> Tuple[List[CalculationRule], List[str]]:
        """Validate calculation rules for consistency."""
        valid_rules = []
        errors = []
        
        for rule in self.calculation_rules:
            try:
                if rule.validate():
                    # Additional validation
                    if self._validate_calculation_consistency(rule):
                        valid_rules.append(rule)
                    else:
                        errors.append(f"Calculation rule for {rule.parent_concept} has inconsistent weights")
                else:
                    errors.append(f"Calculation rule for {rule.parent_concept} is missing weights")
            except Exception as e:
                errors.append(f"Error validating rule for {rule.parent_concept}: {str(e)}")
        
        self.logger.info(f"Validated {len(valid_rules)} calculation rules, {len(errors)} errors")
        return valid_rules, errors
    
    def detect_circular_references(self) -> List[List[str]]:
        """Detect circular references in the relationship graph."""
        cycles = []
        
        # Check each graph separately
        for graph_name, graph in [
            ('presentation', self.presentation_graph),
            ('calculation', self.calculation_graph),
            ('definition', self.definition_graph)
        ]:
            graph_cycles = list(nx.simple_cycles(graph))
            for cycle in graph_cycles:
                cycles.append(cycle)
                self.logger.warning(f"Circular reference in {graph_name} graph: {' -> '.join(cycle)}")
        
        return cycles
    
    def get_relationship_statistics(self) -> Dict[str, Any]:
        """Get statistics about relationships."""
        stats = {
            'total_relationships': len(self.relationships),
            'presentation_relationships': self.presentation_graph.number_of_edges(),
            'calculation_relationships': self.calculation_graph.number_of_edges(),
            'definition_relationships': self.definition_graph.number_of_edges(),
            'calculation_rules': len(self.calculation_rules),
            'hierarchies': len(self.hierarchies),
            'circular_references': len(self.detect_circular_references())
        }
        
        # Count by relationship type
        type_counts = defaultdict(int)
        for rel in self.relationships:
            type_counts[rel.relationship_type.value] += 1
        
        stats['relationship_types'] = dict(type_counts)
        
        return stats
    
    def _extract_presentation_relationships(self, presentation_links: List[Dict]) -> List[Relationship]:
        """Extract presentation relationships from linkbase data."""
        relationships = []
        
        for link in presentation_links:
            if link['type'] != 'presentationLink':
                continue
            
            # Create locator mapping
            loc_to_href = {}
            for locator in link['locators']:
                loc_to_href[locator['label']] = locator['href']
            
            # Process arcs
            for arc in link['arcs']:
                if arc['type'] == 'presentationArc':
                    from_label = arc.get('from')
                    to_label = arc.get('to')
                    
                    if from_label in loc_to_href and to_label in loc_to_href:
                        relationship = Relationship(
                            from_concept=self._extract_concept_id(loc_to_href[from_label]),
                            to_concept=self._extract_concept_id(loc_to_href[to_label]),
                            relationship_type=RelationshipType.PARENT_CHILD,
                            role=link.get('role', ''),
                            order=float(arc.get('order', 1.0)),
                            preferred_label=arc.get('preferredLabel'),
                            use=arc.get('use', 'optional'),
                            priority=int(arc.get('priority', 0))
                        )
                        relationships.append(relationship)
        
        return relationships
    
    def _extract_calculation_relationships(self, calculation_links: List[Dict]) -> List[Relationship]:
        """Extract calculation relationships from linkbase data."""
        relationships = []
        
        for link in calculation_links:
            if link['type'] != 'calculationLink':
                continue
            
            # Create locator mapping
            loc_to_href = {}
            for locator in link['locators']:
                loc_to_href[locator['label']] = locator['href']
            
            # Process arcs
            for arc in link['arcs']:
                if arc['type'] == 'calculationArc':
                    from_label = arc.get('from')
                    to_label = arc.get('to')
                    
                    if from_label in loc_to_href and to_label in loc_to_href:
                        weight = arc.get('weight')
                        weight_float = float(weight) if weight else 1.0
                        
                        relationship = Relationship(
                            from_concept=self._extract_concept_id(loc_to_href[from_label]),
                            to_concept=self._extract_concept_id(loc_to_href[to_label]),
                            relationship_type=RelationshipType.SUMMATION_ITEM,
                            role=link.get('role', ''),
                            order=float(arc.get('order', 1.0)),
                            weight=weight_float,
                            use=arc.get('use', 'optional'),
                            priority=int(arc.get('priority', 0))
                        )
                        relationships.append(relationship)
        
        return relationships
    
    def _extract_definition_relationships(self, definition_links: List[Dict]) -> List[Relationship]:
        """Extract definition relationships from linkbase data."""
        relationships = []
        
        for link in definition_links:
            if link['type'] != 'definitionLink':
                continue
            
            # Create locator mapping
            loc_to_href = {}
            for locator in link['locators']:
                loc_to_href[locator['label']] = locator['href']
            
            # Process arcs
            for arc in link['arcs']:
                if arc['type'] == 'definitionArc':
                    from_label = arc.get('from')
                    to_label = arc.get('to')
                    arcrole = arc.get('arcrole', '')
                    
                    if from_label in loc_to_href and to_label in loc_to_href:
                        # Map arcrole to relationship type
                        rel_type = self.ARCROLE_MAPPINGS.get(
                            arcrole, 
                            RelationshipType.DIMENSION_DOMAIN
                        )
                        
                        relationship = Relationship(
                            from_concept=self._extract_concept_id(loc_to_href[from_label]),
                            to_concept=self._extract_concept_id(loc_to_href[to_label]),
                            relationship_type=rel_type,
                            role=link.get('role', ''),
                            order=float(arc.get('order', 1.0)),
                            use=arc.get('use', 'optional'),
                            priority=int(arc.get('priority', 0))
                        )
                        relationships.append(relationship)
        
        return relationships
    
    def _create_calculation_rules(self, relationships: List[Relationship]) -> List[CalculationRule]:
        """Create calculation rules from calculation relationships."""
        rules = []
        
        # Group relationships by parent concept and role
        parent_groups = defaultdict(lambda: defaultdict(list))
        
        for rel in relationships:
            if rel.relationship_type == RelationshipType.SUMMATION_ITEM:
                parent_groups[rel.from_concept][rel.role].append(rel)
        
        # Create rules for each parent-role combination
        for parent_concept, role_groups in parent_groups.items():
            for role, role_relationships in role_groups.items():
                child_concepts = []
                weights = {}
                
                for rel in role_relationships:
                    child_concepts.append(rel.to_concept)
                    weights[rel.to_concept] = rel.weight or 1.0
                
                rule = CalculationRule(
                    parent_concept=parent_concept,
                    child_concepts=child_concepts,
                    weights=weights,
                    role=role
                )
                rules.append(rule)
        
        return rules
    
    def _build_hierarchy_for_role(self, relationships: List[Relationship], role: str) -> Optional[HierarchyNode]:
        """Build hierarchy tree for a specific role."""
        if not relationships:
            return None
        
        # Find root concepts (concepts that are not children of any other concept)
        all_concepts = set()
        child_concepts = set()
        
        for rel in relationships:
            all_concepts.add(rel.from_concept)
            all_concepts.add(rel.to_concept)
            child_concepts.add(rel.to_concept)
        
        root_concepts = all_concepts - child_concepts
        
        if not root_concepts:
            # Handle circular references by picking the first concept
            root_concepts = {relationships[0].from_concept}
        
        # Build hierarchy starting from root concepts
        hierarchies = []
        for root_concept in root_concepts:
            hierarchy = self._build_hierarchy_tree(root_concept, relationships, set())
            if hierarchy:
                hierarchies.append(hierarchy)
        
        # If multiple roots, create a virtual root
        if len(hierarchies) > 1:
            virtual_root = HierarchyNode(
                concept=None,  # Virtual concept
                level=0
            )
            for hierarchy in hierarchies:
                virtual_root.add_child(hierarchy)
            return virtual_root
        elif len(hierarchies) == 1:
            return hierarchies[0]
        
        return None
    
    def _build_hierarchy_tree(self, concept_id: str, relationships: List[Relationship], 
                            visited: Set[str]) -> Optional[HierarchyNode]:
        """Recursively build hierarchy tree."""
        if concept_id in visited:
            # Circular reference detected
            self.logger.warning(f"Circular reference detected at concept {concept_id}")
            return None
        
        visited.add(concept_id)
        
        # Create node (concept will be filled in later)
        node = HierarchyNode(
            concept=None,  # Will be filled with actual Concept object
            level=len(visited) - 1
        )
        
        # Find children
        children_rels = [rel for rel in relationships if rel.from_concept == concept_id]
        children_rels.sort(key=lambda x: x.order)  # Sort by order
        
        for rel in children_rels:
            child_node = self._build_hierarchy_tree(rel.to_concept, relationships, visited.copy())
            if child_node:
                child_node.order = rel.order
                node.add_child(child_node)
        
        return node
    
    def _find_concept_in_hierarchy(self, hierarchy: HierarchyNode, concept_id: str) -> Optional[HierarchyNode]:
        """Find a concept in the hierarchy tree."""
        if hierarchy.concept and hierarchy.concept.id == concept_id:
            return hierarchy
        
        for child in hierarchy.children:
            result = self._find_concept_in_hierarchy(child, concept_id)
            if result:
                return result
        
        return None
    
    def _get_graph_for_relationship_type(self, relationship_type: RelationshipType = None) -> nx.DiGraph:
        """Get the appropriate graph for a relationship type."""
        if relationship_type == RelationshipType.PARENT_CHILD:
            return self.presentation_graph
        elif relationship_type == RelationshipType.SUMMATION_ITEM:
            return self.calculation_graph
        elif relationship_type in [RelationshipType.DIMENSION_DOMAIN, RelationshipType.DIMENSION_MEMBER]:
            return self.definition_graph
        else:
            return self.unified_graph
    
    def _extract_concept_id(self, href: str) -> str:
        """Extract concept ID from href."""
        if '#' in href:
            return href.split('#')[-1]
        else:
            # Handle relative paths
            parts = href.split('/')
            if parts:
                filename = parts[-1]
                return filename.replace('.xsd', '')
        return href
    
    def _validate_calculation_consistency(self, rule: CalculationRule) -> bool:
        """Validate that calculation rule weights are consistent."""
        # Basic validation - all weights should be non-zero
        for weight in rule.weights.values():
            if weight == 0:
                return False
        
        # Additional validation could include checking for reasonable weight values
        return True