"""Response parsers for converting API responses to MCP format."""

import logging
from typing import Any, Dict, List, Optional

from .client import APIError, ConceptNotFoundError, ServiceUnavailableError, ValidationError
from .models import (
    CalculationRule,
    ConceptDetails,
    ConceptResult,
    MCPError,
    QueryResponse,
    RelationshipResult,
    ValidationResult,
)

logger = logging.getLogger(__name__)


class ResponseParser:
    """Parser for converting API responses to MCP-compatible formats."""
    
    @staticmethod
    def parse_search_response(api_response: Dict[str, Any]) -> List[ConceptResult]:
        """Parse search API response to list of ConceptResult."""
        try:
            results = api_response.get('results', [])
            concepts = []
            
            for result in results:
                concept = ConceptResult(
                    id=result.get('id', ''),
                    name=result.get('name', ''),
                    description=result.get('description', result.get('name', '')),
                    type=result.get('type', 'unknown'),
                    taxonomy=result.get('taxonomy', 'unknown'),
                    score=result.get('score', 0.0)
                )
                concepts.append(concept)
            
            return concepts
            
        except Exception as e:
            logger.error(f"Error parsing search response: {e}")
            raise APIError(f"Failed to parse search response: {str(e)}")
    
    @staticmethod
    def parse_concept_details_response(api_response: Dict[str, Any]) -> ConceptDetails:
        """Parse concept details API response to ConceptDetails."""
        try:
            # Parse main concept
            concept_data = api_response.get('concept', {})
            main_concept = ConceptResult(
                id=concept_data.get('id', ''),
                name=concept_data.get('name', ''),
                description=concept_data.get('labels', {}).get('standard', concept_data.get('name', '')),
                type=concept_data.get('data_type', 'unknown'),
                taxonomy=concept_data.get('taxonomy_source', 'unknown')
            )
            
            # Parse related concepts
            related_concepts = []
            for rel_concept in api_response.get('related_concepts', []):
                related = ConceptResult(
                    id=rel_concept.get('id', ''),
                    name=rel_concept.get('name', ''),
                    description=rel_concept.get('labels', {}).get('standard', rel_concept.get('name', '')),
                    type=rel_concept.get('data_type', 'unknown'),
                    taxonomy=rel_concept.get('taxonomy_source', 'unknown')
                )
                related_concepts.append(related)
            
            # Parse calculation info
            calculation_info = []
            for calc in api_response.get('calculation_info', []):
                rule = CalculationRule(
                    parent=calc.get('parent', ''),
                    children=calc.get('children', []),
                    weights=calc.get('weights', []),
                    role=calc.get('role')
                )
                calculation_info.append(rule)
            
            return ConceptDetails(
                concept=main_concept,
                related_concepts=related_concepts,
                hierarchy_info=api_response.get('hierarchy_info'),
                calculation_info=calculation_info,
                summary=api_response.get('summary', f"Details for {main_concept.name}")
            )
            
        except Exception as e:
            logger.error(f"Error parsing concept details response: {e}")
            raise APIError(f"Failed to parse concept details: {str(e)}")
    
    @staticmethod
    def parse_relationships_response(api_response: List[Dict[str, Any]]) -> List[RelationshipResult]:
        """Parse relationships API response to list of RelationshipResult."""
        try:
            relationships = []
            
            for rel_data in api_response:
                relationship = RelationshipResult(
                    from_concept=rel_data.get('from_concept', ''),
                    to_concept=rel_data.get('to_concept', ''),
                    relationship_type=rel_data.get('relationship_type', 'unknown'),
                    role=rel_data.get('role'),
                    weight=rel_data.get('weight')
                )
                relationships.append(relationship)
            
            return relationships
            
        except Exception as e:
            logger.error(f"Error parsing relationships response: {e}")
            raise APIError(f"Failed to parse relationships: {str(e)}")
    
    @staticmethod
    def parse_validation_response(api_response: Dict[str, Any]) -> ValidationResult:
        """Parse validation API response to ValidationResult."""
        try:
            return ValidationResult(
                is_valid=api_response.get('valid', False),
                parent_concept=api_response.get('parent', ''),
                child_concepts=api_response.get('children', []),
                errors=api_response.get('errors', []),
                warnings=api_response.get('warnings', []),
                summary=api_response.get('summary', 'Validation completed')
            )
            
        except Exception as e:
            logger.error(f"Error parsing validation response: {e}")
            raise APIError(f"Failed to parse validation result: {str(e)}")
    
    @staticmethod
    def parse_explanation_response(api_response: Dict[str, Any]) -> Dict[str, Any]:
        """Parse explanation API response."""
        try:
            return {
                'explanation': api_response.get('explanation', 'No explanation available'),
                'key_facts': api_response.get('key_facts', []),
                'related_concepts': api_response.get('related_concepts', [])
            }
            
        except Exception as e:
            logger.error(f"Error parsing explanation response: {e}")
            raise APIError(f"Failed to parse explanation: {str(e)}")
    
    @staticmethod
    def parse_query_response(api_response: Dict[str, Any]) -> QueryResponse:
        """Parse natural language query API response to QueryResponse."""
        try:
            # Parse concepts
            concepts = []
            for concept_data in api_response.get('concepts', []):
                concept = ConceptResult(
                    id=concept_data.get('id', ''),
                    name=concept_data.get('name', ''),
                    description=concept_data.get('labels', {}).get('standard', concept_data.get('name', '')),
                    type=concept_data.get('data_type', 'unknown'),
                    taxonomy=concept_data.get('taxonomy_source', 'unknown')
                )
                concepts.append(concept)
            
            # Parse relationships
            relationships = []
            for rel_data in api_response.get('relationships', []):
                relationship = RelationshipResult(
                    from_concept=rel_data.get('from_concept', ''),
                    to_concept=rel_data.get('to_concept', ''),
                    relationship_type=rel_data.get('relationship_type', 'unknown'),
                    role=rel_data.get('role'),
                    weight=rel_data.get('weight')
                )
                relationships.append(relationship)
            
            # Parse calculations
            calculations = []
            for calc_data in api_response.get('calculations', []):
                calculation = CalculationRule(
                    parent=calc_data.get('parent', ''),
                    children=calc_data.get('children', []),
                    weights=calc_data.get('weights', []),
                    role=calc_data.get('role')
                )
                calculations.append(calculation)
            
            return QueryResponse(
                answer=api_response.get('answer', 'No answer available'),
                concepts=concepts,
                relationships=relationships,
                calculations=calculations,
                explanation=api_response.get('explanation'),
                confidence=api_response.get('confidence', 0.0),
                sources=api_response.get('sources', [])
            )
            
        except Exception as e:
            logger.error(f"Error parsing query response: {e}")
            raise APIError(f"Failed to parse query response: {str(e)}")
    
    @staticmethod
    def format_error(error: Exception) -> MCPError:
        """Format exception as standardized MCP error."""
        if isinstance(error, ConceptNotFoundError):
            return MCPError(
                code="CONCEPT_NOT_FOUND",
                message=str(error),
                details=error.details,
                suggestion="Check the concept ID format and ensure it exists in the taxonomy"
            )
        elif isinstance(error, ValidationError):
            return MCPError(
                code="INVALID_REQUEST",
                message=str(error),
                details=error.details,
                suggestion="Check the request parameters and format"
            )
        elif isinstance(error, ServiceUnavailableError):
            return MCPError(
                code="SERVICE_UNAVAILABLE",
                message=str(error),
                details=error.details,
                suggestion="Check if the Taxonomy API service is running and accessible"
            )
        elif isinstance(error, APIError):
            return MCPError(
                code="API_ERROR",
                message=str(error),
                details=error.details,
                suggestion="Check the API documentation or contact support"
            )
        else:
            return MCPError(
                code="INTERNAL_ERROR",
                message=f"Unexpected error: {str(error)}",
                details={},
                suggestion="Contact support if this error persists"
            )