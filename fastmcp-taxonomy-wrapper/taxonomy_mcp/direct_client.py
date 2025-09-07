"""Direct Python API client for Taxonomy Knowledge Base."""

import logging
from typing import Any, Dict, List, Optional
import os
import sys
import re

# Add the project root to the path so we can import taxonomy_kb
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB
from taxonomy_kb.core.query_engine import QueryEngine
from taxonomy_kb.core.search_engine import SearchEngine
from taxonomy_kb.core.semantic_indexer import SemanticIndexer
from taxonomy_kb.models.base import Concept, Relationship, CalculationRule
from taxonomy_kb.core.exceptions import ConceptNotFoundError, QueryError


logger = logging.getLogger(__name__)


class APIError(Exception):
    """Base exception for API errors."""
    
    def __init__(self, message: str, details: Optional[Dict] = None):
        super().__init__(message)
        self.details = details or {}


class ConceptNotFoundError(APIError):
    """Raised when a concept is not found."""
    pass


class ValidationError(APIError):
    """Raised when request validation fails."""
    pass


class DirectTaxonomyClient:
    """Direct Python client for Taxonomy Knowledge Base."""
    
    def __init__(self, db_path: Optional[str] = None):
        """Initialize the client with database connection."""
        self.db_path = db_path or os.path.join(os.path.dirname(__file__), '..', '..', 'taxonomy.db')
        
        # Initialize database and engines
        self.db = KnowledgeGraphDB(db_path=self.db_path)
        self.search_engine = SearchEngine(self.db)
        self.query_engine = QueryEngine(self.db)
        
        # Load and index concepts from database
        try:
            concepts = self.db.query_concepts()
            if concepts:
                self.search_engine.index_concepts(concepts)
                logger.info(f"Search index initialized successfully with {len(concepts)} concepts")
            else:
                logger.warning("No concepts found in database")
        except Exception as e:
            logger.warning(f"Failed to initialize search index: {e}")
        
        logger.info(f"Initialized DirectTaxonomyClient with database: {self.db_path}")
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        pass
    
    async def search_concepts(self, query: str, limit: int = 10) -> Dict[str, Any]:
        """Search for concepts using natural language."""
        try:
            # Simple database-based search (fallback when search engine is not available)
            try:
                search_response = self.search_engine.search(
                    query, 
                    max_results=limit, 
                    include_suggestions=False
                )
                
                results = []
                for result in search_response.results:
                    results.append({
                        "id": result.concept.id,
                        "name": result.concept.name,
                        "description": result.concept.labels.get('standard', result.concept.name),
                        "type": result.concept.data_type,
                        "taxonomy": result.concept.taxonomy_source,
                        "score": result.score,
                        "namespace": result.concept.namespace,
                        "data_type": result.concept.data_type,
                        "period_type": result.concept.period_type.value,
                        "balance_type": result.concept.balance_type.value if result.concept.balance_type else None,
                        "abstract": result.concept.abstract,
                        "labels": result.concept.labels,
                        "documentation": result.concept.documentation
                    })
                
                return {
                    "query": query,
                    "results": results,
                    "total": len(results)
                }
            except Exception as search_error:
                logger.warning(f"Search engine failed, using fallback: {search_error}")
                return await self._fallback_search(query, limit)
            
        except Exception as e:
            logger.error(f"Search failed for query '{query}': {e}")
            raise APIError(f"Search failed: {str(e)}")
    
    async def _fallback_search(self, query: str, limit: int = 10) -> Dict[str, Any]:
        """Enhanced fallback search using improved database queries."""
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Simple approach: use the first keyword from the query
            query_lower = query.lower().strip()
            
            # Extract keywords safely
            try:
                keywords = self._extract_keywords_simple(query_lower)
            except Exception:
                # Fallback to simple word extraction
                words = query_lower.split()
                keywords = [word for word in words if len(word) > 2]
            
            results = []
            
            # Search using each keyword
            for keyword in keywords[:3]:  # Limit to first 3 keywords
                search_term = f"%{keyword}%"
                
                cursor.execute("""
                    SELECT id, name, namespace, data_type, period_type, balance_type, 
                           abstract, taxonomy_source, labels, documentation
                    FROM concepts 
                    WHERE LOWER(name) LIKE ? OR LOWER(labels) LIKE ?
                    LIMIT ?
                """, (search_term, search_term, limit))
                
                rows = cursor.fetchall()
                for row in rows:
                    concept_data = self._row_to_concept_dict(row, base_score=0.8)
                    results.append(concept_data)
            
            # If no results with keywords, try the original query
            if not results:
                search_term = f"%{query_lower}%"
                cursor.execute("""
                    SELECT id, name, namespace, data_type, period_type, balance_type, 
                           abstract, taxonomy_source, labels, documentation
                    FROM concepts 
                    WHERE LOWER(name) LIKE ? OR LOWER(labels) LIKE ?
                    LIMIT ?
                """, (search_term, search_term, limit))
                
                rows = cursor.fetchall()
                for row in rows:
                    concept_data = self._row_to_concept_dict(row, base_score=0.6)
                    results.append(concept_data)
            
            conn.close()
            
            # Remove duplicates and sort by score
            unique_results = []
            seen_ids = set()
            for result in results:
                if result['id'] not in seen_ids:
                    unique_results.append(result)
                    seen_ids.add(result['id'])
            
            unique_results.sort(key=lambda x: x['score'], reverse=True)
            
            return {
                "query": query,
                "results": unique_results[:limit],
                "total": len(unique_results[:limit])
            }
            
        except Exception as e:
            logger.error(f"Enhanced fallback search failed: {e}")
            return {"query": query, "results": [], "total": 0}
    
    def _extract_keywords_simple(self, query: str) -> List[str]:
        """Simple keyword extraction without complex processing."""
        # Basic stop words
        stop_words = {
            'what', 'is', 'are', 'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 
            'for', 'of', 'with', 'by', 'from', 'about', 'as', 'into', 'through', 'during',
            'before', 'after', 'above', 'below', 'up', 'down', 'out', 'off', 'over', 'under',
            'again', 'further', 'then', 'once', 'definition', 'define', 'explain', 'describe',
            'find', 'search', 'look', 'help', 'show', 'tell', 'give', 'get'
        }
        
        # Simple split and filter, remove punctuation
        import re
        words = re.findall(r'\b\w+\b', query.lower())
        keywords = [word for word in words if word not in stop_words and len(word) > 2]
        
        return keywords
    
    def _extract_keywords(self, query: str) -> List[str]:
        """Extract meaningful keywords from query."""
        # Remove common words and extract key terms
        stop_words = {
            'what', 'is', 'are', 'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 
            'for', 'of', 'with', 'by', 'from', 'about', 'as', 'into', 'through', 'during',
            'before', 'after', 'above', 'below', 'up', 'down', 'out', 'off', 'over', 'under',
            'again', 'further', 'then', 'once', 'definition', 'define', 'explain', 'describe',
            'find', 'search', 'look', 'help', 'show', 'tell', 'give', 'get'
        }
        
        # Clean and split query
        words = re.findall(r'\b\w+\b', query.lower())
        keywords = [word for word in words if word not in stop_words and len(word) > 2]
        
        # Add common financial terms mapping
        term_mapping = {
            'revenue': ['income', 'sales', 'turnover', 'receipts', 'fees'],
            'asset': ['property', 'resource', 'holding', 'investment'],
            'liability': ['debt', 'obligation', 'payable', 'loan'],
            'equity': ['capital', 'ownership', 'stock', 'share'],
            'expense': ['cost', 'expenditure', 'outlay', 'spending'],
            'cash': ['money', 'funds', 'liquid', 'currency'],
            'profit': ['earnings', 'income', 'gain', 'margin'],
            'loss': ['deficit', 'shortfall', 'negative'],
            'inventory': ['stock', 'goods', 'merchandise'],
            'receivable': ['receivables', 'amounts', 'due'],
            'payable': ['payables', 'amounts', 'owed']
        }
        
        # Expand keywords with synonyms
        expanded_keywords = keywords.copy()
        for keyword in keywords:
            if keyword in term_mapping:
                expanded_keywords.extend(term_mapping[keyword])
        
        return list(set(expanded_keywords))
    
    def _search_exact_names(self, cursor, keywords: List[str], limit: int) -> List[Dict]:
        """Search for exact keyword matches in concept names."""
        results = []
        
        for keyword in keywords[:3]:  # Limit to top 3 keywords
            search_term = f"%{keyword}%"
            cursor.execute("""
                SELECT id, name, namespace, data_type, period_type, balance_type, 
                       abstract, taxonomy_source, labels, documentation
                FROM concepts 
                WHERE LOWER(name) LIKE ?
                ORDER BY 
                    CASE 
                        WHEN LOWER(name) = ? THEN 1.0
                        WHEN LOWER(name) LIKE ? THEN 0.9
                        WHEN LOWER(name) LIKE ? THEN 0.8
                        ELSE 0.7
                    END DESC
                LIMIT ?
            """, (search_term, keyword, f"{keyword}%", f"%{keyword}%", limit))
            
            rows = cursor.fetchall()
            for row in rows:
                concept_data = self._row_to_concept_dict(row, base_score=0.9)
                results.append(concept_data)
        
        return results
    
    def _search_partial_names(self, cursor, keywords: List[str], limit: int) -> List[Dict]:
        """Search for partial matches in concept names."""
        results = []
        
        # Create a broader search pattern
        search_patterns = []
        for keyword in keywords:
            search_patterns.extend([
                f"%{keyword}%",
                f"%{keyword[:4]}%",  # First 4 characters
                f"%{keyword[-4:]}%"   # Last 4 characters
            ])
        
        for pattern in search_patterns[:5]:  # Limit patterns
            cursor.execute("""
                SELECT id, name, namespace, data_type, period_type, balance_type, 
                       abstract, taxonomy_source, labels, documentation
                FROM concepts 
                WHERE LOWER(name) LIKE ?
                LIMIT ?
            """, (pattern, limit))
            
            rows = cursor.fetchall()
            for row in rows:
                concept_data = self._row_to_concept_dict(row, base_score=0.6)
                results.append(concept_data)
        
        return results
    
    def _search_text_fields(self, cursor, query: str, limit: int) -> List[Dict]:
        """Search in labels and documentation fields."""
        results = []
        
        search_term = f"%{query}%"
        cursor.execute("""
            SELECT id, name, namespace, data_type, period_type, balance_type, 
                   abstract, taxonomy_source, labels, documentation
            FROM concepts 
            WHERE LOWER(labels) LIKE ? OR LOWER(documentation) LIKE ?
            ORDER BY 
                CASE 
                    WHEN LOWER(labels) LIKE ? THEN 0.7
                    WHEN LOWER(documentation) LIKE ? THEN 0.5
                    ELSE 0.3
                END DESC
            LIMIT ?
        """, (search_term, search_term, f"%{query}%", f"%{query}%", limit))
        
        rows = cursor.fetchall()
        for row in rows:
            concept_data = self._row_to_concept_dict(row, base_score=0.4)
            results.append(concept_data)
        
        return results
    
    def _search_fuzzy_concepts(self, cursor, keywords: List[str], limit: int) -> List[Dict]:
        """Fuzzy search for related concepts."""
        results = []
        
        # Search for concepts that might be related to the keywords
        for keyword in keywords[:2]:
            # Look for concepts containing parts of the keyword
            if len(keyword) >= 4:
                partial = keyword[:3]  # First 3 characters
                cursor.execute("""
                    SELECT id, name, namespace, data_type, period_type, balance_type, 
                           abstract, taxonomy_source, labels, documentation
                    FROM concepts 
                    WHERE LOWER(name) LIKE ? OR LOWER(name) LIKE ?
                    LIMIT ?
                """, (f"%{partial}%", f"%{keyword[-3:]}%", limit))
                
                rows = cursor.fetchall()
                for row in rows:
                    concept_data = self._row_to_concept_dict(row, base_score=0.3)
                    results.append(concept_data)
        
        return results
    
    def _row_to_concept_dict(self, row, base_score: float = 0.5) -> Dict:
        """Convert database row to concept dictionary."""
        labels = eval(row[8]) if row[8] else {}
        
        return {
            "id": row[0],
            "name": row[1],
            "namespace": row[2],
            "data_type": row[3],
            "period_type": row[4],
            "balance_type": row[5],
            "abstract": bool(row[6]),
            "taxonomy_source": row[7],
            "labels": labels,
            "documentation": row[9],
            "score": base_score,
            "description": labels.get('standard', row[1]) if labels else row[1],
            "type": row[3],
            "taxonomy": row[7]
        }
    
    async def get_concept_details(
        self,
        concept_id: str,
        include_related: bool = False,
        include_hierarchy: bool = False,
        include_calculations: bool = False
    ) -> Dict[str, Any]:
        """Get detailed information about a concept."""
        try:
            # Get the main concept
            concept = self.query_engine.db.query_concept(concept_id)
            if not concept:
                raise ConceptNotFoundError(f"Concept '{concept_id}' not found")
            
            concept_data = {
                "id": concept.id,
                "name": concept.name,
                "namespace": concept.namespace,
                "data_type": concept.data_type,
                "period_type": concept.period_type.value,
                "balance_type": concept.balance_type.value if concept.balance_type else None,
                "abstract": concept.abstract,
                "taxonomy_source": concept.taxonomy_source,
                "labels": concept.labels,
                "documentation": concept.documentation
            }
            
            result = {"concept": concept_data}
            
            # Get related concepts if requested
            if include_related:
                try:
                    related = self.query_engine.find_related_concepts(concept_id)
                    result["related_concepts"] = [
                        {
                            "id": rel_concept.id,
                            "name": rel_concept.name,
                            "namespace": rel_concept.namespace,
                            "data_type": rel_concept.data_type,
                            "period_type": rel_concept.period_type.value,
                            "balance_type": rel_concept.balance_type.value if rel_concept.balance_type else None,
                            "abstract": rel_concept.abstract,
                            "taxonomy_source": rel_concept.taxonomy_source,
                            "labels": rel_concept.labels
                        }
                        for rel_concept in related[:5]  # Limit to 5
                    ]
                except Exception as e:
                    logger.warning(f"Failed to get related concepts: {e}")
                    result["related_concepts"] = []
            
            # Get hierarchy information if requested
            if include_hierarchy:
                try:
                    hierarchy = self.query_engine.get_concept_hierarchy(concept_id, max_depth=3)
                    result["hierarchy_info"] = {
                        "roles": len(hierarchy.get('hierarchies', [])),
                        "has_children": any(
                            len(h.get('traversal', {}).get('children', [])) > 0 
                            for h in hierarchy.get('hierarchies', [])
                        ),
                        "max_depth": 3,
                        "hierarchies": hierarchy.get('hierarchies', [])
                    }
                except Exception as e:
                    logger.warning(f"Failed to get hierarchy info: {e}")
                    result["hierarchy_info"] = None
            
            # Get calculation information if requested
            if include_calculations:
                try:
                    calc_rules = self.query_engine.get_calculation_chain(concept_id)
                    result["calculation_info"] = [
                        {
                            "parent": rule.parent_concept,
                            "children": rule.child_concepts,
                            "weights": rule.weights,
                            "role": rule.role
                        }
                        for rule in calc_rules[:3]  # Limit to 3
                    ]
                except Exception as e:
                    logger.warning(f"Failed to get calculation info: {e}")
                    result["calculation_info"] = []
            
            return result
            
        except ConceptNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to get concept details for '{concept_id}': {e}")
            raise APIError(f"Concept lookup failed: {str(e)}")
    
    async def query_relationships(
        self,
        concept_id: str,
        relationship_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """Query relationships for a concept."""
        try:
            relationships = self.query_engine.db.query_relationships(concept_id)
            
            # Filter by relationship type if specified
            if relationship_type:
                relationships = [r for r in relationships if r.relationship_type.value == relationship_type]
            
            result = []
            for rel in relationships:
                result.append({
                    "from": rel.from_concept,
                    "to": rel.to_concept,
                    "type": rel.relationship_type.value,
                    "role": rel.role,
                    "order": rel.order,
                    "weight": rel.weight
                })
            
            return {
                "concept_id": concept_id,
                "relationship_type_filter": relationship_type,
                "relationships": result,
                "total_relationships": len(result)
            }
            
        except Exception as e:
            logger.error(f"Failed to query relationships for '{concept_id}': {e}")
            raise APIError(f"Relationship query failed: {str(e)}")
    
    async def validate_calculation(
        self,
        parent_concept: str,
        child_concepts: List[str]
    ) -> Dict[str, Any]:
        """Validate calculation relationships."""
        try:
            validation = self.query_engine.validate_calculation(parent_concept, child_concepts)
            
            return {
                "valid": validation.is_valid,
                "parent": validation.parent_concept,
                "children": validation.child_concepts,
                "expected_weights": validation.expected_weights,
                "actual_weights": validation.actual_weights,
                "errors": validation.errors,
                "warnings": validation.warnings,
                "summary": self._generate_validation_summary(validation)
            }
            
        except Exception as e:
            logger.error(f"Failed to validate calculation for '{parent_concept}': {e}")
            raise APIError(f"Calculation validation failed: {str(e)}")
    
    async def explain_concept(self, concept_id: str) -> Dict[str, Any]:
        """Get natural language explanation of a concept."""
        try:
            concept = self.query_engine.db.query_concept(concept_id)
            if not concept:
                raise ConceptNotFoundError(f"Concept '{concept_id}' not found")
            
            # Get usage information
            usage = self.query_engine.get_concept_usage(concept_id)
            
            # Generate explanation
            explanation = self._generate_detailed_explanation(concept, usage)
            
            return {
                "concept_id": concept_id,
                "explanation": explanation,
                "key_facts": self._extract_key_facts(concept, usage),
                "related_concepts": [
                    rel_concept.id for rel_concept in 
                    self.query_engine.find_related_concepts(concept_id)[:3]
                ]
            }
            
        except ConceptNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to explain concept '{concept_id}': {e}")
            raise APIError(f"Concept explanation failed: {str(e)}")
    
    async def natural_language_query(
        self,
        query: str,
        max_results: int = 10,
        include_explanations: bool = True
    ) -> Dict[str, Any]:
        """Execute complex natural language query."""
        try:
            # Try to use query engine, fallback to search
            try:
                query_result = self.query_engine.execute_query(query)
                
                # Format concepts
                concepts = []
                for concept in query_result.concepts[:max_results]:
                    concepts.append({
                        "id": concept.id,
                        "name": concept.name,
                        "namespace": concept.namespace,
                        "data_type": concept.data_type,
                        "period_type": concept.period_type.value,
                        "balance_type": concept.balance_type.value if concept.balance_type else None,
                        "abstract": concept.abstract,
                        "taxonomy_source": concept.taxonomy_source,
                        "labels": concept.labels,
                        "documentation": concept.documentation
                    })
                
                # Format relationships
                relationships = []
                for rel in query_result.relationships[:10]:  # Limit relationships
                    relationships.append({
                        "from": rel.from_concept,
                        "to": rel.to_concept,
                        "type": rel.relationship_type.value,
                        "role": rel.role,
                        "order": rel.order,
                        "weight": rel.weight
                    })
                
                # Format calculation rules
                calculations = []
                for rule in query_result.calculation_rules[:5]:  # Limit calculations
                    calculations.append({
                        "parent": rule.parent_concept,
                        "children": rule.child_concepts,
                        "weights": rule.weights,
                        "role": rule.role
                    })
                
                # Generate answer and explanation
                answer, explanation, confidence = self._generate_agent_answer(query, query_result)
                
                return {
                    "query": query,
                    "answer": answer,
                    "concepts": concepts,
                    "relationships": relationships,
                    "calculations": calculations,
                    "explanation": explanation if include_explanations else None,
                    "confidence": confidence,
                    "sources": [concept.id for concept in query_result.concepts[:max_results]],
                    "metadata": {
                        "execution_time_ms": query_result.execution_time_ms,
                        "total_concepts": len(query_result.concepts),
                        "total_relationships": len(query_result.relationships),
                        "total_calculations": len(query_result.calculation_rules)
                    }
                }
            except Exception as query_error:
                logger.warning(f"Query engine failed, using fallback: {query_error}")
                return await self._fallback_natural_language_query(query, max_results, include_explanations)
            
        except Exception as e:
            logger.error(f"Failed to process natural language query '{query}': {e}")
            raise APIError(f"Query processing failed: {str(e)}")
    
    async def _fallback_natural_language_query(
        self,
        query: str,
        max_results: int = 10,
        include_explanations: bool = True
    ) -> Dict[str, Any]:
        """Enhanced fallback natural language query using improved search."""
        try:
            # Extract intent and keywords from the query
            query_lower = query.lower().strip()
            keywords = self._extract_keywords(query_lower)
            
            # Determine query intent
            intent = self._classify_query_intent(query_lower)
            
            # Use enhanced search with intent-based optimization
            search_result = await self._fallback_search(query, max_results)
            
            # Get details for top concepts
            concepts = []
            for result in search_result["results"][:5]:  # Get more details for better answers
                try:
                    details = await self.get_concept_details(result["id"])
                    concepts.append(details["concept"])
                except Exception:
                    concepts.append(result)
            
            # Generate intelligent answer based on intent and results
            answer, explanation, confidence = self._generate_intent_based_answer(
                query, intent, concepts, keywords
            )
            
            # Try to get relationships if relevant
            relationships = []
            if intent in ["definition", "components", "hierarchy"] and concepts:
                try:
                    for concept in concepts[:2]:  # Limit to top 2 concepts
                        rel_result = await self.query_relationships(concept["id"])
                        relationships.extend(rel_result.get("relationships", [])[:3])
                except Exception:
                    pass
            
            return {
                "query": query,
                "answer": answer,
                "concepts": concepts,
                "relationships": relationships[:5],  # Limit relationships
                "calculations": [],
                "explanation": explanation if include_explanations else None,
                "confidence": confidence,
                "sources": [c["id"] for c in concepts],
                "metadata": {
                    "execution_time_ms": 0,
                    "total_concepts": len(concepts),
                    "total_relationships": len(relationships),
                    "total_calculations": 0,
                    "fallback_mode": True,
                    "intent": intent,
                    "keywords": keywords
                }
            }
            
        except Exception as e:
            logger.error(f"Enhanced fallback natural language query failed: {e}")
            return {
                "query": query,
                "answer": f"Query processing failed: {str(e)}",
                "concepts": [],
                "relationships": [],
                "calculations": [],
                "explanation": None,
                "confidence": 0.0,
                "sources": [],
                "metadata": {"error": str(e)}
            }
    
    def _classify_query_intent(self, query: str) -> str:
        """Classify the intent of a natural language query."""
        query_lower = query.lower()
        
        # Definition patterns
        if any(pattern in query_lower for pattern in [
            'what is', 'what are', 'define', 'definition', 'explain', 'describe',
            'meaning of', 'tell me about', 'what does', 'what do'
        ]):
            return "definition"
        
        # Component/structure patterns
        elif any(pattern in query_lower for pattern in [
            'components', 'parts', 'elements', 'structure', 'consists of',
            'includes', 'contains', 'made up of', 'composition'
        ]):
            return "components"
        
        # Relationship patterns
        elif any(pattern in query_lower for pattern in [
            'relationship', 'related to', 'connection', 'linked', 'associated',
            'how relate', 'difference between', 'compare'
        ]):
            return "relationship"
        
        # Hierarchy patterns
        elif any(pattern in query_lower for pattern in [
            'hierarchy', 'parent', 'child', 'level', 'structure', 'organization',
            'under', 'above', 'below', 'within'
        ]):
            return "hierarchy"
        
        # Calculation patterns
        elif any(pattern in query_lower for pattern in [
            'calculate', 'calculation', 'formula', 'how to calculate',
            'sum', 'total', 'computed', 'derived'
        ]):
            return "calculation"
        
        # Search patterns
        elif any(pattern in query_lower for pattern in [
            'find', 'search', 'look for', 'show me', 'list', 'what',
            'which', 'identify', 'locate'
        ]):
            return "search"
        
        # Default
        else:
            return "general"
    
    def _generate_intent_based_answer(
        self, query: str, intent: str, concepts: List[Dict], keywords: List[str]
    ) -> tuple:
        """Generate answer based on query intent and results."""
        if not concepts:
            return f"No relevant concepts found for query: '{query}'", None, 0.0
        
        top_concept = concepts[0]
        concept_name = top_concept.get('name', 'Unknown')
        concept_taxonomy = top_concept.get('taxonomy_source', 'Unknown')
        concept_type = top_concept.get('data_type', 'Unknown')
        
        if intent == "definition":
            # Definition intent
            answer = f"{concept_name} is a {concept_type} financial concept from the {concept_taxonomy} taxonomy."
            
            # Add label information if available
            labels = top_concept.get('labels', {})
            if labels.get('standard') and labels['standard'] != concept_name:
                answer += f" It is commonly referred to as '{labels['standard']}'."
            
            # Add documentation if available
            documentation = top_concept.get('documentation')
            if documentation:
                answer += f" {documentation}"
            
            explanation = f"This definition is based on the {concept_taxonomy} taxonomy standard."
            confidence = 0.9
            
        elif intent == "components":
            # Components intent
            if len(concepts) > 1:
                related_names = [c.get('name', 'Unknown') for c in concepts[1:4]]
                answer = f"{concept_name} is related to several concepts including: {', '.join(related_names)}."
            else:
                answer = f"{concept_name} is a {concept_type} concept that may have components defined in the {concept_taxonomy} taxonomy."
            
            explanation = "Component information would be available through calculation relationships in the taxonomy."
            confidence = 0.7
            
        elif intent == "hierarchy":
            # Hierarchy intent
            answer = f"{concept_name} exists within the hierarchical structure of the {concept_taxonomy} taxonomy."
            explanation = "The exact hierarchical position can be determined through presentation relationships."
            confidence = 0.7
            
        elif intent == "relationship":
            # Relationship intent
            if len(concepts) > 1:
                answer = f"{concept_name} is related to {len(concepts)-1} other financial concepts in the taxonomy."
            else:
                answer = f"{concept_name} has various relationships with other concepts in the {concept_taxonomy} taxonomy."
            
            explanation = "Relationships include parent-child, summation, and other semantic connections."
            confidence = 0.8
            
        else:
            # General/search intent
            if len(concepts) == 1:
                answer = f"Found {concept_name}, a {concept_type} concept from the {concept_taxonomy} taxonomy."
            else:
                answer = f"Found {len(concepts)} relevant concepts for '{query}'. The most relevant is {concept_name} from {concept_taxonomy}."
            
            explanation = f"Results based on keyword matching: {', '.join(keywords[:3])}."
            confidence = 0.8
        
        return answer, explanation, confidence
    
    async def health_check(self) -> Dict[str, Any]:
        """Check system health status."""
        try:
            # Test database connection by querying a concept
            concept_count = self._get_concept_count()
            relationship_count = self._get_relationship_count()
            
            # Test search engine
            try:
                test_search = self.search_engine.search("assets", max_results=1)
                search_working = len(test_search.results) > 0
            except Exception as e:
                logger.warning(f"Search engine test failed: {e}")
                search_working = False
            
            # Test query engine
            try:
                test_query = self.query_engine.execute_query("test query")
                query_working = True
            except Exception as e:
                logger.warning(f"Query engine test failed: {e}")
                query_working = False
            
            return {
                "status": "healthy",
                "database": {
                    "path": self.db_path,
                    "concept_count": concept_count,
                    "relationship_count": relationship_count,
                    "connected": True
                },
                "search_engine": {
                    "working": search_working,
                    "test_results": test_search.results if search_working else 0
                },
                "query_engine": {
                    "working": query_working,
                    "cache_enabled": self.query_engine.cache_enabled
                },
                "summary": f"System healthy with {concept_count} concepts and {relationship_count} relationships"
            }
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "database": {
                    "path": self.db_path,
                    "connected": False
                }
            }
    
    def _get_concept_count(self) -> int:
        """Get concept count from database."""
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM concepts")
            count = cursor.fetchone()[0]
            conn.close()
            return count
        except Exception as e:
            logger.error(f"Failed to get concept count: {e}")
            return 0
    
    def _get_relationship_count(self) -> int:
        """Get relationship count from database."""
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM relationships")
            count = cursor.fetchone()[0]
            conn.close()
            return count
        except Exception as e:
            logger.error(f"Failed to get relationship count: {e}")
            return 0
    
    def _generate_validation_summary(self, validation) -> str:
        """Generate a summary of validation results."""
        if validation.is_valid:
            return f"The calculation is valid. {validation.parent_concept} correctly equals the sum of its {len(validation.child_concepts)} child concepts."
        else:
            error_count = len(validation.errors)
            warning_count = len(validation.warnings)
            return f"The calculation is invalid with {error_count} errors and {warning_count} warnings."
    
    def _generate_detailed_explanation(self, concept, usage) -> str:
        """Generate a detailed explanation of a concept."""
        explanation_parts = []
        
        # Basic definition
        explanation_parts.append(f"{concept.name} is a financial concept defined in the {concept.taxonomy_source} taxonomy.")
        
        # Technical details
        explanation_parts.append(f"Technically, it is a {concept.data_type} data type with {concept.period_type} period type.")
        
        if concept.balance_type:
            explanation_parts.append(f"It has a {concept.balance_type} balance, meaning it increases with {concept.balance_type} entries.")
        
        # Usage in relationships
        if usage['total_relationships'] > 0:
            explanation_parts.append(f"This concept participates in {usage['total_relationships']} relationships with other concepts.")
            
            if usage['parent_relationships'] > 0:
                explanation_parts.append(f"It serves as a parent to {usage['parent_relationships']} other concepts.")
            
            if usage['child_relationships'] > 0:
                explanation_parts.append(f"It is a child of {usage['child_relationships']} parent concepts.")
        
        # Calculation involvement
        if usage['total_calculation_involvement'] > 0:
            explanation_parts.append(f"It is involved in {usage['total_calculation_involvement']} calculation relationships.")
        
        # Labels and documentation
        if concept.labels:
            standard_label = concept.labels.get('standard')
            if standard_label and standard_label != concept.name:
                explanation_parts.append(f"It is commonly referred to as '{standard_label}'.")
        
        if concept.documentation:
            explanation_parts.append(f"Official documentation states: {concept.documentation}")
        
        return " ".join(explanation_parts)
    
    def _extract_key_facts(self, concept, usage) -> List[str]:
        """Extract key facts about a concept."""
        facts = []
        
        facts.append(f"Taxonomy: {concept.taxonomy_source}")
        facts.append(f"Data Type: {concept.data_type}")
        facts.append(f"Period Type: {concept.period_type}")
        
        if concept.balance_type:
            facts.append(f"Balance Type: {concept.balance_type}")
        
        if concept.abstract:
            facts.append("Abstract: Yes")
        
        if usage['total_relationships'] > 0:
            facts.append(f"Total Relationships: {usage['total_relationships']}")
        
        if usage['total_calculation_involvement'] > 0:
            facts.append(f"Calculation Involvement: {usage['total_calculation_involvement']}")
        
        return facts
    
    def _generate_agent_answer(self, query: str, query_result) -> tuple:
        """Generate a direct answer for the agent."""
        if not query_result.concepts:
            return "No relevant concepts found for your query.", None, 0.0
        
        # Analyze query intent
        query_lower = query.lower()
        
        if "what is" in query_lower or "define" in query_lower:
            # Definition query
            top_concept = query_result.concepts[0]
            
            answer = f"{top_concept.name} is a {top_concept.data_type} concept in the {top_concept.taxonomy_source} taxonomy."
            if top_concept.labels.get('standard'):
                answer += f" It is labeled as '{top_concept.labels['standard']}'."
            if top_concept.documentation:
                answer += f" {top_concept.documentation}"
            
            explanation = f"This information comes from the concept definition in the {top_concept.taxonomy_source} taxonomy."
            confidence = 0.9
            
        elif "components" in query_lower or "includes" in query_lower or "calculation" in query_lower:
            # Calculation query
            if query_result.calculation_rules:
                rule = query_result.calculation_rules[0]
                answer = f"{rule.parent_concept} consists of {len(rule.child_concepts)} components: {', '.join(rule.child_concepts)}."
                explanation = "This information comes from the calculation linkbase data."
                confidence = 0.9
            else:
                answer = f"The components and calculation relationships for {query_result.concepts[0].name} would need to be retrieved from the calculation rules."
                explanation = "This requires accessing the calculation linkbase data."
                confidence = 0.7
        
        elif "hierarchy" in query_lower or "children" in query_lower or "parent" in query_lower:
            # Hierarchy query
            if query_result.relationships:
                parent_rels = [r for r in query_result.relationships if r.to_concept == query_result.concepts[0].id]
                child_rels = [r for r in query_result.relationships if r.from_concept == query_result.concepts[0].id]
                
                answer = f"{query_result.concepts[0].name} has {len(child_rels)} child concepts and {len(parent_rels)} parent concepts in the hierarchy."
                explanation = "This information comes from the presentation linkbase."
                confidence = 0.8
            else:
                answer = f"The hierarchy information for {query_result.concepts[0].name} shows its position in the taxonomy structure."
                explanation = "This information comes from the presentation linkbase."
                confidence = 0.7
        
        else:
            # General search
            top_concept = query_result.concepts[0]
            
            answer = f"Found {len(query_result.concepts)} relevant concepts. The most relevant is {top_concept.name}"
            if top_concept.labels.get('standard'):
                answer += f" ('{top_concept.labels['standard']}')"
            answer += f", which is a {top_concept.data_type} concept from the {top_concept.taxonomy_source} taxonomy."
            
            explanation = f"Results ranked by relevance. Found {len(query_result.concepts)} concepts, {len(query_result.relationships)} relationships, and {len(query_result.calculation_rules)} calculations."
            confidence = 0.8
        
        return answer, explanation, confidence


# Global client instance
_global_client: Optional[DirectTaxonomyClient] = None


async def get_client() -> DirectTaxonomyClient:
    """Get or create global client instance."""
    global _global_client
    if _global_client is None:
        _global_client = DirectTaxonomyClient()
    return _global_client