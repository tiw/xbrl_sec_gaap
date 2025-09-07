"""API routes for taxonomy knowledge base."""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
import time
from datetime import datetime

from .models import (
    ConceptResponse, RelationshipResponse, CalculationRuleResponse,
    SearchRequest, SearchResponse, SearchResultResponse,
    HierarchyResponse, ValidationRequest, ValidationResultResponse,
    ConceptUsageResponse, TaxonomyCoverageResponse,
    QueryRequest, QueryResponse, BatchRequest, BatchResponse,
    SuggestionsResponse, StatisticsResponse, ErrorResponse, HealthResponse,
    ConceptFilters
)
from ..core.search_engine import SearchEngine
from ..core.query_engine import QueryEngine
from ..storage.knowledge_graph_db import KnowledgeGraphDB
from ..storage.cache_manager import CacheCoordinator
from ..core.exceptions import ConceptNotFoundError, QueryError, StorageError
from ..core.logging_config import get_logger

logger = get_logger('api')

# Global instances (will be injected by dependency injection)
search_engine: Optional[SearchEngine] = None
query_engine: Optional[QueryEngine] = None
db: Optional[KnowledgeGraphDB] = None
cache_coordinator: Optional[CacheCoordinator] = None

# Startup time for uptime calculation
startup_time = time.time()


def get_search_engine() -> SearchEngine:
    """Dependency to get search engine instance."""
    if search_engine is None:
        raise HTTPException(status_code=503, detail="Search engine not initialized")
    return search_engine


def get_query_engine() -> QueryEngine:
    """Dependency to get query engine instance."""
    if query_engine is None:
        raise HTTPException(status_code=503, detail="Query engine not initialized")
    return query_engine


def get_database() -> KnowledgeGraphDB:
    """Dependency to get database instance."""
    if db is None:
        raise HTTPException(status_code=503, detail="Database not initialized")
    return db


def get_cache_coordinator() -> CacheCoordinator:
    """Dependency to get cache coordinator instance."""
    if cache_coordinator is None:
        raise HTTPException(status_code=503, detail="Cache coordinator not initialized")
    return cache_coordinator


# Create routers
concepts_router = APIRouter(prefix="/concepts", tags=["concepts"])
search_router = APIRouter(prefix="/search", tags=["search"])
relationships_router = APIRouter(prefix="/relationships", tags=["relationships"])
calculations_router = APIRouter(prefix="/calculations", tags=["calculations"])
hierarchies_router = APIRouter(prefix="/hierarchies", tags=["hierarchies"])
query_router = APIRouter(prefix="/query", tags=["query"])
system_router = APIRouter(prefix="/system", tags=["system"])


# Concept endpoints
@concepts_router.get("/{concept_id}", response_model=ConceptResponse)
async def get_concept(
    concept_id: str,
    database: KnowledgeGraphDB = Depends(get_database)
):
    """Get a specific concept by ID."""
    try:
        concept = database.query_concept(concept_id)
        if not concept:
            raise HTTPException(status_code=404, detail=f"Concept '{concept_id}' not found")
        
        return ConceptResponse(
            id=concept.id,
            name=concept.name,
            namespace=concept.namespace,
            data_type=concept.data_type,
            period_type=concept.period_type.value,
            balance_type=concept.balance_type.value if concept.balance_type else None,
            abstract=concept.abstract,
            nillable=concept.nillable,
            taxonomy_source=concept.taxonomy_source,
            substitution_group=concept.substitution_group,
            type_name=concept.type_name,
            labels=concept.labels,
            documentation=concept.documentation,
            references=[ref.__dict__ for ref in concept.references] if concept.references else []
        )
    except Exception as e:
        logger.error(f"Error getting concept {concept_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@concepts_router.get("/", response_model=List[ConceptResponse])
async def list_concepts(
    filters: ConceptFilters = Depends(),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    database: KnowledgeGraphDB = Depends(get_database)
):
    """List concepts with optional filters."""
    try:
        # Convert filters to dict
        filter_dict = {}
        if filters.taxonomy_source:
            filter_dict['taxonomy_source'] = filters.taxonomy_source
        if filters.data_type:
            filter_dict['data_type'] = filters.data_type
        if filters.period_type:
            filter_dict['period_type'] = filters.period_type
        if filters.balance_type:
            filter_dict['balance_type'] = filters.balance_type
        if filters.abstract is not None:
            filter_dict['abstract'] = filters.abstract
        if filters.name_pattern:
            filter_dict['name'] = filters.name_pattern
        
        concepts = database.query_concepts(filter_dict, limit, offset)
        
        return [
            ConceptResponse(
                id=concept.id,
                name=concept.name,
                namespace=concept.namespace,
                data_type=concept.data_type,
                period_type=concept.period_type.value,
                balance_type=concept.balance_type.value if concept.balance_type else None,
                abstract=concept.abstract,
                nillable=concept.nillable,
                taxonomy_source=concept.taxonomy_source,
                substitution_group=concept.substitution_group,
                type_name=concept.type_name,
                labels=concept.labels,
                documentation=concept.documentation,
                references=[ref.__dict__ for ref in concept.references] if concept.references else []
            )
            for concept in concepts
        ]
    except Exception as e:
        logger.error(f"Error listing concepts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@concepts_router.get("/{concept_id}/usage", response_model=ConceptUsageResponse)
async def get_concept_usage(
    concept_id: str,
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """Get usage statistics for a concept."""
    try:
        usage = query_engine.get_concept_usage(concept_id)
        
        return ConceptUsageResponse(
            concept=ConceptResponse(
                id=usage['concept'].id,
                name=usage['concept'].name,
                namespace=usage['concept'].namespace,
                data_type=usage['concept'].data_type,
                period_type=usage['concept'].period_type.value,
                balance_type=usage['concept'].balance_type.value if usage['concept'].balance_type else None,
                abstract=usage['concept'].abstract,
                nillable=usage['concept'].nillable,
                taxonomy_source=usage['concept'].taxonomy_source,
                labels=usage['concept'].labels,
                documentation=usage['concept'].documentation
            ),
            total_relationships=usage['total_relationships'],
            relationship_counts=usage['relationship_counts'],
            parent_relationships=usage['parent_relationships'],
            child_relationships=usage['child_relationships'],
            parent_in_calculations=usage['parent_in_calculations'],
            child_in_calculations=usage['child_in_calculations'],
            total_calculation_involvement=usage['total_calculation_involvement']
        )
    except ConceptNotFoundError:
        raise HTTPException(status_code=404, detail=f"Concept '{concept_id}' not found")
    except Exception as e:
        logger.error(f"Error getting concept usage: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Search endpoints
@search_router.post("/", response_model=SearchResponse)
async def search_concepts(
    request: SearchRequest,
    search_engine: SearchEngine = Depends(get_search_engine)
):
    """Search for concepts using natural language queries."""
    try:
        response = search_engine.search(
            request.query,
            max_results=request.limit,
            include_suggestions=request.include_suggestions
        )
        
        return SearchResponse(
            results=[
                SearchResultResponse(
                    concept=ConceptResponse(
                        id=result.concept.id,
                        name=result.concept.name,
                        namespace=result.concept.namespace,
                        data_type=result.concept.data_type,
                        period_type=result.concept.period_type.value,
                        balance_type=result.concept.balance_type.value if result.concept.balance_type else None,
                        abstract=result.concept.abstract,
                        nillable=result.concept.nillable,
                        taxonomy_source=result.concept.taxonomy_source,
                        labels=result.concept.labels,
                        documentation=result.concept.documentation
                    ),
                    score=result.score,
                    matched_fields=result.matched_fields,
                    matched_terms=result.matched_terms,
                    snippet=result.snippet
                )
                for result in response.results
            ],
            total_results=response.total_results,
            search_time_ms=response.search_time_ms,
            query_info={
                'original_query': response.query_info.original_query,
                'query_type': response.query_info.query_type.value,
                'intent': response.query_info.intent.value,
                'search_terms': response.query_info.search_terms,
                'filters': response.query_info.filters,
                'confidence': response.query_info.confidence
            },
            suggestions=response.suggestions,
            related_queries=response.related_queries
        )
    except Exception as e:
        logger.error(f"Error searching concepts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@search_router.get("/suggestions", response_model=SuggestionsResponse)
async def get_search_suggestions(
    q: str = Query(..., description="Partial query string"),
    limit: int = Query(10, ge=1, le=50),
    search_engine: SearchEngine = Depends(get_search_engine)
):
    """Get search suggestions for partial queries."""
    try:
        suggestions = search_engine.get_suggestions(q, limit)
        return SuggestionsResponse(suggestions=suggestions)
    except Exception as e:
        logger.error(f"Error getting suggestions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@search_router.get("/{concept_id}/similar", response_model=List[SearchResultResponse])
async def find_similar_concepts(
    concept_id: str,
    limit: int = Query(10, ge=1, le=50),
    search_engine: SearchEngine = Depends(get_search_engine)
):
    """Find concepts similar to the given concept."""
    try:
        similar = search_engine.find_similar(concept_id, limit)
        
        return [
            SearchResultResponse(
                concept=ConceptResponse(
                    id=result.concept.id,
                    name=result.concept.name,
                    namespace=result.concept.namespace,
                    data_type=result.concept.data_type,
                    period_type=result.concept.period_type.value,
                    balance_type=result.concept.balance_type.value if result.concept.balance_type else None,
                    abstract=result.concept.abstract,
                    taxonomy_source=result.concept.taxonomy_source,
                    labels=result.concept.labels
                ),
                score=result.score,
                matched_fields=result.matched_fields,
                matched_terms=result.matched_terms,
                snippet=result.snippet
            )
            for result in similar
        ]
    except Exception as e:
        logger.error(f"Error finding similar concepts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Relationship endpoints
@relationships_router.get("/{concept_id}", response_model=List[RelationshipResponse])
async def get_concept_relationships(
    concept_id: str,
    relationship_type: Optional[str] = Query(None, description="Filter by relationship type"),
    database: KnowledgeGraphDB = Depends(get_database)
):
    """Get relationships for a concept."""
    try:
        relationships = database.query_relationships(concept_id, relationship_type)
        
        return [
            RelationshipResponse(
                from_concept=rel.from_concept,
                to_concept=rel.to_concept,
                relationship_type=rel.relationship_type.value,
                role=rel.role,
                order=rel.order,
                weight=rel.weight,
                preferred_label=rel.preferred_label,
                use=rel.use,
                priority=rel.priority
            )
            for rel in relationships
        ]
    except Exception as e:
        logger.error(f"Error getting relationships: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@relationships_router.get("/{concept_id}/related", response_model=List[ConceptResponse])
async def get_related_concepts(
    concept_id: str,
    relation_types: Optional[List[str]] = Query(None, description="Filter by relationship types"),
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """Get concepts related to the given concept."""
    try:
        related = query_engine.find_related_concepts(concept_id, relation_types)
        
        return [
            ConceptResponse(
                id=concept.id,
                name=concept.name,
                namespace=concept.namespace,
                data_type=concept.data_type,
                period_type=concept.period_type.value,
                balance_type=concept.balance_type.value if concept.balance_type else None,
                abstract=concept.abstract,
                taxonomy_source=concept.taxonomy_source,
                labels=concept.labels
            )
            for concept in related
        ]
    except Exception as e:
        logger.error(f"Error getting related concepts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Calculation endpoints
@calculations_router.get("/{concept_id}", response_model=List[CalculationRuleResponse])
async def get_calculation_rules(
    concept_id: str,
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """Get calculation rules involving a concept."""
    try:
        rules = query_engine.get_calculation_chain(concept_id)
        
        return [
            CalculationRuleResponse(
                parent_concept=rule.parent_concept,
                child_concepts=rule.child_concepts,
                weights=rule.weights,
                role=rule.role
            )
            for rule in rules
        ]
    except Exception as e:
        logger.error(f"Error getting calculation rules: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@calculations_router.post("/validate", response_model=ValidationResultResponse)
async def validate_calculation(
    request: ValidationRequest,
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """Validate a calculation relationship."""
    try:
        result = query_engine.validate_calculation(
            request.parent_concept,
            request.child_concepts
        )
        
        return ValidationResultResponse(
            is_valid=result.is_valid,
            parent_concept=result.parent_concept,
            child_concepts=result.child_concepts,
            expected_weights=result.expected_weights,
            actual_weights=result.actual_weights,
            errors=result.errors,
            warnings=result.warnings
        )
    except Exception as e:
        logger.error(f"Error validating calculation: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Hierarchy endpoints
@hierarchies_router.get("/{concept_id}", response_model=HierarchyResponse)
async def get_concept_hierarchy(
    concept_id: str,
    max_depth: Optional[int] = Query(None, ge=1, le=10, description="Maximum hierarchy depth"),
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """Get the hierarchy for a specific concept."""
    try:
        hierarchy = query_engine.get_concept_hierarchy(concept_id, max_depth)
        return HierarchyResponse(**hierarchy)
    except ConceptNotFoundError:
        raise HTTPException(status_code=404, detail=f"Concept '{concept_id}' not found")
    except Exception as e:
        logger.error(f"Error getting hierarchy: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Query endpoints
@query_router.post("/", response_model=QueryResponse)
async def execute_query(
    request: QueryRequest,
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """Execute a complex natural language query."""
    try:
        result = query_engine.execute_query(request.query, request.use_cache)
        
        return QueryResponse(
            concepts=[
                ConceptResponse(
                    id=concept.id,
                    name=concept.name,
                    namespace=concept.namespace,
                    data_type=concept.data_type,
                    period_type=concept.period_type.value,
                    balance_type=concept.balance_type.value if concept.balance_type else None,
                    abstract=concept.abstract,
                    taxonomy_source=concept.taxonomy_source,
                    labels=concept.labels
                )
                for concept in result.concepts
            ],
            relationships=[
                RelationshipResponse(
                    from_concept=rel.from_concept,
                    to_concept=rel.to_concept,
                    relationship_type=rel.relationship_type.value,
                    role=rel.role,
                    order=rel.order,
                    weight=rel.weight
                )
                for rel in result.relationships
            ],
            calculation_rules=[
                CalculationRuleResponse(
                    parent_concept=rule.parent_concept,
                    child_concepts=rule.child_concepts,
                    weights=rule.weights,
                    role=rule.role
                )
                for rule in result.calculation_rules
            ],
            metadata=result.metadata,
            query_info={
                'original_query': result.query_info.original_query,
                'query_type': result.query_info.query_type.value,
                'intent': result.query_info.intent.value,
                'search_terms': result.query_info.search_terms,
                'filters': result.query_info.filters,
                'confidence': result.query_info.confidence
            },
            execution_time_ms=result.execution_time_ms
        )
    except QueryError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error executing query: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@query_router.get("/explain", response_model=Dict[str, Any])
async def explain_query(
    q: str = Query(..., description="Query to explain"),
    search_engine: SearchEngine = Depends(get_search_engine)
):
    """Explain how a query would be interpreted."""
    try:
        explanation = search_engine.explain_search(q)
        return explanation
    except Exception as e:
        logger.error(f"Error explaining query: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# System endpoints
@system_router.get("/health", response_model=HealthResponse)
async def health_check(
    database: KnowledgeGraphDB = Depends(get_database),
    cache_coordinator: CacheCoordinator = Depends(get_cache_coordinator),
    search_engine: SearchEngine = Depends(get_search_engine)
):
    """Health check endpoint."""
    try:
        # Check database
        db_stats = database.get_statistics()
        db_status = "connected" if db_stats else "error"
        
        # Check cache
        cache_stats = cache_coordinator.get_all_statistics()
        cache_status = "active" if cache_stats else "error"
        
        # Check search engine
        search_stats = search_engine.get_search_statistics()
        
        return HealthResponse(
            status="healthy",
            version="0.1.0",
            uptime_seconds=time.time() - startup_time,
            database_status=db_status,
            cache_status=cache_status,
            statistics={
                **db_stats,
                **search_stats,
                'cache_hit_rate': cache_stats.get('totals', {}).get('overall_hit_rate', 0)
            }
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return HealthResponse(
            status="unhealthy",
            version="0.1.0",
            uptime_seconds=time.time() - startup_time,
            database_status="error",
            cache_status="error",
            statistics={}
        )


@system_router.get("/statistics", response_model=StatisticsResponse)
async def get_system_statistics(
    database: KnowledgeGraphDB = Depends(get_database),
    cache_coordinator: CacheCoordinator = Depends(get_cache_coordinator),
    search_engine: SearchEngine = Depends(get_search_engine)
):
    """Get comprehensive system statistics."""
    try:
        db_stats = database.get_statistics()
        cache_stats = cache_coordinator.get_all_statistics()
        search_stats = search_engine.get_search_statistics()
        
        return StatisticsResponse(
            database_statistics=db_stats,
            cache_statistics=cache_stats,
            search_statistics=search_stats
        )
    except Exception as e:
        logger.error(f"Error getting statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@system_router.post("/cache/clear")
async def clear_caches(
    background_tasks: BackgroundTasks,
    cache_coordinator: CacheCoordinator = Depends(get_cache_coordinator),
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """Clear all caches."""
    try:
        def clear_all():
            cache_coordinator.clear_all_caches()
            query_engine.clear_cache()
        
        background_tasks.add_task(clear_all)
        return {"message": "Cache clearing initiated"}
    except Exception as e:
        logger.error(f"Error clearing caches: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@system_router.get("/coverage/{taxonomy_source}", response_model=TaxonomyCoverageResponse)
async def get_taxonomy_coverage(
    taxonomy_source: str,
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """Get taxonomy coverage analysis."""
    try:
        coverage = query_engine.analyze_taxonomy_coverage(taxonomy_source)
        return TaxonomyCoverageResponse(**coverage)
    except Exception as e:
        logger.error(f"Error getting taxonomy coverage: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Documentation endpoints
@system_router.get("/docs/interactive")
async def get_interactive_docs():
    """Get interactive API testing page."""
    try:
        from ..api.docs_generator import APIDocsGenerator
        docs_generator = APIDocsGenerator()
        html_content = docs_generator.generate_interactive_test_page()
        
        from fastapi.responses import HTMLResponse
        return HTMLResponse(content=html_content)
    except Exception as e:
        logger.error(f"Error generating interactive docs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@system_router.get("/docs/agent-guide")
async def get_agent_guide():
    """Get comprehensive agent guide."""
    try:
        from ..api.docs_generator import APIDocsGenerator
        docs_generator = APIDocsGenerator()
        guide_content = docs_generator.generate_agent_guide()
        
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse(content=guide_content, media_type="text/markdown")
    except Exception as e:
        logger.error(f"Error generating agent guide: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@system_router.get("/docs/curl-examples")
async def get_curl_examples():
    """Get cURL examples for API testing."""
    try:
        from ..api.docs_generator import APIDocsGenerator
        docs_generator = APIDocsGenerator()
        curl_content = docs_generator.generate_curl_examples()
        
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse(content=curl_content, media_type="text/plain")
    except Exception as e:
        logger.error(f"Error generating cURL examples: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@system_router.get("/docs/postman")
async def get_postman_collection():
    """Get Postman collection for API testing."""
    try:
        from ..api.docs_generator import APIDocsGenerator
        docs_generator = APIDocsGenerator()
        collection = docs_generator.generate_postman_collection()
        
        return collection
    except Exception as e:
        logger.error(f"Error generating Postman collection: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Batch endpoints
@concepts_router.post("/batch", response_model=BatchResponse)
async def get_concepts_batch(
    request: BatchRequest,
    database: KnowledgeGraphDB = Depends(get_database)
):
    """Get multiple concepts in a single request."""
    start_time = time.time()
    
    try:
        concepts = []
        relationships = []
        calculation_rules = []
        errors = []
        
        for concept_id in request.concept_ids:
            try:
                concept = database.query_concept(concept_id)
                if concept:
                    concepts.append(ConceptResponse(
                        id=concept.id,
                        name=concept.name,
                        namespace=concept.namespace,
                        data_type=concept.data_type,
                        period_type=concept.period_type.value,
                        balance_type=concept.balance_type.value if concept.balance_type else None,
                        abstract=concept.abstract,
                        nillable=concept.nillable,
                        taxonomy_source=concept.taxonomy_source,
                        substitution_group=concept.substitution_group,
                        type_name=concept.type_name,
                        labels=concept.labels,
                        documentation=concept.documentation,
                        references=[ref.__dict__ for ref in concept.references] if concept.references else []
                    ))
                    
                    if request.include_relationships:
                        rels = database.query_relationships(concept_id)
                        relationships.extend([
                            RelationshipResponse(
                                from_concept=rel.from_concept,
                                to_concept=rel.to_concept,
                                relationship_type=rel.relationship_type.value,
                                role=rel.role,
                                order=rel.order,
                                weight=rel.weight,
                                preferred_label=rel.preferred_label,
                                use=rel.use,
                                priority=rel.priority
                            )
                            for rel in rels
                        ])
                    
                    if request.include_calculations:
                        calc_rules = database.get_calculation_chain(concept_id)
                        calculation_rules.extend([
                            CalculationRuleResponse(
                                parent_concept=rule.parent_concept,
                                child_concepts=rule.child_concepts,
                                weights=rule.weights,
                                role=rule.role
                            )
                            for rule in calc_rules
                        ])
                else:
                    errors.append(f"Concept '{concept_id}' not found")
            except Exception as e:
                errors.append(f"Error processing '{concept_id}': {str(e)}")
        
        processing_time = (time.time() - start_time) * 1000
        
        response_data = {
            "concepts": concepts,
            "relationships": relationships,
            "calculation_rules": calculation_rules,
            "processing_time_ms": processing_time
        }
        
        if errors:
            response_data["errors"] = errors
        
        return BatchResponse(**response_data)
    except Exception as e:
        logger.error(f"Error processing batch request: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@search_router.post("/batch", response_model=List[SearchResponse])
async def batch_search(
    queries: List[SearchRequest],
    search_engine: SearchEngine = Depends(get_search_engine)
):
    """Execute multiple search queries in a single request."""
    start_time = time.time()
    
    try:
        results = []
        
        for search_request in queries:
            try:
                response = search_engine.search(
                    search_request.query,
                    max_results=search_request.limit,
                    include_suggestions=search_request.include_suggestions
                )
                
                search_response = SearchResponse(
                    results=[
                        SearchResultResponse(
                            concept=ConceptResponse(
                                id=result.concept.id,
                                name=result.concept.name,
                                namespace=result.concept.namespace,
                                data_type=result.concept.data_type,
                                period_type=result.concept.period_type.value,
                                balance_type=result.concept.balance_type.value if result.concept.balance_type else None,
                                abstract=result.concept.abstract,
                                taxonomy_source=result.concept.taxonomy_source,
                                labels=result.concept.labels,
                                documentation=result.concept.documentation
                            ),
                            score=result.score,
                            matched_fields=result.matched_fields,
                            matched_terms=result.matched_terms,
                            snippet=result.snippet
                        )
                        for result in response.results
                    ],
                    total_results=response.total_results,
                    search_time_ms=response.search_time_ms,
                    query_info={
                        'original_query': response.query_info.original_query,
                        'query_type': response.query_info.query_type.value,
                        'intent': response.query_info.intent.value,
                        'search_terms': response.query_info.search_terms,
                        'filters': response.query_info.filters,
                        'confidence': response.query_info.confidence
                    },
                    suggestions=response.suggestions,
                    related_queries=response.related_queries
                )
                
                results.append(search_response)
                
            except Exception as e:
                logger.error(f"Error in batch search for query '{search_request.query}': {e}")
                # Add empty response for failed queries
                results.append(SearchResponse(
                    results=[],
                    total_results=0,
                    search_time_ms=0.0,
                    query_info={
                        'original_query': search_request.query,
                        'query_type': 'error',
                        'intent': 'unknown',
                        'search_terms': [],
                        'filters': {},
                        'confidence': 0.0
                    },
                    suggestions=[],
                    related_queries=[]
                ))
        
        processing_time = (time.time() - start_time) * 1000
        logger.info(f"Batch search completed in {processing_time:.2f}ms for {len(queries)} queries")
        
        return results
        
    except Exception as e:
        logger.error(f"Error processing batch search: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@query_router.post("/batch", response_model=List[QueryResponse])
async def batch_query(
    queries: List[QueryRequest],
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """Execute multiple complex queries in a single request."""
    start_time = time.time()
    
    try:
        results = []
        
        for query_request in queries:
            try:
                result = query_engine.execute_query(query_request.query, query_request.use_cache)
                
                query_response = QueryResponse(
                    concepts=[
                        ConceptResponse(
                            id=concept.id,
                            name=concept.name,
                            namespace=concept.namespace,
                            data_type=concept.data_type,
                            period_type=concept.period_type.value,
                            balance_type=concept.balance_type.value if concept.balance_type else None,
                            abstract=concept.abstract,
                            taxonomy_source=concept.taxonomy_source,
                            labels=concept.labels,
                            documentation=concept.documentation
                        )
                        for concept in result.concepts
                    ],
                    relationships=[
                        RelationshipResponse(
                            from_concept=rel.from_concept,
                            to_concept=rel.to_concept,
                            relationship_type=rel.relationship_type.value,
                            role=rel.role,
                            order=rel.order,
                            weight=rel.weight
                        )
                        for rel in result.relationships
                    ],
                    calculation_rules=[
                        CalculationRuleResponse(
                            parent_concept=rule.parent_concept,
                            child_concepts=rule.child_concepts,
                            weights=rule.weights,
                            role=rule.role
                        )
                        for rule in result.calculation_rules
                    ],
                    metadata=result.metadata,
                    query_info={
                        'original_query': result.query_info.original_query,
                        'query_type': result.query_info.query_type.value,
                        'intent': result.query_info.intent.value,
                        'search_terms': result.query_info.search_terms,
                        'filters': result.query_info.filters,
                        'confidence': result.query_info.confidence
                    },
                    execution_time_ms=result.execution_time_ms
                )
                
                results.append(query_response)
                
            except Exception as e:
                logger.error(f"Error in batch query for '{query_request.query}': {e}")
                # Add empty response for failed queries
                results.append(QueryResponse(
                    concepts=[],
                    relationships=[],
                    calculation_rules=[],
                    metadata={'error': str(e)},
                    query_info={
                        'original_query': query_request.query,
                        'query_type': 'error',
                        'intent': 'unknown',
                        'search_terms': [],
                        'filters': {},
                        'confidence': 0.0
                    },
                    execution_time_ms=0.0
                ))
        
        processing_time = (time.time() - start_time) * 1000
        logger.info(f"Batch query completed in {processing_time:.2f}ms for {len(queries)} queries")
        
        return results
        
    except Exception as e:
        logger.error(f"Error processing batch query: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Initialize global instances (called by main app)
def initialize_api_components(
    search_eng: SearchEngine,
    query_eng: QueryEngine,
    database: KnowledgeGraphDB,
    cache_coord: CacheCoordinator
):
    """Initialize global API components."""
    global search_engine, query_engine, db, cache_coordinator
    search_engine = search_eng
    query_engine = query_eng
    db = database
    cache_coordinator = cache_coord