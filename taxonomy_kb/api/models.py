"""API data models for taxonomy knowledge base."""

from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field, validator
from enum import Enum
from datetime import datetime

from ..models.base import PeriodType, BalanceType, RelationshipType


class ConceptResponse(BaseModel):
    """API response model for concepts."""
    id: str
    name: str
    namespace: str
    data_type: str
    period_type: str
    balance_type: Optional[str] = None
    abstract: bool = False
    nillable: bool = True
    taxonomy_source: str
    substitution_group: Optional[str] = None
    type_name: Optional[str] = None
    labels: Dict[str, str] = Field(default_factory=dict)
    documentation: Optional[str] = None
    references: List[Dict[str, Any]] = Field(default_factory=list)
    
    class Config:
        schema_extra = {
            "example": {
                "id": "gaap:Assets",
                "name": "Assets",
                "namespace": "http://fasb.org/us-gaap/2025",
                "data_type": "monetary",
                "period_type": "instant",
                "balance_type": "debit",
                "abstract": False,
                "nillable": True,
                "taxonomy_source": "GAAP",
                "labels": {
                    "standard": "Assets",
                    "terse": "Assets"
                },
                "documentation": "Sum of the carrying amounts of all assets"
            }
        }


class RelationshipResponse(BaseModel):
    """API response model for relationships."""
    from_concept: str
    to_concept: str
    relationship_type: str
    role: str
    order: float = 1.0
    weight: Optional[float] = None
    preferred_label: Optional[str] = None
    use: str = "optional"
    priority: int = 0
    
    class Config:
        schema_extra = {
            "example": {
                "from_concept": "gaap:Assets",
                "to_concept": "gaap:CurrentAssets",
                "relationship_type": "parent-child",
                "role": "http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition",
                "order": 1.0,
                "weight": None,
                "use": "optional",
                "priority": 0
            }
        }


class CalculationRuleResponse(BaseModel):
    """API response model for calculation rules."""
    parent_concept: str
    child_concepts: List[str]
    weights: Dict[str, float]
    role: str
    
    class Config:
        schema_extra = {
            "example": {
                "parent_concept": "gaap:Assets",
                "child_concepts": ["gaap:CurrentAssets", "gaap:NoncurrentAssets"],
                "weights": {
                    "gaap:CurrentAssets": 1.0,
                    "gaap:NoncurrentAssets": 1.0
                },
                "role": "http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition"
            }
        }


class SearchResultResponse(BaseModel):
    """API response model for search results."""
    concept: ConceptResponse
    score: float
    matched_fields: List[str]
    matched_terms: List[str]
    snippet: str = ""
    
    class Config:
        schema_extra = {
            "example": {
                "concept": {
                    "id": "gaap:Assets",
                    "name": "Assets",
                    "namespace": "http://fasb.org/us-gaap/2025",
                    "data_type": "monetary",
                    "period_type": "instant",
                    "balance_type": "debit",
                    "abstract": False,
                    "taxonomy_source": "GAAP"
                },
                "score": 0.95,
                "matched_fields": ["name", "labels"],
                "matched_terms": ["assets"],
                "snippet": "Assets - Sum of the carrying amounts of all assets"
            }
        }


class SearchRequest(BaseModel):
    """API request model for search."""
    query: str = Field(..., description="Search query string")
    filters: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Search filters")
    limit: int = Field(20, ge=1, le=100, description="Maximum number of results")
    include_suggestions: bool = Field(True, description="Include search suggestions")
    
    class Config:
        schema_extra = {
            "example": {
                "query": "current assets",
                "filters": {
                    "taxonomy_source": "GAAP",
                    "data_type": "monetary"
                },
                "limit": 10,
                "include_suggestions": True
            }
        }


class SearchResponse(BaseModel):
    """API response model for search."""
    results: List[SearchResultResponse]
    total_results: int
    search_time_ms: float
    query_info: Dict[str, Any]
    suggestions: Optional[List[str]] = None
    related_queries: Optional[List[str]] = None
    
    class Config:
        schema_extra = {
            "example": {
                "results": [],
                "total_results": 5,
                "search_time_ms": 25.5,
                "query_info": {
                    "original_query": "current assets",
                    "query_type": "concept_search",
                    "intent": "find"
                },
                "suggestions": ["current liabilities", "noncurrent assets"],
                "related_queries": ["assets hierarchy", "assets calculation"]
            }
        }


class HierarchyNodeResponse(BaseModel):
    """API response model for hierarchy nodes."""
    concept_id: Optional[str] = None
    level: int
    order: float
    concept: Optional[ConceptResponse] = None
    children: List['HierarchyNodeResponse'] = Field(default_factory=list)
    
    class Config:
        schema_extra = {
            "example": {
                "concept_id": "gaap:Assets",
                "level": 0,
                "order": 1.0,
                "concept": {
                    "id": "gaap:Assets",
                    "name": "Assets",
                    "data_type": "monetary"
                },
                "children": []
            }
        }


# Enable forward references
HierarchyNodeResponse.model_rebuild()


class HierarchyResponse(BaseModel):
    """API response model for hierarchy."""
    concept_id: str
    hierarchies: List[Dict[str, Any]]
    
    class Config:
        schema_extra = {
            "example": {
                "concept_id": "gaap:Assets",
                "hierarchies": [
                    {
                        "role": "http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition",
                        "traversal": {
                            "concept_id": "gaap:Assets",
                            "level": 0,
                            "children": []
                        }
                    }
                ]
            }
        }


class ValidationResultResponse(BaseModel):
    """API response model for validation results."""
    is_valid: bool
    parent_concept: str
    child_concepts: List[str]
    expected_weights: Dict[str, float]
    actual_weights: Dict[str, float]
    errors: List[str]
    warnings: List[str]
    
    class Config:
        schema_extra = {
            "example": {
                "is_valid": True,
                "parent_concept": "gaap:Assets",
                "child_concepts": ["gaap:CurrentAssets", "gaap:NoncurrentAssets"],
                "expected_weights": {
                    "gaap:CurrentAssets": 1.0,
                    "gaap:NoncurrentAssets": 1.0
                },
                "actual_weights": {
                    "gaap:CurrentAssets": 1.0,
                    "gaap:NoncurrentAssets": 1.0
                },
                "errors": [],
                "warnings": []
            }
        }


class ConceptUsageResponse(BaseModel):
    """API response model for concept usage."""
    concept: ConceptResponse
    total_relationships: int
    relationship_counts: Dict[str, int]
    parent_relationships: int
    child_relationships: int
    parent_in_calculations: int
    child_in_calculations: int
    total_calculation_involvement: int
    
    class Config:
        schema_extra = {
            "example": {
                "concept": {
                    "id": "gaap:Assets",
                    "name": "Assets"
                },
                "total_relationships": 5,
                "relationship_counts": {
                    "parent-child": 3,
                    "summation-item": 2
                },
                "parent_relationships": 3,
                "child_relationships": 2,
                "parent_in_calculations": 1,
                "child_in_calculations": 2,
                "total_calculation_involvement": 3
            }
        }


class TaxonomyCoverageResponse(BaseModel):
    """API response model for taxonomy coverage analysis."""
    taxonomy_source: str
    concept_statistics: Dict[str, Any]
    data_type_distribution: Dict[str, int]
    period_type_distribution: Dict[str, int]
    balance_type_distribution: Dict[str, int]
    label_coverage: Dict[str, Any]
    relationship_statistics: Dict[str, Any]
    
    class Config:
        schema_extra = {
            "example": {
                "taxonomy_source": "GAAP",
                "concept_statistics": {
                    "total_concepts": 1000,
                    "abstract_concepts": 200,
                    "concrete_concepts": 800,
                    "abstract_percentage": 20.0
                },
                "data_type_distribution": {
                    "monetary": 600,
                    "string": 300,
                    "shares": 100
                },
                "period_type_distribution": {
                    "instant": 600,
                    "duration": 400
                },
                "balance_type_distribution": {
                    "debit": 400,
                    "credit": 300
                },
                "label_coverage": {
                    "concepts_with_labels": 950,
                    "label_coverage_percentage": 95.0
                },
                "relationship_statistics": {
                    "total_relationships": 2000
                }
            }
        }


class QueryRequest(BaseModel):
    """API request model for complex queries."""
    query: str = Field(..., description="Natural language query")
    use_cache: bool = Field(True, description="Use query cache")
    
    class Config:
        schema_extra = {
            "example": {
                "query": "show me the hierarchy of assets",
                "use_cache": True
            }
        }


class QueryResponse(BaseModel):
    """API response model for complex queries."""
    concepts: List[ConceptResponse]
    relationships: List[RelationshipResponse]
    calculation_rules: List[CalculationRuleResponse]
    metadata: Dict[str, Any]
    query_info: Dict[str, Any]
    execution_time_ms: float
    
    class Config:
        schema_extra = {
            "example": {
                "concepts": [],
                "relationships": [],
                "calculation_rules": [],
                "metadata": {
                    "target_concept": "gaap:Assets",
                    "hierarchy_depth": 3
                },
                "query_info": {
                    "original_query": "show me the hierarchy of assets",
                    "query_type": "hierarchy_query",
                    "intent": "show"
                },
                "execution_time_ms": 45.2
            }
        }


class ErrorResponse(BaseModel):
    """API response model for errors."""
    error: str
    detail: Optional[str] = None
    error_code: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)
    
    class Config:
        schema_extra = {
            "example": {
                "error": "Concept not found",
                "detail": "The concept 'gaap:NonexistentConcept' was not found in the knowledge base",
                "error_code": "CONCEPT_NOT_FOUND",
                "timestamp": "2025-01-31T12:00:00Z"
            }
        }


class HealthResponse(BaseModel):
    """API response model for health check."""
    status: str
    version: str
    uptime_seconds: float
    database_status: str
    cache_status: str
    statistics: Dict[str, Any]
    
    class Config:
        schema_extra = {
            "example": {
                "status": "healthy",
                "version": "0.1.0",
                "uptime_seconds": 3600.0,
                "database_status": "connected",
                "cache_status": "active",
                "statistics": {
                    "total_concepts": 1000,
                    "total_relationships": 2000,
                    "cache_hit_rate": 85.5
                }
            }
        }


class BatchRequest(BaseModel):
    """API request model for batch operations."""
    concept_ids: List[str] = Field(..., description="List of concept IDs")
    include_relationships: bool = Field(False, description="Include relationships")
    include_calculations: bool = Field(False, description="Include calculation rules")
    
    class Config:
        schema_extra = {
            "example": {
                "concept_ids": ["gaap:Assets", "gaap:Liabilities", "gaap:Equity"],
                "include_relationships": True,
                "include_calculations": True
            }
        }


class BatchResponse(BaseModel):
    """API response model for batch operations."""
    concepts: List[ConceptResponse]
    relationships: List[RelationshipResponse] = Field(default_factory=list)
    calculation_rules: List[CalculationRuleResponse] = Field(default_factory=list)
    processing_time_ms: float
    errors: Optional[List[str]] = Field(default_factory=list, description="Processing errors")
    
    class Config:
        schema_extra = {
            "example": {
                "concepts": [],
                "relationships": [],
                "calculation_rules": [],
                "processing_time_ms": 15.3,
                "errors": []
            }
        }


class SuggestionsResponse(BaseModel):
    """API response model for suggestions."""
    suggestions: List[str]
    
    class Config:
        schema_extra = {
            "example": {
                "suggestions": ["assets", "asset", "current assets", "noncurrent assets"]
            }
        }


class StatisticsResponse(BaseModel):
    """API response model for system statistics."""
    database_statistics: Dict[str, Any]
    cache_statistics: Dict[str, Any]
    search_statistics: Dict[str, Any]
    
    class Config:
        schema_extra = {
            "example": {
                "database_statistics": {
                    "total_concepts": 1000,
                    "total_relationships": 2000,
                    "concepts_by_taxonomy": {
                        "GAAP": 800,
                        "SRT": 200
                    }
                },
                "cache_statistics": {
                    "total_size": 500,
                    "hit_rate": 85.5,
                    "memory_usage_mb": 50.2
                },
                "search_statistics": {
                    "indexed": True,
                    "total_concepts": 1000,
                    "unique_terms": 5000
                }
            }
        }


# Validation request models
class ValidationRequest(BaseModel):
    """API request model for calculation validation."""
    parent_concept: str = Field(..., description="Parent concept ID")
    child_concepts: List[str] = Field(..., description="List of child concept IDs")
    
    class Config:
        schema_extra = {
            "example": {
                "parent_concept": "gaap:Assets",
                "child_concepts": ["gaap:CurrentAssets", "gaap:NoncurrentAssets"]
            }
        }


# Filter models
class ConceptFilters(BaseModel):
    """Filters for concept queries."""
    taxonomy_source: Optional[str] = None
    data_type: Optional[str] = None
    period_type: Optional[str] = None
    balance_type: Optional[str] = None
    abstract: Optional[bool] = None
    name_pattern: Optional[str] = None
    
    @validator('period_type')
    def validate_period_type(cls, v):
        if v is not None and v not in ['instant', 'duration']:
            raise ValueError('period_type must be "instant" or "duration"')
        return v
    
    @validator('balance_type')
    def validate_balance_type(cls, v):
        if v is not None and v not in ['debit', 'credit']:
            raise ValueError('balance_type must be "debit" or "credit"')
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "taxonomy_source": "GAAP",
                "data_type": "monetary",
                "period_type": "instant",
                "balance_type": "debit",
                "abstract": False,
                "name_pattern": "Asset%"
            }
        }

# Export-related models

class ExportFormatEnum(str, Enum):
    """Export format enumeration."""
    JSON = "json"
    XML = "xml"
    CSV = "csv"
    XLSX = "xlsx"


class ExportStatusEnum(str, Enum):
    """Export status enumeration."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ExportRequest(BaseModel):
    """API request model for data export."""
    format: ExportFormatEnum
    include_concepts: bool = True
    include_relationships: bool = True
    include_calculations: bool = True
    include_hierarchies: bool = False
    concept_filters: Optional[Dict[str, Any]] = None
    relationship_filters: Optional[Dict[str, Any]] = None
    taxonomy_sources: Optional[List[str]] = None
    compress: bool = False
    chunk_size: int = Field(default=1000, ge=100, le=10000)
    include_metadata: bool = True
    
    class Config:
        schema_extra = {
            "example": {
                "format": "json",
                "include_concepts": True,
                "include_relationships": True,
                "include_calculations": False,
                "taxonomy_sources": ["GAAP"],
                "compress": True,
                "concept_filters": {
                    "data_type": "monetary",
                    "abstract": False
                }
            }
        }


class ExportTaskResponse(BaseModel):
    """API response model for export tasks."""
    task_id: str
    status: ExportStatusEnum
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: float = Field(default=0.0, ge=0.0, le=100.0)
    total_items: int = 0
    processed_items: int = 0
    error_message: Optional[str] = None
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    checksum: Optional[str] = None
    
    class Config:
        schema_extra = {
            "example": {
                "task_id": "123e4567-e89b-12d3-a456-426614174000",
                "status": "completed",
                "created_at": "2025-01-01T10:00:00Z",
                "started_at": "2025-01-01T10:00:01Z",
                "completed_at": "2025-01-01T10:05:30Z",
                "progress": 100.0,
                "total_items": 5000,
                "processed_items": 5000,
                "file_path": "/exports/taxonomy_export_20250101_100000_123e4567.json.zip",
                "file_size": 2048576,
                "checksum": "a1b2c3d4e5f6..."
            }
        }


class ExportResultResponse(BaseModel):
    """API response model for export results."""
    task_id: str
    success: bool
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    checksum: Optional[str] = None
    total_items: int = 0
    processing_time_ms: float = 0
    error_message: Optional[str] = None
    
    class Config:
        schema_extra = {
            "example": {
                "task_id": "123e4567-e89b-12d3-a456-426614174000",
                "success": True,
                "file_path": "/exports/taxonomy_export_20250101_100000_123e4567.json.zip",
                "file_size": 2048576,
                "checksum": "a1b2c3d4e5f6...",
                "total_items": 5000,
                "processing_time_ms": 330000
            }
        }


class IntegrityValidationResponse(BaseModel):
    """API response model for export integrity validation."""
    valid: bool
    original_checksum: Optional[str] = None
    current_checksum: Optional[str] = None
    original_size: Optional[int] = None
    current_size: Optional[int] = None
    error: Optional[str] = None
    
    class Config:
        schema_extra = {
            "example": {
                "valid": True,
                "original_checksum": "a1b2c3d4e5f6...",
                "current_checksum": "a1b2c3d4e5f6...",
                "original_size": 2048576,
                "current_size": 2048576
            }
        }


class BulkExportRequest(BaseModel):
    """API request model for bulk export operations."""
    exports: List[ExportRequest]
    parallel_execution: bool = True
    max_concurrent_tasks: int = Field(default=3, ge=1, le=10)
    
    class Config:
        schema_extra = {
            "example": {
                "exports": [
                    {
                        "format": "json",
                        "taxonomy_sources": ["GAAP"],
                        "include_concepts": True,
                        "include_relationships": False
                    },
                    {
                        "format": "csv",
                        "taxonomy_sources": ["SRT"],
                        "include_concepts": True,
                        "include_relationships": True
                    }
                ],
                "parallel_execution": True,
                "max_concurrent_tasks": 2
            }
        }


class BulkExportResponse(BaseModel):
    """API response model for bulk export operations."""
    task_ids: List[str]
    total_tasks: int
    estimated_completion_time: Optional[datetime] = None
    
    class Config:
        schema_extra = {
            "example": {
                "task_ids": [
                    "123e4567-e89b-12d3-a456-426614174000",
                    "987f6543-e21c-43d2-b654-321987654321"
                ],
                "total_tasks": 2,
                "estimated_completion_time": "2025-01-01T10:15:00Z"
            }
        }


class DataTransformRequest(BaseModel):
    """API request model for data transformation."""
    source_format: ExportFormatEnum
    target_format: ExportFormatEnum
    source_file_path: str
    transformation_options: Optional[Dict[str, Any]] = None
    
    class Config:
        schema_extra = {
            "example": {
                "source_format": "json",
                "target_format": "csv",
                "source_file_path": "/exports/taxonomy_export_20250101_100000.json",
                "transformation_options": {
                    "flatten_hierarchies": True,
                    "include_all_labels": False
                }
            }
        }


class DataTransformResponse(BaseModel):
    """API response model for data transformation."""
    success: bool
    source_file: str
    target_file: Optional[str] = None
    transformation_time_ms: float = 0
    error_message: Optional[str] = None
    
    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "source_file": "/exports/taxonomy_export_20250101_100000.json",
                "target_file": "/exports/taxonomy_export_20250101_100000.csv",
                "transformation_time_ms": 1500
            }
        }