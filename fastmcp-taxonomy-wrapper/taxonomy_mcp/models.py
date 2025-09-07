"""Data models for MCP tool responses."""

from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class ConceptResult(BaseModel):
    """Simplified concept result for MCP responses."""
    
    id: str = Field(..., description="Concept identifier")
    name: str = Field(..., description="Concept name")
    description: str = Field(..., description="Concept description")
    type: str = Field(..., description="Data type")
    taxonomy: str = Field(..., description="Taxonomy source")
    score: Optional[float] = Field(None, description="Relevance score")


class RelationshipResult(BaseModel):
    """Relationship result for MCP responses."""
    
    from_concept: str = Field(..., description="Source concept")
    to_concept: str = Field(..., description="Target concept")
    relationship_type: str = Field(..., description="Type of relationship")
    role: Optional[str] = Field(None, description="Relationship role")
    weight: Optional[float] = Field(None, description="Relationship weight")


class CalculationRule(BaseModel):
    """Calculation rule for MCP responses."""
    
    parent: str = Field(..., description="Parent concept")
    children: List[str] = Field(..., description="Child concepts")
    weights: List[float] = Field(..., description="Calculation weights")
    role: Optional[str] = Field(None, description="Calculation role")


class ValidationResult(BaseModel):
    """Validation result for MCP responses."""
    
    is_valid: bool = Field(..., description="Whether validation passed")
    parent_concept: str = Field(..., description="Parent concept")
    child_concepts: List[str] = Field(..., description="Child concepts")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")
    summary: str = Field(..., description="Validation summary")


class ConceptDetails(BaseModel):
    """Detailed concept information for MCP responses."""
    
    concept: ConceptResult = Field(..., description="Main concept")
    related_concepts: List[ConceptResult] = Field(default_factory=list, description="Related concepts")
    hierarchy_info: Optional[Dict[str, Any]] = Field(None, description="Hierarchy information")
    calculation_info: List[CalculationRule] = Field(default_factory=list, description="Calculation rules")
    summary: str = Field(..., description="Human-readable summary")


class QueryResponse(BaseModel):
    """Natural language query response for MCP."""
    
    answer: str = Field(..., description="Direct answer to the query")
    concepts: List[ConceptResult] = Field(default_factory=list, description="Relevant concepts")
    relationships: List[RelationshipResult] = Field(default_factory=list, description="Relevant relationships")
    calculations: List[CalculationRule] = Field(default_factory=list, description="Relevant calculations")
    explanation: Optional[str] = Field(None, description="Detailed explanation")
    confidence: float = Field(0.0, ge=0.0, le=1.0, description="Confidence score")
    sources: List[str] = Field(default_factory=list, description="Source references")


class MCPError(BaseModel):
    """Standardized error response for MCP tools."""
    
    code: str = Field(..., description="Error code")
    message: str = Field(..., description="Error message")
    details: Dict[str, Any] = Field(default_factory=dict, description="Additional error details")
    suggestion: Optional[str] = Field(None, description="Suggested action")