"""Custom exceptions for taxonomy knowledge base."""


class TaxonomyKBError(Exception):
    """Base exception for taxonomy knowledge base errors."""
    pass


class ParseError(TaxonomyKBError):
    """Exception raised when parsing taxonomy files fails."""
    
    def __init__(self, message: str, file_path: str = None, line_number: int = None):
        self.file_path = file_path
        self.line_number = line_number
        super().__init__(message)


class ValidationError(TaxonomyKBError):
    """Exception raised when data validation fails."""
    pass


class ConceptNotFoundError(TaxonomyKBError):
    """Exception raised when a concept is not found."""
    
    def __init__(self, concept_id: str):
        self.concept_id = concept_id
        super().__init__(f"Concept not found: {concept_id}")


class RelationshipError(TaxonomyKBError):
    """Exception raised when relationship processing fails."""
    pass


class CircularReferenceError(RelationshipError):
    """Exception raised when circular references are detected."""
    
    def __init__(self, path: list):
        self.path = path
        super().__init__(f"Circular reference detected: {' -> '.join(path)}")


class StorageError(TaxonomyKBError):
    """Exception raised when storage operations fail."""
    pass


class QueryError(TaxonomyKBError):
    """Exception raised when query execution fails."""
    pass


class ConfigurationError(TaxonomyKBError):
    """Exception raised when configuration is invalid."""
    pass


class ExportError(TaxonomyKBError):
    """Exception raised when export operations fail."""
    pass