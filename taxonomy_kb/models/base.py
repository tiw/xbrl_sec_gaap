"""Base data models for taxonomy concepts and relationships."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum


class PeriodType(Enum):
    """XBRL period types."""
    INSTANT = "instant"
    DURATION = "duration"


class BalanceType(Enum):
    """XBRL balance types."""
    DEBIT = "debit"
    CREDIT = "credit"


class RelationshipType(Enum):
    """Types of relationships between concepts."""
    PARENT_CHILD = "parent-child"
    SUMMATION_ITEM = "summation-item"
    DIMENSION_DOMAIN = "dimension-domain"
    DIMENSION_MEMBER = "dimension-member"
    HYPERCUBE_DIMENSION = "hypercube-dimension"


@dataclass
class Reference:
    """Reference to authoritative literature."""
    name: str
    number: Optional[str] = None
    paragraph: Optional[str] = None
    subparagraph: Optional[str] = None
    clause: Optional[str] = None
    example: Optional[str] = None
    uri: Optional[str] = None


@dataclass
class Concept:
    """Represents a taxonomy concept (element)."""
    id: str
    name: str
    namespace: str
    data_type: str
    period_type: PeriodType
    balance_type: Optional[BalanceType] = None
    abstract: bool = False
    nillable: bool = True
    labels: Dict[str, str] = field(default_factory=dict)
    documentation: Optional[str] = None
    references: List[Reference] = field(default_factory=list)
    taxonomy_source: str = ""  # GAAP, SRT, etc.
    substitution_group: Optional[str] = None
    type_name: Optional[str] = None
    
    def __post_init__(self):
        """Validate and normalize concept data."""
        if isinstance(self.period_type, str):
            self.period_type = PeriodType(self.period_type)
        if isinstance(self.balance_type, str) and self.balance_type:
            self.balance_type = BalanceType(self.balance_type)


@dataclass
class Relationship:
    """Represents a relationship between two concepts."""
    from_concept: str
    to_concept: str
    relationship_type: RelationshipType
    role: str
    order: float = 1.0
    weight: Optional[float] = None
    preferred_label: Optional[str] = None
    use: str = "optional"
    priority: int = 0
    
    def __post_init__(self):
        """Validate and normalize relationship data."""
        if isinstance(self.relationship_type, str):
            self.relationship_type = RelationshipType(self.relationship_type)


@dataclass
class CalculationRule:
    """Represents a calculation relationship."""
    parent_concept: str
    child_concepts: List[str]
    weights: Dict[str, float]
    role: str
    
    def validate(self) -> bool:
        """Validate that all child concepts have weights."""
        return all(child in self.weights for child in self.child_concepts)


@dataclass
class HierarchyNode:
    """Represents a node in a concept hierarchy."""
    concept: Concept
    children: List['HierarchyNode'] = field(default_factory=list)
    parent: Optional['HierarchyNode'] = None
    level: int = 0
    order: float = 1.0
    
    def add_child(self, child: 'HierarchyNode') -> None:
        """Add a child node."""
        child.parent = self
        child.level = self.level + 1
        self.children.append(child)
        # Sort children by order
        self.children.sort(key=lambda x: x.order)
    
    def get_path(self) -> List[str]:
        """Get the path from root to this node."""
        path = []
        current = self
        while current:
            path.insert(0, current.concept.id)
            current = current.parent
        return path


@dataclass
class SchemaDefinition:
    """Represents a parsed XSD schema."""
    target_namespace: str
    elements: Dict[str, Any]
    imports: List[str]
    types: Dict[str, Any] = field(default_factory=dict)
    
    
@dataclass
class LinkbaseData:
    """Represents parsed linkbase data."""
    role_refs: Dict[str, str]
    arcrole_refs: Dict[str, str]
    links: List[Any]
    link_type: str  # presentation, calculation, definition, label