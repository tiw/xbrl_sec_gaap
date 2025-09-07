"""Specialized interface for Large Language Model Agents."""

from typing import Dict, List, Optional, Any, Union
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field
import json

from .models import ConceptResponse, SearchResultResponse, ErrorResponse
from .routes import get_search_engine, get_query_engine, get_database
from ..core.search_engine import SearchEngine
from ..core.query_engine import QueryEngine
from ..storage.knowledge_graph_db import KnowledgeGraphDB
from ..core.logging_config import get_logger

logger = get_logger('api.agent')

# Create agent router
agent_router = APIRouter(prefix="/agent", tags=["agent"])


class AgentQueryRequest(BaseModel):
    """Simplified query request for agents."""
    query: str = Field(..., description="Natural language query")
    context: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional context")
    max_results: int = Field(10, ge=1, le=50, description="Maximum results to return")
    include_explanations: bool = Field(True, description="Include explanations in responses")
    
    class Config:
        schema_extra = {
            "example": {
                "query": "What are the components of total assets?",
                "context": {
                    "user_role": "financial_analyst",
                    "report_type": "balance_sheet"
                },
                "max_results": 10,
                "include_explanations": True
            }
        }


class AgentResponse(BaseModel):
    """Simplified response for agents."""
    answer: str = Field(..., description="Direct answer to the query")
    concepts: List[ConceptResponse] = Field(default_factory=list, description="Relevant concepts")
    relationships: List[Dict[str, Any]] = Field(default_factory=list, description="Relevant relationships")
    calculations: List[Dict[str, Any]] = Field(default_factory=list, description="Relevant calculations")
    explanation: Optional[str] = None
    confidence: float = Field(0.0, ge=0.0, le=1.0, description="Confidence score")
    sources: List[str] = Field(default_factory=list, description="Source references")
    
    class Config:
        schema_extra = {
            "example": {
                "answer": "Total assets consists of current assets and noncurrent assets, each with a weight of 1.0 in the calculation.",
                "concepts": [],
                "relationships": [],
                "calculations": [],
                "explanation": "This information comes from the GAAP taxonomy calculation relationships.",
                "confidence": 0.95,
                "sources": ["gaap:Assets", "gaap:CurrentAssets", "gaap:NoncurrentAssets"]
            }
        }


class ConceptLookupRequest(BaseModel):
    """Request for concept lookup."""
    concept_id: str = Field(..., description="Concept identifier")
    include_related: bool = Field(False, description="Include related concepts")
    include_hierarchy: bool = Field(False, description="Include hierarchy information")
    include_calculations: bool = Field(False, description="Include calculation rules")
    
    class Config:
        schema_extra = {
            "example": {
                "concept_id": "gaap:Assets",
                "include_related": True,
                "include_hierarchy": True,
                "include_calculations": True
            }
        }


class ConceptLookupResponse(BaseModel):
    """Response for concept lookup."""
    concept: ConceptResponse
    related_concepts: List[ConceptResponse] = Field(default_factory=list)
    hierarchy_info: Optional[Dict[str, Any]] = None
    calculation_info: List[Dict[str, Any]] = Field(default_factory=list)
    summary: str = Field(..., description="Human-readable summary")
    
    class Config:
        schema_extra = {
            "example": {
                "concept": {
                    "id": "gaap:Assets",
                    "name": "Assets",
                    "data_type": "monetary"
                },
                "related_concepts": [],
                "hierarchy_info": None,
                "calculation_info": [],
                "summary": "Assets is a monetary concept representing the total assets of an entity."
            }
        }


@agent_router.post("/query", response_model=AgentResponse)
async def agent_query(
    request: AgentQueryRequest,
    search_engine: SearchEngine = Depends(get_search_engine),
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """
    Process a natural language query from an agent.
    
    This endpoint is optimized for LLM agents and provides:
    - Direct answers to questions
    - Relevant concepts and relationships
    - Explanations and confidence scores
    - Source references for verification
    """
    try:
        logger.info(f"Agent query: {request.query}")
        
        # Execute the query using the search engine
        search_response = search_engine.search(
            request.query,
            max_results=request.max_results,
            include_suggestions=False
        )
        
        # Analyze the query to determine the best response
        answer, explanation, confidence = _generate_agent_answer(
            request.query,
            search_response,
            request.context
        )
        
        # Extract relevant information
        concepts = []
        relationships = []
        calculations = []
        sources = []
        
        for result in search_response.results:
            concepts.append(ConceptResponse(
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
            ))
            sources.append(result.concept.id)
            
            # Get relationships if relevant
            try:
                concept_relationships = query_engine.db.query_relationships(result.concept.id)
                for rel in concept_relationships[:3]:  # Limit to top 3
                    relationships.append({
                        "from": rel.from_concept,
                        "to": rel.to_concept,
                        "type": rel.relationship_type.value,
                        "role": rel.role
                    })
            except:
                pass
            
            # Get calculations if relevant
            try:
                calc_rules = query_engine.get_calculation_chain(result.concept.id)
                for rule in calc_rules[:2]:  # Limit to top 2
                    calculations.append({
                        "parent": rule.parent_concept,
                        "children": rule.child_concepts,
                        "weights": rule.weights
                    })
            except:
                pass
        
        return AgentResponse(
            answer=answer,
            concepts=concepts[:5],  # Limit concepts
            relationships=relationships[:5],  # Limit relationships
            calculations=calculations[:3],  # Limit calculations
            explanation=explanation if request.include_explanations else None,
            confidence=confidence,
            sources=list(set(sources))  # Remove duplicates
        )
        
    except Exception as e:
        logger.error(f"Agent query failed: {e}")
        raise HTTPException(status_code=500, detail=f"Query processing failed: {str(e)}")


@agent_router.get("/concept/{concept_id}", response_model=ConceptLookupResponse)
async def lookup_concept(
    concept_id: str,
    include_related: bool = Query(False, description="Include related concepts"),
    include_hierarchy: bool = Query(False, description="Include hierarchy information"),
    include_calculations: bool = Query(False, description="Include calculation rules"),
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """
    Look up detailed information about a specific concept.
    
    This endpoint provides comprehensive information about a concept including:
    - Basic concept details
    - Related concepts (optional)
    - Hierarchy information (optional)
    - Calculation rules (optional)
    - Human-readable summary
    """
    try:
        # Get the main concept
        concept = query_engine.db.query_concept(concept_id)
        if not concept:
            raise HTTPException(status_code=404, detail=f"Concept '{concept_id}' not found")
        
        concept_response = ConceptResponse(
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
        
        # Get related concepts if requested
        related_concepts = []
        if include_related:
            try:
                related = query_engine.find_related_concepts(concept_id)
                related_concepts = [
                    ConceptResponse(
                        id=rel_concept.id,
                        name=rel_concept.name,
                        namespace=rel_concept.namespace,
                        data_type=rel_concept.data_type,
                        period_type=rel_concept.period_type.value,
                        balance_type=rel_concept.balance_type.value if rel_concept.balance_type else None,
                        abstract=rel_concept.abstract,
                        taxonomy_source=rel_concept.taxonomy_source,
                        labels=rel_concept.labels
                    )
                    for rel_concept in related[:5]  # Limit to 5
                ]
            except:
                pass
        
        # Get hierarchy information if requested
        hierarchy_info = None
        if include_hierarchy:
            try:
                hierarchy = query_engine.get_concept_hierarchy(concept_id, max_depth=3)
                hierarchy_info = {
                    "roles": len(hierarchy.get('hierarchies', [])),
                    "has_children": any(
                        len(h.get('traversal', {}).get('children', [])) > 0 
                        for h in hierarchy.get('hierarchies', [])
                    ),
                    "max_depth": 3
                }
            except:
                pass
        
        # Get calculation information if requested
        calculation_info = []
        if include_calculations:
            try:
                calc_rules = query_engine.get_calculation_chain(concept_id)
                calculation_info = [
                    {
                        "parent": rule.parent_concept,
                        "children": rule.child_concepts,
                        "weights": rule.weights,
                        "role": rule.role
                    }
                    for rule in calc_rules[:3]  # Limit to 3
                ]
            except:
                pass
        
        # Generate summary
        summary = _generate_concept_summary(concept, related_concepts, hierarchy_info, calculation_info)
        
        return ConceptLookupResponse(
            concept=concept_response,
            related_concepts=related_concepts,
            hierarchy_info=hierarchy_info,
            calculation_info=calculation_info,
            summary=summary
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Concept lookup failed: {e}")
        raise HTTPException(status_code=500, detail=f"Concept lookup failed: {str(e)}")


@agent_router.get("/search/simple")
async def simple_search(
    q: str = Query(..., description="Search query"),
    limit: int = Query(5, ge=1, le=20, description="Number of results"),
    search_engine: SearchEngine = Depends(get_search_engine)
):
    """
    Simple search endpoint optimized for agents.
    
    Returns a simplified list of concepts matching the query.
    """
    try:
        response = search_engine.search(q, max_results=limit, include_suggestions=False)
        
        results = []
        for result in response.results:
            results.append({
                "id": result.concept.id,
                "name": result.concept.name,
                "description": result.concept.labels.get('standard', result.concept.name),
                "type": result.concept.data_type,
                "taxonomy": result.concept.taxonomy_source,
                "score": result.score
            })
        
        return {
            "query": q,
            "results": results,
            "total": len(results)
        }
        
    except Exception as e:
        logger.error(f"Simple search failed: {e}")
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@agent_router.get("/validate/calculation")
async def validate_calculation_simple(
    parent: str = Query(..., description="Parent concept ID"),
    children: str = Query(..., description="Comma-separated child concept IDs"),
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """
    Simple calculation validation endpoint for agents.
    
    Validates whether the specified children correctly sum to the parent.
    """
    try:
        child_list = [child.strip() for child in children.split(',')]
        
        validation = query_engine.validate_calculation(parent, child_list)
        
        return {
            "valid": validation.is_valid,
            "parent": validation.parent_concept,
            "children": validation.child_concepts,
            "errors": validation.errors,
            "warnings": validation.warnings,
            "summary": _generate_validation_summary(validation)
        }
        
    except Exception as e:
        logger.error(f"Calculation validation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Validation failed: {str(e)}")


@agent_router.get("/explain/concept/{concept_id}")
async def explain_concept(
    concept_id: str,
    query_engine: QueryEngine = Depends(get_query_engine)
):
    """
    Get a natural language explanation of a concept.
    
    Provides a comprehensive explanation suitable for agents to understand
    and relay to users.
    """
    try:
        concept = query_engine.db.query_concept(concept_id)
        if not concept:
            raise HTTPException(status_code=404, detail=f"Concept '{concept_id}' not found")
        
        # Get usage information
        usage = query_engine.get_concept_usage(concept_id)
        
        # Generate explanation
        explanation = _generate_detailed_explanation(concept, usage)
        
        return {
            "concept_id": concept_id,
            "explanation": explanation,
            "key_facts": _extract_key_facts(concept, usage),
            "related_concepts": [
                rel_concept.id for rel_concept in 
                query_engine.find_related_concepts(concept_id)[:3]
            ]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Concept explanation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Explanation failed: {str(e)}")


def _generate_agent_answer(query: str, search_response, context: Dict[str, Any]) -> tuple:
    """Generate a direct answer for the agent."""
    if not search_response.results:
        return "No relevant concepts found for your query.", None, 0.0
    
    # Analyze query intent
    query_lower = query.lower()
    
    if "what is" in query_lower or "define" in query_lower:
        # Definition query
        top_result = search_response.results[0]
        concept = top_result.concept
        
        answer = f"{concept.name} is a {concept.data_type} concept in the {concept.taxonomy_source} taxonomy."
        if concept.labels.get('standard'):
            answer += f" It is labeled as '{concept.labels['standard']}'."
        if concept.documentation:
            answer += f" {concept.documentation}"
        
        explanation = f"This information comes from the concept definition in the {concept.taxonomy_source} taxonomy."
        confidence = top_result.score
        
    elif "components" in query_lower or "includes" in query_lower or "calculation" in query_lower:
        # Calculation query
        if search_response.results:
            concept = search_response.results[0].concept
            answer = f"The components and calculation relationships for {concept.name} would need to be retrieved from the calculation rules."
            explanation = "This requires accessing the calculation linkbase data."
            confidence = 0.8
        else:
            answer = "No calculation information found."
            explanation = None
            confidence = 0.0
    
    elif "hierarchy" in query_lower or "children" in query_lower or "parent" in query_lower:
        # Hierarchy query
        if search_response.results:
            concept = search_response.results[0].concept
            answer = f"The hierarchy information for {concept.name} shows its position in the taxonomy structure."
            explanation = "This information comes from the presentation linkbase."
            confidence = 0.8
        else:
            answer = "No hierarchy information found."
            explanation = None
            confidence = 0.0
    
    else:
        # General search
        top_result = search_response.results[0]
        concept = top_result.concept
        
        answer = f"Found {len(search_response.results)} relevant concepts. The most relevant is {concept.name}"
        if concept.labels.get('standard'):
            answer += f" ('{concept.labels['standard']}')"
        answer += f", which is a {concept.data_type} concept from the {concept.taxonomy_source} taxonomy."
        
        explanation = f"Results ranked by relevance score. Top result has a score of {top_result.score:.2f}."
        confidence = top_result.score
    
    return answer, explanation, confidence


def _generate_concept_summary(concept, related_concepts, hierarchy_info, calculation_info) -> str:
    """Generate a human-readable summary of a concept."""
    summary_parts = []
    
    # Basic information
    summary_parts.append(f"{concept.name} is a {concept.data_type} concept from the {concept.taxonomy_source} taxonomy.")
    
    # Period and balance type
    if concept.balance_type:
        summary_parts.append(f"It has a {concept.balance_type} balance type and {concept.period_type} period type.")
    else:
        summary_parts.append(f"It has a {concept.period_type} period type.")
    
    # Abstract status
    if concept.abstract:
        summary_parts.append("This is an abstract concept used for grouping other concepts.")
    
    # Labels
    if concept.labels:
        labels_text = ", ".join([f"{role}: '{label}'" for role, label in concept.labels.items()])
        summary_parts.append(f"Labels: {labels_text}.")
    
    # Related concepts
    if related_concepts:
        summary_parts.append(f"It has {len(related_concepts)} related concepts.")
    
    # Hierarchy
    if hierarchy_info:
        if hierarchy_info.get('has_children'):
            summary_parts.append("It has child concepts in the hierarchy.")
        summary_parts.append(f"It appears in {hierarchy_info.get('roles', 0)} different roles.")
    
    # Calculations
    if calculation_info:
        summary_parts.append(f"It participates in {len(calculation_info)} calculation relationships.")
    
    # Documentation
    if concept.documentation:
        summary_parts.append(f"Documentation: {concept.documentation}")
    
    return " ".join(summary_parts)


def _generate_validation_summary(validation) -> str:
    """Generate a summary of validation results."""
    if validation.is_valid:
        return f"The calculation is valid. {validation.parent_concept} correctly equals the sum of its {len(validation.child_concepts)} child concepts."
    else:
        error_count = len(validation.errors)
        warning_count = len(validation.warnings)
        return f"The calculation is invalid with {error_count} errors and {warning_count} warnings."


def _generate_detailed_explanation(concept, usage) -> str:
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


def _extract_key_facts(concept, usage) -> List[str]:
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