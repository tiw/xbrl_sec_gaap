"""Concept classifier for categorizing financial concepts."""

from typing import Dict, List, Set, Optional, Tuple
import re
from enum import Enum

from ..models.base import Concept, PeriodType, BalanceType
from ..core.logging_config import LoggerMixin


class ConceptCategory(Enum):
    """Financial concept categories."""
    ASSETS = "assets"
    LIABILITIES = "liabilities"
    EQUITY = "equity"
    REVENUES = "revenues"
    EXPENSES = "expenses"
    GAINS_LOSSES = "gains_losses"
    CASH_FLOWS = "cash_flows"
    DISCLOSURES = "disclosures"
    ABSTRACT = "abstract"
    DIMENSIONS = "dimensions"
    OTHER = "other"


class StatementType(Enum):
    """Financial statement types."""
    BALANCE_SHEET = "balance_sheet"
    INCOME_STATEMENT = "income_statement"
    CASH_FLOW_STATEMENT = "cash_flow_statement"
    EQUITY_STATEMENT = "equity_statement"
    COMPREHENSIVE_INCOME = "comprehensive_income"
    FOOTNOTES = "footnotes"
    OTHER = "other"


class ConceptClassifier(LoggerMixin):
    """Classifies financial concepts into categories and statement types."""
    
    # Classification rules based on concept names and patterns
    CLASSIFICATION_RULES = {
        ConceptCategory.ASSETS: {
            'keywords': [
                'asset', 'cash', 'receivable', 'inventory', 'investment', 'property',
                'equipment', 'intangible', 'goodwill', 'prepaid', 'deferred'
            ],
            'patterns': [
                r'.*asset.*', r'.*cash.*', r'.*receivable.*', r'.*inventory.*',
                r'.*investment.*', r'.*property.*', r'.*equipment.*', r'.*building.*'
            ],
            'balance_type': BalanceType.DEBIT,
            'period_type': PeriodType.INSTANT
        },
        ConceptCategory.LIABILITIES: {
            'keywords': [
                'liability', 'payable', 'debt', 'loan', 'obligation', 'accrued',
                'deferred', 'provision', 'reserve', 'bond'
            ],
            'patterns': [
                r'.*liability.*', r'.*payable.*', r'.*debt.*', r'.*loan.*',
                r'.*obligation.*', r'.*accrued.*', r'.*bond.*'
            ],
            'balance_type': BalanceType.CREDIT,
            'period_type': PeriodType.INSTANT
        },
        ConceptCategory.EQUITY: {
            'keywords': [
                'equity', 'stockholder', 'shareholder', 'capital', 'stock',
                'retained', 'earnings', 'dividend', 'comprehensive'
            ],
            'patterns': [
                r'.*equity.*', r'.*stockholder.*', r'.*shareholder.*', r'.*capital.*',
                r'.*stock.*', r'.*retained.*', r'.*dividend.*'
            ],
            'balance_type': BalanceType.CREDIT,
            'period_type': PeriodType.INSTANT
        },
        ConceptCategory.REVENUES: {
            'keywords': [
                'revenue', 'sales', 'income', 'fee', 'service', 'interest',
                'dividend', 'rental', 'royalty'
            ],
            'patterns': [
                r'.*revenue.*', r'.*sales.*', r'.*fee.*income.*', r'.*service.*income.*',
                r'.*interest.*income.*', r'.*dividend.*income.*'
            ],
            'balance_type': BalanceType.CREDIT,
            'period_type': PeriodType.DURATION
        },
        ConceptCategory.EXPENSES: {
            'keywords': [
                'expense', 'cost', 'depreciation', 'amortization', 'impairment',
                'loss', 'tax', 'interest', 'salary', 'wage'
            ],
            'patterns': [
                r'.*expense.*', r'.*cost.*', r'.*depreciation.*', r'.*amortization.*',
                r'.*impairment.*', r'.*tax.*expense.*', r'.*interest.*expense.*'
            ],
            'balance_type': BalanceType.DEBIT,
            'period_type': PeriodType.DURATION
        },
        ConceptCategory.GAINS_LOSSES: {
            'keywords': [
                'gain', 'loss', 'disposal', 'sale', 'impairment', 'writedown',
                'restructuring', 'extraordinary'
            ],
            'patterns': [
                r'.*gain.*', r'.*loss.*', r'.*disposal.*', r'.*sale.*',
                r'.*impairment.*', r'.*writedown.*', r'.*restructuring.*'
            ],
            'period_type': PeriodType.DURATION
        },
        ConceptCategory.CASH_FLOWS: {
            'keywords': [
                'cash', 'flow', 'operating', 'investing', 'financing',
                'payment', 'receipt', 'proceeds'
            ],
            'patterns': [
                r'.*cash.*flow.*', r'.*operating.*activit.*', r'.*investing.*activit.*',
                r'.*financing.*activit.*', r'.*payment.*', r'.*receipt.*'
            ],
            'period_type': PeriodType.DURATION
        }
    }
    
    # Statement type classification
    STATEMENT_RULES = {
        StatementType.BALANCE_SHEET: {
            'keywords': ['position', 'balance', 'sheet', 'asset', 'liability', 'equity'],
            'patterns': [r'.*position.*', r'.*balance.*sheet.*'],
            'period_type': PeriodType.INSTANT
        },
        StatementType.INCOME_STATEMENT: {
            'keywords': ['income', 'earnings', 'operations', 'revenue', 'expense'],
            'patterns': [r'.*income.*', r'.*earnings.*', r'.*operations.*'],
            'period_type': PeriodType.DURATION
        },
        StatementType.CASH_FLOW_STATEMENT: {
            'keywords': ['cash', 'flow', 'operating', 'investing', 'financing'],
            'patterns': [r'.*cash.*flow.*'],
            'period_type': PeriodType.DURATION
        },
        StatementType.EQUITY_STATEMENT: {
            'keywords': ['equity', 'stockholder', 'shareholder', 'capital'],
            'patterns': [r'.*equity.*', r'.*stockholder.*', r'.*shareholder.*'],
            'period_type': PeriodType.DURATION
        }
    }
    
    def __init__(self):
        """Initialize the concept classifier."""
        self.classification_cache: Dict[str, ConceptCategory] = {}
        self.statement_cache: Dict[str, StatementType] = {}
    
    def classify_concept(self, concept: Concept) -> ConceptCategory:
        """Classify a single concept into a category."""
        if concept.id in self.classification_cache:
            return self.classification_cache[concept.id]
        
        # Handle abstract concepts
        if concept.abstract:
            category = ConceptCategory.ABSTRACT
        else:
            category = self._determine_concept_category(concept)
        
        self.classification_cache[concept.id] = category
        return category
    
    def classify_concepts(self, concepts: List[Concept]) -> Dict[ConceptCategory, List[Concept]]:
        """Classify multiple concepts into categories."""
        self.logger.info(f"Classifying {len(concepts)} concepts")
        
        classified = {category: [] for category in ConceptCategory}
        
        for concept in concepts:
            category = self.classify_concept(concept)
            classified[category].append(concept)
        
        # Log classification results
        for category, concept_list in classified.items():
            if concept_list:
                self.logger.info(f"Category {category.value}: {len(concept_list)} concepts")
        
        return classified
    
    def determine_statement_type(self, concept: Concept) -> StatementType:
        """Determine which financial statement a concept belongs to."""
        if concept.id in self.statement_cache:
            return self.statement_cache[concept.id]
        
        statement_type = self._determine_statement_type(concept)
        self.statement_cache[concept.id] = statement_type
        return statement_type
    
    def group_by_statement(self, concepts: List[Concept]) -> Dict[StatementType, List[Concept]]:
        """Group concepts by financial statement type."""
        self.logger.info(f"Grouping {len(concepts)} concepts by statement type")
        
        grouped = {statement: [] for statement in StatementType}
        
        for concept in concepts:
            statement_type = self.determine_statement_type(concept)
            grouped[statement_type].append(concept)
        
        # Log grouping results
        for statement, concept_list in grouped.items():
            if concept_list:
                self.logger.info(f"Statement {statement.value}: {len(concept_list)} concepts")
        
        return grouped
    
    def get_related_concepts(self, concept: Concept, concepts: List[Concept], 
                           max_results: int = 10) -> List[Tuple[Concept, float]]:
        """Find concepts related to the given concept."""
        related = []
        concept_category = self.classify_concept(concept)
        
        for other_concept in concepts:
            if other_concept.id == concept.id:
                continue
            
            similarity_score = self._calculate_similarity(concept, other_concept, concept_category)
            if similarity_score > 0.1:  # Minimum similarity threshold
                related.append((other_concept, similarity_score))
        
        # Sort by similarity score and return top results
        related.sort(key=lambda x: x[1], reverse=True)
        return related[:max_results]
    
    def analyze_concept_distribution(self, concepts: List[Concept]) -> Dict[str, any]:
        """Analyze the distribution of concepts across categories and statements."""
        classified = self.classify_concepts(concepts)
        grouped = self.group_by_statement(concepts)
        
        analysis = {
            'total_concepts': len(concepts),
            'category_distribution': {
                category.value: len(concept_list) 
                for category, concept_list in classified.items()
                if concept_list
            },
            'statement_distribution': {
                statement.value: len(concept_list)
                for statement, concept_list in grouped.items()
                if concept_list
            },
            'abstract_concepts': len(classified[ConceptCategory.ABSTRACT]),
            'concrete_concepts': len(concepts) - len(classified[ConceptCategory.ABSTRACT]),
            'instant_concepts': len([c for c in concepts if c.period_type == PeriodType.INSTANT]),
            'duration_concepts': len([c for c in concepts if c.period_type == PeriodType.DURATION]),
            'debit_balance': len([c for c in concepts if c.balance_type == BalanceType.DEBIT]),
            'credit_balance': len([c for c in concepts if c.balance_type == BalanceType.CREDIT]),
            'no_balance': len([c for c in concepts if c.balance_type is None])
        }
        
        return analysis
    
    def _determine_concept_category(self, concept: Concept) -> ConceptCategory:
        """Determine the category of a concept based on classification rules."""
        concept_name_lower = concept.name.lower()
        
        # Check each category's rules
        for category, rules in self.CLASSIFICATION_RULES.items():
            score = 0
            
            # Check keywords
            for keyword in rules.get('keywords', []):
                if keyword in concept_name_lower:
                    score += 2
            
            # Check patterns
            for pattern in rules.get('patterns', []):
                if re.search(pattern, concept_name_lower, re.IGNORECASE):
                    score += 1
            
            # Check balance type match
            expected_balance = rules.get('balance_type')
            if expected_balance and concept.balance_type == expected_balance:
                score += 3
            
            # Check period type match
            expected_period = rules.get('period_type')
            if expected_period and concept.period_type == expected_period:
                score += 1
            
            # If score is high enough, classify as this category
            if score >= 3:
                return category
        
        # Special handling for dimensions
        if self._is_dimension_concept(concept):
            return ConceptCategory.DIMENSIONS
        
        return ConceptCategory.OTHER
    
    def _determine_statement_type(self, concept: Concept) -> StatementType:
        """Determine which financial statement a concept belongs to."""
        concept_name_lower = concept.name.lower()
        
        # Check each statement type's rules
        for statement, rules in self.STATEMENT_RULES.items():
            score = 0
            
            # Check keywords
            for keyword in rules.get('keywords', []):
                if keyword in concept_name_lower:
                    score += 1
            
            # Check patterns
            for pattern in rules.get('patterns', []):
                if re.search(pattern, concept_name_lower, re.IGNORECASE):
                    score += 2
            
            # Check period type match
            expected_period = rules.get('period_type')
            if expected_period and concept.period_type == expected_period:
                score += 1
            
            if score >= 2:
                return statement
        
        # Additional logic based on concept category
        category = self.classify_concept(concept)
        
        if category in [ConceptCategory.ASSETS, ConceptCategory.LIABILITIES, ConceptCategory.EQUITY]:
            return StatementType.BALANCE_SHEET
        elif category in [ConceptCategory.REVENUES, ConceptCategory.EXPENSES]:
            return StatementType.INCOME_STATEMENT
        elif category == ConceptCategory.CASH_FLOWS:
            return StatementType.CASH_FLOW_STATEMENT
        
        return StatementType.OTHER
    
    def _is_dimension_concept(self, concept: Concept) -> bool:
        """Check if a concept is a dimension concept."""
        dimension_indicators = [
            'axis', 'domain', 'member', 'dimension', 'table', 'hypercube'
        ]
        
        concept_name_lower = concept.name.lower()
        return any(indicator in concept_name_lower for indicator in dimension_indicators)
    
    def _calculate_similarity(self, concept1: Concept, concept2: Concept, 
                            concept1_category: ConceptCategory) -> float:
        """Calculate similarity score between two concepts."""
        score = 0.0
        
        # Same category bonus
        concept2_category = self.classify_concept(concept2)
        if concept1_category == concept2_category:
            score += 0.5
        
        # Same balance type bonus
        if concept1.balance_type and concept2.balance_type:
            if concept1.balance_type == concept2.balance_type:
                score += 0.2
        
        # Same period type bonus
        if concept1.period_type == concept2.period_type:
            score += 0.1
        
        # Name similarity (simple word overlap)
        words1 = set(re.findall(r'\w+', concept1.name.lower()))
        words2 = set(re.findall(r'\w+', concept2.name.lower()))
        
        if words1 and words2:
            overlap = len(words1.intersection(words2))
            union = len(words1.union(words2))
            score += (overlap / union) * 0.3
        
        return min(score, 1.0)  # Cap at 1.0