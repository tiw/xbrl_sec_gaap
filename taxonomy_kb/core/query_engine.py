"""Advanced query engine for complex taxonomy queries."""

from typing import Dict, List, Optional, Set, Tuple, Any, Union
from dataclasses import dataclass
from enum import Enum
import re
import time
import uuid

from ..models.base import Concept, Relationship, CalculationRule, RelationshipType
from ..storage.knowledge_graph_db import KnowledgeGraphDB
from ..core.semantic_indexer import SemanticIndexer, SearchResult
from ..core.query_parser import QueryParser, ParsedQuery, QueryType, QueryIntent
from ..core.logging_config import LoggerMixin
from ..core.exceptions import QueryError, ConceptNotFoundError
from ..core.performance_monitor import performance_monitor
from ..core.performance_analyzer import performance_analyzer


@dataclass
class QueryResult:
    """Result of a complex query."""
    concepts: List[Concept]
    relationships: List[Relationship]
    calculation_rules: List[CalculationRule]
    metadata: Dict[str, Any]
    query_info: ParsedQuery
    execution_time_ms: float


@dataclass
class ValidationResult:
    """Result of calculation validation."""
    is_valid: bool
    parent_concept: str
    child_concepts: List[str]
    expected_weights: Dict[str, float]
    actual_weights: Dict[str, float]
    errors: List[str]
    warnings: List[str]


class QueryEngine(LoggerMixin):
    """Advanced query engine for taxonomy knowledge base."""
    
    def __init__(self, db: KnowledgeGraphDB, indexer: SemanticIndexer = None, 
                 parser: QueryParser = None):
        """Initialize the query engine."""
        self.db = db
        self.indexer = indexer or SemanticIndexer()
        self.parser = parser or QueryParser()
        
        # Query cache
        self.query_cache: Dict[str, QueryResult] = {}
        self.cache_enabled = True
    
    def execute_query(self, query: str, use_cache: bool = True) -> QueryResult:
        """Execute a complex query and return comprehensive results."""
        query_id = str(uuid.uuid4())
        
        # Performance monitoring
        with performance_monitor.track_query(query_id, "complex_query") as query_metrics:
            # Check cache
            if use_cache and self.cache_enabled and query in self.query_cache:
                cached_result = self.query_cache[query]
                query_metrics.cache_hit = True
                query_metrics.result_count = len(cached_result.concepts)
                self.logger.debug(f"Returning cached result for query: {query}")
                return cached_result
            
            self.logger.info(f"Executing query: {query}")
            
            try:
                # Profile the operation
                with performance_analyzer.profile_operation(f"query_execution_{query[:50]}"):
                    # Parse the query
                    parsed_query = self.parser.parse_query(query)
                    
                    # Execute based on query type
                    if parsed_query.query_type == QueryType.CONCEPT_SEARCH:
                        result = self._execute_concept_search(parsed_query)
                    elif parsed_query.query_type == QueryType.HIERARCHY_QUERY:
                        result = self._execute_hierarchy_query(parsed_query)
                    elif parsed_query.query_type == QueryType.CALCULATION_QUERY:
                        result = self._execute_calculation_query(parsed_query)
                    elif parsed_query.query_type == QueryType.RELATIONSHIP_QUERY:
                        result = self._execute_relationship_query(parsed_query)
                    else:
                        result = self._execute_general_query(parsed_query)
                    
                    # Set query info
                    result.query_info = parsed_query
                    
                    # Update query metrics
                    query_metrics.result_count = len(result.concepts)
                    
                    # Cache result
                    if use_cache and self.cache_enabled:
                        self.query_cache[query] = result
                    
                    self.logger.info(f"Query executed successfully")
                    return result
                    
            except Exception as e:
                self.logger.error(f"Query execution failed: {e}")
                raise QueryError(f"Failed to execute query: {e}")
    
    def search_concepts(self, query: str, filters: Dict[str, Any] = None) -> List[Concept]:
        """Search for concepts using text search and filters."""
        query_id = str(uuid.uuid4())
        
        with performance_monitor.track_query(query_id, "concept_search") as query_metrics:
            try:
                with performance_analyzer.profile_operation(f"concept_search_{query[:30]}"):
                    # Use semantic indexer if available
                    if self.indexer and hasattr(self.indexer, 'search_concepts'):
                        search_results = self.indexer.search_concepts(query, filters=filters or {})
                        concepts = [result.concept for result in search_results]
                    else:
                        # Fall back to database text search
                        concepts = self.db.search_concepts_by_text(query)
                        
                        # Apply filters
                        if filters:
                            concepts = self._apply_concept_filters(concepts, filters)
                    
                    query_metrics.result_count = len(concepts)
                    return concepts
                    
            except Exception as e:
                self.logger.error(f"Concept search failed: {e}")
                raise
            raise QueryError(f"Failed to search concepts: {e}")
    
    def get_concept_hierarchy(self, concept_id: str, max_depth: int = None) -> Dict[str, Any]:
        """Get the hierarchy for a specific concept."""
        try:
            # Check if concept exists
            concept = self.db.query_concept(concept_id)
            if not concept:
                raise ConceptNotFoundError(concept_id)
            
            # Get hierarchy traversal
            hierarchy_result = self.db.traverse_hierarchy(concept_id, max_depth)
            
            # Enrich with concept details
            enriched_result = self._enrich_hierarchy_result(hierarchy_result)
            
            return enriched_result
            
        except ConceptNotFoundError:
            raise
        except Exception as e:
            self.logger.error(f"Failed to get concept hierarchy: {e}")
            raise QueryError(f"Failed to get concept hierarchy: {e}")
    
    def get_calculation_chain(self, concept_id: str) -> List[CalculationRule]:
        """Get calculation rules involving a concept."""
        try:
            return self.db.get_calculation_chain(concept_id)
        except Exception as e:
            self.logger.error(f"Failed to get calculation chain: {e}")
            raise QueryError(f"Failed to get calculation chain: {e}")
    
    def find_related_concepts(self, concept_id: str, 
                            relation_types: List[str] = None) -> List[Concept]:
        """Find concepts related to the given concept."""
        try:
            # Get relationships
            relationships = self.db.query_relationships(concept_id)
            
            # Filter by relation types if specified
            if relation_types:
                relationships = [r for r in relationships if r.relationship_type.value in relation_types]
            
            # Get related concept IDs
            related_ids = set()
            for rel in relationships:
                if rel.from_concept == concept_id:
                    related_ids.add(rel.to_concept)
                else:
                    related_ids.add(rel.from_concept)
            
            # Fetch related concepts
            related_concepts = []
            for concept_id in related_ids:
                concept = self.db.query_concept(concept_id)
                if concept:
                    related_concepts.append(concept)
            
            return related_concepts
            
        except Exception as e:
            self.logger.error(f"Failed to find related concepts: {e}")
            raise QueryError(f"Failed to find related concepts: {e}")
    
    def validate_calculation(self, parent_concept: str, 
                           child_concepts: List[str]) -> ValidationResult:
        """Validate a calculation relationship."""
        try:
            # Get existing calculation rules for the parent
            calc_rules = self.db.get_calculation_chain(parent_concept)
            parent_rules = [rule for rule in calc_rules if rule.parent_concept == parent_concept]
            
            errors = []
            warnings = []
            expected_weights = {}
            actual_weights = {}
            
            if not parent_rules:
                errors.append(f"No calculation rules found for parent concept: {parent_concept}")
                is_valid = False
            else:
                # Check each rule
                for rule in parent_rules:
                    # Check if all provided child concepts are in the rule
                    missing_children = set(child_concepts) - set(rule.child_concepts)
                    extra_children = set(rule.child_concepts) - set(child_concepts)
                    
                    if missing_children:
                        warnings.append(f"Missing child concepts in rule: {missing_children}")
                    
                    if extra_children:
                        warnings.append(f"Extra child concepts in rule: {extra_children}")
                    
                    # Check weights
                    for child in child_concepts:
                        if child in rule.weights:
                            expected_weights[child] = rule.weights[child]
                            actual_weights[child] = rule.weights[child]  # Same for validation
                        else:
                            errors.append(f"No weight found for child concept: {child}")
                
                is_valid = len(errors) == 0
            
            return ValidationResult(
                is_valid=is_valid,
                parent_concept=parent_concept,
                child_concepts=child_concepts,
                expected_weights=expected_weights,
                actual_weights=actual_weights,
                errors=errors,
                warnings=warnings
            )
            
        except Exception as e:
            self.logger.error(f"Failed to validate calculation: {e}")
            raise QueryError(f"Failed to validate calculation: {e}")
    
    def get_concept_usage(self, concept_id: str) -> Dict[str, Any]:
        """Get usage statistics for a concept."""
        try:
            concept = self.db.query_concept(concept_id)
            if not concept:
                raise ConceptNotFoundError(concept_id)
            
            # Get relationships
            relationships = self.db.query_relationships(concept_id)
            
            # Count relationship types
            relationship_counts = {}
            parent_relationships = []
            child_relationships = []
            
            for rel in relationships:
                rel_type = rel.relationship_type.value
                relationship_counts[rel_type] = relationship_counts.get(rel_type, 0) + 1
                
                if rel.from_concept == concept_id:
                    child_relationships.append(rel)
                else:
                    parent_relationships.append(rel)
            
            # Get calculation involvement
            calc_rules = self.db.get_calculation_chain(concept_id)
            parent_in_calculations = len([r for r in calc_rules if r.parent_concept == concept_id])
            child_in_calculations = len([r for r in calc_rules if concept_id in r.child_concepts])
            
            usage_stats = {
                'concept': concept,
                'total_relationships': len(relationships),
                'relationship_counts': relationship_counts,
                'parent_relationships': len(parent_relationships),
                'child_relationships': len(child_relationships),
                'parent_in_calculations': parent_in_calculations,
                'child_in_calculations': child_in_calculations,
                'total_calculation_involvement': parent_in_calculations + child_in_calculations
            }
            
            return usage_stats
            
        except ConceptNotFoundError:
            raise
        except Exception as e:
            self.logger.error(f"Failed to get concept usage: {e}")
            raise QueryError(f"Failed to get concept usage: {e}")
    
    def analyze_taxonomy_coverage(self, taxonomy_source: str = None) -> Dict[str, Any]:
        """Analyze taxonomy coverage and completeness."""
        try:
            filters = {}
            if taxonomy_source:
                filters['taxonomy_source'] = taxonomy_source
            
            concepts = self.db.query_concepts(filters)
            
            # Basic statistics
            total_concepts = len(concepts)
            abstract_concepts = len([c for c in concepts if c.abstract])
            concrete_concepts = total_concepts - abstract_concepts
            
            # Data type distribution
            data_type_counts = {}
            for concept in concepts:
                data_type_counts[concept.data_type] = data_type_counts.get(concept.data_type, 0) + 1
            
            # Period type distribution
            period_type_counts = {}
            for concept in concepts:
                period_type_counts[concept.period_type.value] = period_type_counts.get(concept.period_type.value, 0) + 1
            
            # Balance type distribution
            balance_type_counts = {}
            for concept in concepts:
                if concept.balance_type:
                    balance_type_counts[concept.balance_type.value] = balance_type_counts.get(concept.balance_type.value, 0) + 1
            
            # Label coverage
            concepts_with_labels = len([c for c in concepts if c.labels])
            concepts_with_documentation = len([c for c in concepts if c.documentation])
            
            # Relationship coverage
            db_stats = self.db.get_statistics()
            
            analysis = {
                'taxonomy_source': taxonomy_source or 'ALL',
                'concept_statistics': {
                    'total_concepts': total_concepts,
                    'abstract_concepts': abstract_concepts,
                    'concrete_concepts': concrete_concepts,
                    'abstract_percentage': (abstract_concepts / total_concepts * 100) if total_concepts > 0 else 0
                },
                'data_type_distribution': data_type_counts,
                'period_type_distribution': period_type_counts,
                'balance_type_distribution': balance_type_counts,
                'label_coverage': {
                    'concepts_with_labels': concepts_with_labels,
                    'label_coverage_percentage': (concepts_with_labels / total_concepts * 100) if total_concepts > 0 else 0,
                    'concepts_with_documentation': concepts_with_documentation,
                    'documentation_coverage_percentage': (concepts_with_documentation / total_concepts * 100) if total_concepts > 0 else 0
                },
                'relationship_statistics': db_stats
            }
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"Failed to analyze taxonomy coverage: {e}")
            raise QueryError(f"Failed to analyze taxonomy coverage: {e}")
    
    def clear_cache(self) -> None:
        """Clear the query cache."""
        self.query_cache.clear()
        self.logger.info("Query cache cleared")
    
    def _execute_concept_search(self, parsed_query: ParsedQuery) -> QueryResult:
        """Execute a concept search query."""
        search_terms = ' '.join(parsed_query.search_terms) if parsed_query.search_terms else parsed_query.original_query
        
        concepts = self.search_concepts(search_terms, parsed_query.filters)
        
        # Apply modifiers
        if 'limit' in parsed_query.modifiers:
            concepts = concepts[:parsed_query.modifiers['limit']]
        
        return QueryResult(
            concepts=concepts,
            relationships=[],
            calculation_rules=[],
            metadata={'search_terms': parsed_query.search_terms, 'filters': parsed_query.filters},
            query_info=parsed_query,
            execution_time_ms=0.0
        )
    
    def _execute_hierarchy_query(self, parsed_query: ParsedQuery) -> QueryResult:
        """Execute a hierarchy query."""
        concepts = []
        relationships = []
        metadata = {}
        
        if parsed_query.search_terms:
            # Find the target concept
            search_term = ' '.join(parsed_query.search_terms)
            target_concepts = self.search_concepts(search_term)
            
            if target_concepts:
                target_concept = target_concepts[0]
                
                # Get hierarchy
                max_depth = parsed_query.modifiers.get('limit', 3)  # Default depth of 3
                hierarchy_result = self.get_concept_hierarchy(target_concept.id, max_depth)
                
                # Extract concepts from hierarchy
                concepts = self._extract_concepts_from_hierarchy(hierarchy_result)
                
                # Get relationships
                for concept in concepts:
                    concept_relationships = self.db.query_relationships(concept.id, 'parent-child')
                    relationships.extend(concept_relationships)
                
                metadata = {
                    'target_concept': target_concept.id,
                    'hierarchy_depth': max_depth,
                    'hierarchy_data': hierarchy_result
                }
        
        return QueryResult(
            concepts=concepts,
            relationships=relationships,
            calculation_rules=[],
            metadata=metadata,
            query_info=parsed_query,
            execution_time_ms=0.0
        )
    
    def _execute_calculation_query(self, parsed_query: ParsedQuery) -> QueryResult:
        """Execute a calculation query."""
        concepts = []
        relationships = []
        calculation_rules = []
        metadata = {}
        
        if parsed_query.search_terms:
            # Find the target concept
            search_term = ' '.join(parsed_query.search_terms)
            target_concepts = self.search_concepts(search_term)
            
            if target_concepts:
                target_concept = target_concepts[0]
                
                # Get calculation rules
                calc_rules = self.get_calculation_chain(target_concept.id)
                calculation_rules.extend(calc_rules)
                
                # Get related concepts
                concept_ids = {target_concept.id}
                for rule in calc_rules:
                    concept_ids.add(rule.parent_concept)
                    concept_ids.update(rule.child_concepts)
                
                # Fetch concepts
                for concept_id in concept_ids:
                    concept = self.db.query_concept(concept_id)
                    if concept:
                        concepts.append(concept)
                
                # Get calculation relationships
                for concept in concepts:
                    calc_relationships = self.db.query_relationships(concept.id, 'summation-item')
                    relationships.extend(calc_relationships)
                
                metadata = {
                    'target_concept': target_concept.id,
                    'calculation_rules_count': len(calc_rules)
                }
        
        return QueryResult(
            concepts=concepts,
            relationships=relationships,
            calculation_rules=calculation_rules,
            metadata=metadata,
            query_info=parsed_query,
            execution_time_ms=0.0
        )
    
    def _execute_relationship_query(self, parsed_query: ParsedQuery) -> QueryResult:
        """Execute a relationship query."""
        concepts = []
        relationships = []
        metadata = {}
        
        if parsed_query.search_terms:
            # Find the target concept
            search_term = ' '.join(parsed_query.search_terms)
            target_concepts = self.search_concepts(search_term)
            
            if target_concepts:
                target_concept = target_concepts[0]
                
                # Get related concepts
                related_concepts = self.find_related_concepts(target_concept.id)
                concepts = [target_concept] + related_concepts
                
                # Get relationships
                for concept in concepts:
                    concept_relationships = self.db.query_relationships(concept.id)
                    relationships.extend(concept_relationships)
                
                metadata = {
                    'target_concept': target_concept.id,
                    'related_concepts_count': len(related_concepts)
                }
        
        return QueryResult(
            concepts=concepts,
            relationships=relationships,
            calculation_rules=[],
            metadata=metadata,
            query_info=parsed_query,
            execution_time_ms=0.0
        )
    
    def _execute_general_query(self, parsed_query: ParsedQuery) -> QueryResult:
        """Execute a general query."""
        # Fall back to concept search
        return self._execute_concept_search(parsed_query)
    
    def _apply_concept_filters(self, concepts: List[Concept], 
                             filters: Dict[str, Any]) -> List[Concept]:
        """Apply filters to a list of concepts."""
        filtered_concepts = []
        
        for concept in concepts:
            include = True
            
            for key, value in filters.items():
                if key == 'taxonomy_source' and concept.taxonomy_source != value:
                    include = False
                    break
                elif key == 'data_type' and concept.data_type != value:
                    include = False
                    break
                elif key == 'period_type' and concept.period_type.value != value:
                    include = False
                    break
                elif key == 'balance_type':
                    if value is None and concept.balance_type is not None:
                        include = False
                        break
                    elif value is not None and (concept.balance_type is None or concept.balance_type.value != value):
                        include = False
                        break
                elif key == 'abstract' and concept.abstract != value:
                    include = False
                    break
            
            if include:
                filtered_concepts.append(concept)
        
        return filtered_concepts
    
    def _enrich_hierarchy_result(self, hierarchy_result: Dict[str, Any]) -> Dict[str, Any]:
        """Enrich hierarchy result with concept details."""
        enriched_result = hierarchy_result.copy()
        
        for hierarchy in enriched_result.get('hierarchies', []):
            self._enrich_hierarchy_node(hierarchy.get('traversal', {}))
        
        return enriched_result
    
    def _enrich_hierarchy_node(self, node: Dict[str, Any]) -> None:
        """Enrich a hierarchy node with concept details."""
        concept_id = node.get('concept_id')
        if concept_id:
            concept = self.db.query_concept(concept_id)
            if concept:
                node['concept'] = {
                    'name': concept.name,
                    'abstract': concept.abstract,
                    'data_type': concept.data_type,
                    'labels': concept.labels
                }
        
        # Recursively enrich children
        for child in node.get('children', []):
            self._enrich_hierarchy_node(child)
    
    def _extract_concepts_from_hierarchy(self, hierarchy_result: Dict[str, Any]) -> List[Concept]:
        """Extract all concepts from a hierarchy result."""
        concept_ids = set()
        
        for hierarchy in hierarchy_result.get('hierarchies', []):
            self._collect_concept_ids(hierarchy.get('traversal', {}), concept_ids)
        
        # Fetch concepts
        concepts = []
        for concept_id in concept_ids:
            if concept_id:
                concept = self.db.query_concept(concept_id)
                if concept:
                    concepts.append(concept)
        
        return concepts
    
    def _collect_concept_ids(self, node: Dict[str, Any], concept_ids: Set[str]) -> None:
        """Collect concept IDs from hierarchy node."""
        concept_id = node.get('concept_id')
        if concept_id:
            concept_ids.add(concept_id)
        
        for child in node.get('children', []):
            self._collect_concept_ids(child, concept_ids)