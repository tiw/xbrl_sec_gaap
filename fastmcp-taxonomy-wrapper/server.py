"""FastMCP server for Taxonomy Knowledge Base API wrapper."""

import json
import logging
from typing import List

from fastmcp import FastMCP

from taxonomy_mcp.direct_client import get_client
from taxonomy_mcp.config import config
from taxonomy_mcp.models import ConceptResult, MCPError
from taxonomy_mcp.parsers import ResponseParser

# Configure logging
logging.basicConfig(
    level=getattr(logging, config.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

# Create FastMCP server instance
mcp = FastMCP(
    name=config.server_name,
    instructions="""
    This server provides access to financial taxonomy data from GAAP and SRT taxonomies.
    Use the available tools to search for concepts, get detailed information, query relationships,
    validate calculations, and get explanations of financial concepts.
    
    Available tools:
    - search_concepts: Search for financial concepts using natural language
    - get_concept_details: Get comprehensive information about a specific concept
    - query_relationships: Query relationships for a specific concept
    - validate_calculation: Validate calculation relationships between concepts
    - explain_concept: Get natural language explanation of a concept
    - natural_language_query: Execute complex natural language queries
    """
)


@mcp.tool
async def search_concepts(query: str, limit: int = 10) -> str:
    """
    Search for financial concepts using natural language queries.
    
    This tool allows you to find relevant financial taxonomy concepts by searching
    with natural language descriptions. It returns a list of matching concepts
    with relevance scores.
    
    Args:
        query: Natural language search query (e.g., "total revenue", "current assets")
        limit: Maximum number of results to return (1-50, default: 10)
    
    Returns:
        JSON string containing search results with concept details and scores
    """
    try:
        # Validate parameters
        if not query or not query.strip():
            error = MCPError(
                code="INVALID_QUERY",
                message="Query cannot be empty",
                suggestion="Provide a non-empty search query"
            )
            return json.dumps({"error": error.dict()})
        
        if limit < 1 or limit > 50:
            error = MCPError(
                code="INVALID_LIMIT",
                message="Limit must be between 1 and 50",
                suggestion="Provide a limit value between 1 and 50"
            )
            return json.dumps({"error": error.dict()})
        
        # Get API client and make request
        client = await get_client()
        async with client:
            api_response = await client.search_concepts(query.strip(), limit)
        
        # Parse response
        concepts = ResponseParser.parse_search_response(api_response)
        
        # Format response
        result = {
            "query": query,
            "total_results": len(concepts),
            "concepts": [concept.dict() for concept in concepts]
        }
        
        logger.info(f"Search completed: '{query}' returned {len(concepts)} results")
        return json.dumps(result, indent=2)
        
    except Exception as e:
        logger.error(f"Search failed for query '{query}': {e}")
        error = ResponseParser.format_error(e)
        return json.dumps({"error": error.dict()})


@mcp.tool
async def get_concept_details(
    concept_id: str,
    include_related: bool = False,
    include_hierarchy: bool = False,
    include_calculations: bool = False
) -> str:
    """
    Get comprehensive information about a specific financial concept.
    
    This tool retrieves detailed information about a financial concept including
    its definition, labels, documentation, and optionally related concepts,
    hierarchy information, and calculation rules.
    
    Args:
        concept_id: The concept identifier (e.g., "gaap:Assets", "us-gaap:Revenue")
        include_related: Whether to include related concepts (default: False)
        include_hierarchy: Whether to include hierarchy information (default: False)
        include_calculations: Whether to include calculation rules (default: False)
    
    Returns:
        JSON string containing detailed concept information
    """
    try:
        # Validate parameters
        if not concept_id or not concept_id.strip():
            error = MCPError(
                code="INVALID_CONCEPT_ID",
                message="Concept ID cannot be empty",
                suggestion="Provide a valid concept identifier (e.g., 'gaap:Assets')"
            )
            return json.dumps({"error": error.dict()})
        
        # Get API client and make request
        client = await get_client()
        async with client:
            api_response = await client.get_concept_details(
                concept_id.strip(),
                include_related=include_related,
                include_hierarchy=include_hierarchy,
                include_calculations=include_calculations
            )
        
        # Parse response
        concept_details = ResponseParser.parse_concept_details_response(api_response)
        
        # Format response
        result = concept_details.dict()
        
        logger.info(f"Concept details retrieved for: {concept_id}")
        return json.dumps(result, indent=2)
        
    except Exception as e:
        logger.error(f"Failed to get concept details for '{concept_id}': {e}")
        error = ResponseParser.format_error(e)
        return json.dumps({"error": error.dict()})


@mcp.tool
async def query_relationships(concept_id: str, relationship_type: str = None) -> str:
    """
    Query relationships for a specific financial concept.
    
    This tool retrieves all relationships (or filtered by type) for a given concept,
    showing how it connects to other concepts in the taxonomy hierarchy.
    
    Args:
        concept_id: The concept identifier to query relationships for
        relationship_type: Optional filter by relationship type (e.g., "summation-item", "parent-child")
    
    Returns:
        JSON string containing list of relationships with metadata
    """
    try:
        # Validate parameters
        if not concept_id or not concept_id.strip():
            error = MCPError(
                code="INVALID_CONCEPT_ID",
                message="Concept ID cannot be empty",
                suggestion="Provide a valid concept identifier"
            )
            return json.dumps({"error": error.dict()})
        
        # Get API client and make request
        client = await get_client()
        async with client:
            api_response = await client.query_relationships(
                concept_id.strip(),
                relationship_type.strip() if relationship_type else None
            )
        
        # Parse response
        relationships = ResponseParser.parse_relationships_response(api_response)
        
        # Format response
        result = {
            "concept_id": concept_id,
            "relationship_type_filter": relationship_type,
            "total_relationships": len(relationships),
            "relationships": [rel.dict() for rel in relationships]
        }
        
        logger.info(f"Relationships retrieved for: {concept_id} (count: {len(relationships)})")
        return json.dumps(result, indent=2)
        
    except Exception as e:
        logger.error(f"Failed to query relationships for '{concept_id}': {e}")
        error = ResponseParser.format_error(e)
        return json.dumps({"error": error.dict()})


@mcp.tool
async def validate_calculation(parent_concept: str, child_concepts: str) -> str:
    """
    Validate calculation relationships between financial concepts.
    
    This tool checks whether the specified child concepts correctly sum to
    the parent concept according to the taxonomy's calculation rules.
    
    Args:
        parent_concept: The parent concept ID that should equal the sum
        child_concepts: Comma-separated list of child concept IDs
    
    Returns:
        JSON string containing validation results with errors and warnings
    """
    try:
        # Validate parameters
        if not parent_concept or not parent_concept.strip():
            error = MCPError(
                code="INVALID_PARENT_CONCEPT",
                message="Parent concept ID cannot be empty",
                suggestion="Provide a valid parent concept identifier"
            )
            return json.dumps({"error": error.dict()})
        
        if not child_concepts or not child_concepts.strip():
            error = MCPError(
                code="INVALID_CHILD_CONCEPTS",
                message="Child concepts cannot be empty",
                suggestion="Provide comma-separated child concept identifiers"
            )
            return json.dumps({"error": error.dict()})
        
        # Parse child concepts
        child_list = [child.strip() for child in child_concepts.split(',') if child.strip()]
        
        if not child_list:
            error = MCPError(
                code="NO_CHILD_CONCEPTS",
                message="No valid child concepts provided",
                suggestion="Provide at least one child concept identifier"
            )
            return json.dumps({"error": error.dict()})
        
        # Get API client and make request
        client = await get_client()
        async with client:
            api_response = await client.validate_calculation(
                parent_concept.strip(),
                child_list
            )
        
        # Parse response
        validation_result = ResponseParser.parse_validation_response(api_response)
        
        # Format response
        result = validation_result.dict()
        
        logger.info(f"Calculation validation completed for {parent_concept} with {len(child_list)} children")
        return json.dumps(result, indent=2)
        
    except Exception as e:
        logger.error(f"Failed to validate calculation for '{parent_concept}': {e}")
        error = ResponseParser.format_error(e)
        return json.dumps({"error": error.dict()})


@mcp.tool
async def explain_concept(concept_id: str) -> str:
    """
    Get a natural language explanation of a financial concept.
    
    This tool provides a comprehensive, human-readable explanation of what
    a financial concept means, how it's used, and its key characteristics.
    
    Args:
        concept_id: The concept identifier to explain
    
    Returns:
        JSON string containing explanation, key facts, and related concepts
    """
    try:
        # Validate parameters
        if not concept_id or not concept_id.strip():
            error = MCPError(
                code="INVALID_CONCEPT_ID",
                message="Concept ID cannot be empty",
                suggestion="Provide a valid concept identifier to explain"
            )
            return json.dumps({"error": error.dict()})
        
        # Get API client and make request
        client = await get_client()
        async with client:
            api_response = await client.explain_concept(concept_id.strip())
        
        # Parse response
        explanation_data = ResponseParser.parse_explanation_response(api_response)
        
        # Format response
        result = {
            "concept_id": concept_id,
            "explanation": explanation_data.get("explanation", "No explanation available"),
            "key_facts": explanation_data.get("key_facts", []),
            "related_concepts": explanation_data.get("related_concepts", [])
        }
        
        logger.info(f"Explanation generated for concept: {concept_id}")
        return json.dumps(result, indent=2)
        
    except Exception as e:
        logger.error(f"Failed to explain concept '{concept_id}': {e}")
        error = ResponseParser.format_error(e)
        return json.dumps({"error": error.dict()})


@mcp.tool
async def natural_language_query(
    query: str,
    max_results: int = 10,
    include_explanations: bool = True
) -> str:
    """
    Execute complex natural language queries against the taxonomy.
    
    This tool processes sophisticated questions about financial concepts,
    relationships, and calculations, returning comprehensive results with
    concepts, relationships, calculations, and explanations.
    
    Args:
        query: Natural language query (e.g., "What are the components of total assets?")
        max_results: Maximum number of results to return (default: 10)
        include_explanations: Whether to include detailed explanations (default: True)
    
    Returns:
        JSON string containing comprehensive query results
    """
    try:
        # Validate parameters
        if not query or not query.strip():
            error = MCPError(
                code="INVALID_QUERY",
                message="Query cannot be empty",
                suggestion="Provide a natural language question about financial concepts"
            )
            return json.dumps({"error": error.dict()})
        
        if max_results < 1 or max_results > 50:
            error = MCPError(
                code="INVALID_MAX_RESULTS",
                message="Max results must be between 1 and 50",
                suggestion="Provide a max_results value between 1 and 50"
            )
            return json.dumps({"error": error.dict()})
        
        # Get API client and make request
        client = await get_client()
        async with client:
            api_response = await client.natural_language_query(
                query.strip(),
                max_results=max_results,
                include_explanations=include_explanations
            )
        
        # Parse response
        query_result = ResponseParser.parse_query_response(api_response)
        
        # Format response
        result = query_result.dict()
        
        logger.info(f"Natural language query completed: '{query}' returned {len(query_result.concepts)} concepts")
        return json.dumps(result, indent=2)
        
    except Exception as e:
        logger.error(f"Failed to process natural language query '{query}': {e}")
        error = ResponseParser.format_error(e)
        return json.dumps({"error": error.dict()})


@mcp.tool
async def health_check() -> str:
    """
    Check the health status of the MCP server and underlying API.
    
    This tool verifies connectivity to the Taxonomy Knowledge Base API
    and reports the overall system status.
    
    Returns:
        JSON string containing health status and system information
    """
    try:
        # Get API client and check health
        client = await get_client()
        async with client:
            api_health = await client.health_check()
        
        # Format health response
        result = {
            "mcp_server": {
                "status": "healthy",
                "name": config.server_name,
                "version": "0.2.0"
            },
            "taxonomy_api": {
                "status": "healthy",
                "type": "direct_python_integration",
                "response": api_health
            },
            "configuration": {
                "log_level": config.log_level,
                "integration": "direct_python_api"
            },
            "timestamp": "2024-01-01T00:00:00Z"  # Would use actual timestamp
        }
        
        logger.info("Health check completed successfully")
        return json.dumps(result, indent=2)
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        
        # Return partial health info even on failure
        result = {
            "mcp_server": {
                "status": "healthy",
                "name": config.server_name,
                "version": "0.2.0"
            },
            "taxonomy_api": {
                "status": "unhealthy",
                "type": "direct_python_integration",
                "error": str(e)
            },
            "configuration": {
                "log_level": config.log_level,
                "integration": "direct_python_api"
            }
        }
        
        return json.dumps(result, indent=2)


if __name__ == "__main__":
    logger.info(f"Starting {config.server_name} MCP server")
    logger.info(f"Integration: Direct Python API (no HTTP server required)")
    mcp.run()