"""Search engine that combines semantic indexing with query parsing."""

from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

from ..models.base import Concept
from ..core.semantic_indexer import SemanticIndexer, SearchResult
from ..core.query_parser import QueryParser, ParsedQuery, QueryType, QueryIntent
from ..core.relationship_builder import RelationshipBuilder
from ..core.hierarchy_manager import HierarchyManager
from ..core.logging_config import LoggerMixin


@dataclass
class SearchResponse:
    """Complete search response with results and metadata."""
    results: List[SearchResult]
    query_info: ParsedQuery
    total_results: int
    search_time_ms: float
    suggestions: List[str] = None
    related_queries: List[str] = None


class SearchEngine(LoggerMixin):
    """High-level search engine that orchestrates semantic search capabilities."""
    
    def __init__(self, indexer: SemanticIndexer = None, parser: QueryParser = None,
                 relationship_builder: RelationshipBuilder = None,
                 hierarchy_manager: HierarchyManager = None):
        """Initialize the search engine."""
        self.indexer = indexer or SemanticIndexer()
        self.parser = parser or QueryParser()
        self.relationship_builder = relationship_builder
        self.hierarchy_manager = hierarchy_manager
        
        self.concepts: List[Concept] = []
        self.is_indexed = False
    
    def index_concepts(self, concepts: List[Concept]) -> None:
        """Index concepts for searching."""
        self.logger.info(f"Indexing {len(concepts)} concepts")
        
        self.concepts = concepts
        
        # Build search indexes
        self.indexer.create_search_index(concepts)
        
        self.is_indexed = True
        self.logger.info("Concept indexing completed")
    
    def search(self, query: str, max_results: int = 20, 
               include_suggestions: bool = True) -> SearchResponse:
        """Perform a comprehensive search."""
        if not self.is_indexed:
            raise ValueError("Concepts not indexed. Call index_concepts first.")
        
        import time
        start_time = time.time()
        
        self.logger.debug(f"Searching for: '{query}'")
        
        # Parse the query
        parsed_query = self.parser.parse_query(query)
        
        # Route to appropriate search method based on query type
        if parsed_query.query_type == QueryType.HIERARCHY_QUERY:
            results = self._handle_hierarchy_query(parsed_query)
        elif parsed_query.query_type == QueryType.CALCULATION_QUERY:
            results = self._handle_calculation_query(parsed_query)
        elif parsed_query.query_type == QueryType.RELATIONSHIP_QUERY:
            results = self._handle_relationship_query(parsed_query)
        else:
            results = self._handle_concept_search(parsed_query, max_results)
        
        # Apply query modifiers
        results = self._apply_modifiers(results, parsed_query.modifiers)
        
        # Limit results
        results = results[:max_results]
        
        # Generate suggestions if requested
        suggestions = []
        related_queries = []
        
        if include_suggestions:
            suggestions = self._generate_suggestions(query, parsed_query)
            related_queries = self._generate_related_queries(query, results)
        
        search_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        response = SearchResponse(
            results=results,
            query_info=parsed_query,
            total_results=len(results),
            search_time_ms=search_time,
            suggestions=suggestions,
            related_queries=related_queries
        )
        
        self.logger.debug(f"Search completed in {search_time:.2f}ms, found {len(results)} results")
        return response
    
    def find_similar(self, concept_id: str, max_results: int = 10) -> List[SearchResult]:
        """Find concepts similar to the given concept."""
        if not self.is_indexed:
            raise ValueError("Concepts not indexed. Call index_concepts first.")
        
        return self.indexer.find_similar_concepts(concept_id, max_results)
    
    def get_suggestions(self, partial_query: str, max_suggestions: int = 10) -> List[str]:
        """Get search suggestions for partial queries."""
        if not self.is_indexed:
            return []
        
        return self.indexer.get_search_suggestions(partial_query, max_suggestions)
    
    def explain_search(self, query: str) -> Dict[str, Any]:
        """Explain how a search query was interpreted."""
        parsed_query = self.parser.parse_query(query)
        
        explanation = {
            'original_query': query,
            'normalized_query': self.parser._normalize_query(query),
            'query_type': parsed_query.query_type.value,
            'intent': parsed_query.intent.value,
            'search_terms': parsed_query.search_terms,
            'filters': parsed_query.filters,
            'modifiers': parsed_query.modifiers,
            'confidence': parsed_query.confidence,
            'expanded_query': self.parser.expand_abbreviations(query),
            'entity_mentions': self.parser.extract_entity_mentions(query)
        }
        
        return explanation
    
    def _handle_concept_search(self, parsed_query: ParsedQuery, max_results: int) -> List[SearchResult]:
        """Handle basic concept search queries."""
        # Combine search terms into a single query
        search_query = ' '.join(parsed_query.search_terms)
        
        if not search_query.strip():
            search_query = parsed_query.original_query
        
        # Perform semantic search
        results = self.indexer.search_concepts(
            search_query, 
            max_results=max_results,
            filters=parsed_query.filters
        )
        
        return results
    
    def _handle_hierarchy_query(self, parsed_query: ParsedQuery) -> List[SearchResult]:
        """Handle hierarchy-related queries."""
        results = []
        
        if not self.hierarchy_manager:
            # Fall back to concept search
            return self._handle_concept_search(parsed_query, 20)
        
        # Extract concept from search terms
        if parsed_query.search_terms:
            concept_query = ' '.join(parsed_query.search_terms)
            concept_results = self.indexer.search_concepts(concept_query, max_results=5)
            
            if concept_results:
                target_concept = concept_results[0].concept
                
                # Determine hierarchy operation based on intent
                if parsed_query.intent == QueryIntent.LIST:
                    # List children
                    children = self.hierarchy_manager.get_concept_children(target_concept.id)
                    for child in children:
                        if child.concept:
                            result = SearchResult(
                                concept=child.concept,
                                score=0.9,
                                matched_fields=['hierarchy'],
                                matched_terms=['child'],
                                snippet=f"Child of {target_concept.name}"
                            )
                            results.append(result)
                
                elif parsed_query.intent == QueryIntent.SHOW:
                    # Show hierarchy path
                    path = self.hierarchy_manager.get_concept_path(target_concept.id)
                    for concept_id in path:
                        if concept_id in self.indexer.concepts_by_id:
                            concept = self.indexer.concepts_by_id[concept_id]
                            result = SearchResult(
                                concept=concept,
                                score=0.8,
                                matched_fields=['hierarchy'],
                                matched_terms=['path'],
                                snippet=f"Part of hierarchy path"
                            )
                            results.append(result)
        
        return results
    
    def _handle_calculation_query(self, parsed_query: ParsedQuery) -> List[SearchResult]:
        """Handle calculation-related queries."""
        results = []
        
        if not self.relationship_builder:
            # Fall back to concept search
            return self._handle_concept_search(parsed_query, 20)
        
        # Extract concept from search terms
        if parsed_query.search_terms:
            concept_query = ' '.join(parsed_query.search_terms)
            concept_results = self.indexer.search_concepts(concept_query, max_results=5)
            
            if concept_results:
                target_concept = concept_results[0].concept
                
                # Find calculation rules involving this concept
                calc_rules = self.relationship_builder.get_calculation_chain(target_concept.id)
                
                for rule in calc_rules:
                    # Add parent concept
                    if rule.parent_concept in self.indexer.concepts_by_id:
                        parent_concept = self.indexer.concepts_by_id[rule.parent_concept]
                        result = SearchResult(
                            concept=parent_concept,
                            score=0.9,
                            matched_fields=['calculation'],
                            matched_terms=['parent'],
                            snippet=f"Parent in calculation: {rule.parent_concept}"
                        )
                        results.append(result)
                    
                    # Add child concepts
                    for child_id in rule.child_concepts:
                        if child_id in self.indexer.concepts_by_id:
                            child_concept = self.indexer.concepts_by_id[child_id]
                            weight = rule.weights.get(child_id, 1.0)
                            result = SearchResult(
                                concept=child_concept,
                                score=0.8,
                                matched_fields=['calculation'],
                                matched_terms=['component'],
                                snippet=f"Component with weight {weight}"
                            )
                            results.append(result)
        
        return results
    
    def _handle_relationship_query(self, parsed_query: ParsedQuery) -> List[SearchResult]:
        """Handle relationship queries."""
        results = []
        
        if not self.relationship_builder:
            # Fall back to concept search
            return self._handle_concept_search(parsed_query, 20)
        
        # Extract concept from search terms
        if parsed_query.search_terms:
            concept_query = ' '.join(parsed_query.search_terms)
            concept_results = self.indexer.search_concepts(concept_query, max_results=5)
            
            if concept_results:
                target_concept = concept_results[0].concept
                
                # Find related concepts through various relationships
                children = self.relationship_builder.get_concept_children(target_concept.id)
                parents = self.relationship_builder.get_concept_parents(target_concept.id)
                
                # Add children
                for child_id in children:
                    if child_id in self.indexer.concepts_by_id:
                        child_concept = self.indexer.concepts_by_id[child_id]
                        result = SearchResult(
                            concept=child_concept,
                            score=0.8,
                            matched_fields=['relationship'],
                            matched_terms=['child'],
                            snippet=f"Child of {target_concept.name}"
                        )
                        results.append(result)
                
                # Add parents
                for parent_id in parents:
                    if parent_id in self.indexer.concepts_by_id:
                        parent_concept = self.indexer.concepts_by_id[parent_id]
                        result = SearchResult(
                            concept=parent_concept,
                            score=0.8,
                            matched_fields=['relationship'],
                            matched_terms=['parent'],
                            snippet=f"Parent of {target_concept.name}"
                        )
                        results.append(result)
        
        return results
    
    def _apply_modifiers(self, results: List[SearchResult], 
                        modifiers: Dict[str, Any]) -> List[SearchResult]:
        """Apply query modifiers to results."""
        modified_results = results.copy()
        
        # Apply abstract filter
        if 'abstract_filter' in modifiers:
            if modifiers['abstract_filter'] == 'exclude_abstract':
                modified_results = [r for r in modified_results if not r.concept.abstract]
            elif modifiers['abstract_filter'] == 'include_abstract':
                # Already included by default
                pass
        
        # Apply sorting
        if 'sort_by' in modifiers:
            sort_field = modifiers['sort_by']
            if sort_field == 'name':
                modified_results.sort(key=lambda r: r.concept.name)
            elif sort_field == 'score':
                modified_results.sort(key=lambda r: r.score, reverse=True)
            elif sort_field == 'type':
                modified_results.sort(key=lambda r: r.concept.data_type)
        
        # Apply limit
        if 'limit' in modifiers:
            limit = modifiers['limit']
            modified_results = modified_results[:limit]
        
        return modified_results
    
    def _generate_suggestions(self, query: str, parsed_query: ParsedQuery) -> List[str]:
        """Generate search suggestions."""
        suggestions = []
        
        # Get spelling corrections
        corrections = self.parser.suggest_corrections(query)
        suggestions.extend(corrections)
        
        # Get partial query suggestions
        if len(query) >= 3:
            partial_suggestions = self.indexer.get_search_suggestions(query, 5)
            suggestions.extend(partial_suggestions)
        
        # Generate related queries based on search terms
        for term in parsed_query.search_terms:
            if len(term) >= 3:
                term_suggestions = self.indexer.get_search_suggestions(term, 3)
                for suggestion in term_suggestions:
                    if suggestion != term:
                        related_query = query.replace(term, suggestion)
                        suggestions.append(related_query)
        
        # Remove duplicates and limit
        unique_suggestions = list(dict.fromkeys(suggestions))
        return unique_suggestions[:10]
    
    def _generate_related_queries(self, query: str, results: List[SearchResult]) -> List[str]:
        """Generate related queries based on search results."""
        related_queries = []
        
        if not results:
            return related_queries
        
        # Generate queries based on top results
        for result in results[:3]:
            concept = result.concept
            
            # Query for similar concepts
            related_queries.append(f"concepts similar to {concept.name}")
            
            # Query for hierarchy
            related_queries.append(f"children of {concept.name}")
            
            # Query for calculations
            if concept.data_type == 'monetary':
                related_queries.append(f"what includes {concept.name}")
        
        # Generate queries based on concept attributes
        if results:
            first_result = results[0]
            concept = first_result.concept
            
            # Query by taxonomy
            related_queries.append(f"{concept.taxonomy_source} concepts")
            
            # Query by data type
            related_queries.append(f"{concept.data_type} concepts")
            
            # Query by balance type
            if concept.balance_type:
                related_queries.append(f"{concept.balance_type.value} balance concepts")
        
        # Remove duplicates and limit
        unique_queries = list(dict.fromkeys(related_queries))
        return unique_queries[:8]
    
    def get_search_statistics(self) -> Dict[str, Any]:
        """Get search engine statistics."""
        if not self.is_indexed:
            return {'indexed': False}
        
        stats = {
            'indexed': True,
            'total_concepts': len(self.concepts),
            'index_statistics': {
                'unique_terms': len(self.indexer.text_index.term_to_concepts) if self.indexer.text_index else 0,
                'synonym_mappings': len(self.indexer.synonym_map.term_to_synonyms) if self.indexer.synonym_map else 0
            },
            'cache_statistics': {
                'cached_searches': len(self.indexer.search_cache)
            }
        }
        
        return stats