"""Query parser for natural language queries to taxonomy concepts."""

import re
from typing import Dict, List, Optional, Set, Tuple, Any
from dataclasses import dataclass
from enum import Enum

from ..models.base import PeriodType, BalanceType
from ..core.logging_config import LoggerMixin


class QueryType(Enum):
    """Types of queries supported."""
    CONCEPT_SEARCH = "concept_search"
    HIERARCHY_QUERY = "hierarchy_query"
    CALCULATION_QUERY = "calculation_query"
    RELATIONSHIP_QUERY = "relationship_query"
    FILTER_QUERY = "filter_query"


class QueryIntent(Enum):
    """Intent classification for queries."""
    FIND = "find"
    LIST = "list"
    SHOW = "show"
    CALCULATE = "calculate"
    COMPARE = "compare"
    EXPLAIN = "explain"
    DEFINE = "define"


@dataclass
class ParsedQuery:
    """Represents a parsed natural language query."""
    original_query: str
    query_type: QueryType
    intent: QueryIntent
    search_terms: List[str]
    filters: Dict[str, Any]
    modifiers: Dict[str, Any]
    confidence: float


class QueryParser(LoggerMixin):
    """Parses natural language queries into structured search parameters."""
    
    # Intent keywords mapping
    INTENT_KEYWORDS = {
        QueryIntent.FIND: ['find', 'search', 'locate', 'get', 'retrieve'],
        QueryIntent.LIST: ['list', 'show all', 'enumerate', 'display'],
        QueryIntent.SHOW: ['show', 'display', 'present', 'view'],
        QueryIntent.CALCULATE: ['calculate', 'compute', 'sum', 'total', 'add'],
        QueryIntent.COMPARE: ['compare', 'difference', 'versus', 'vs', 'against'],
        QueryIntent.EXPLAIN: ['explain', 'describe', 'what is', 'definition'],
        QueryIntent.DEFINE: ['define', 'meaning', 'definition of']
    }
    
    # Query type patterns
    QUERY_TYPE_PATTERNS = {
        QueryType.HIERARCHY_QUERY: [
            r'\b(children|child|parent|ancestor|descendant|hierarchy)\b',
            r'\b(under|above|below|within)\b',
            r'\b(structure|tree|organization)\b'
        ],
        QueryType.CALCULATION_QUERY: [
            r'\b(calculation|formula|sum|total|equals)\b',
            r'\b(components|parts|breakdown)\b',
            r'\b(how.*calculated|what.*includes)\b'
        ],
        QueryType.RELATIONSHIP_QUERY: [
            r'\b(related|relationship|connection|link)\b',
            r'\b(associated|connected|tied)\b'
        ]
    }
    
    # Filter keywords
    FILTER_KEYWORDS = {
        'taxonomy_source': {
            'gaap': ['gaap', 'us-gaap', 'us gaap'],
            'srt': ['srt', 'sec reporting'],
            'dei': ['dei', 'document entity information']
        },
        'period_type': {
            'instant': ['instant', 'point in time', 'balance sheet', 'position'],
            'duration': ['duration', 'period', 'flow', 'income statement', 'activity']
        },
        'balance_type': {
            'debit': ['debit', 'asset', 'expense'],
            'credit': ['credit', 'liability', 'equity', 'revenue', 'income']
        },
        'data_type': {
            'monetary': ['monetary', 'money', 'dollar', 'currency', 'amount'],
            'shares': ['shares', 'stock', 'equity'],
            'percent': ['percent', 'percentage', 'ratio'],
            'string': ['text', 'string', 'description'],
            'date': ['date', 'time', 'when'],
            'boolean': ['yes/no', 'true/false', 'boolean']
        },
        'abstract': {
            True: ['abstract', 'category', 'group', 'header'],
            False: ['concrete', 'specific', 'actual', 'reportable']
        }
    }
    
    # Modifier keywords
    MODIFIER_KEYWORDS = {
        'limit': r'\b(?:top|first|limit|maximum|max)\s+(\d+)\b',
        'sort': r'\b(?:sort|order)\s+by\s+(\w+)\b',
        'include_abstract': r'\b(?:include|with)\s+abstract\b',
        'exclude_abstract': r'\b(?:exclude|without)\s+abstract\b'
    }
    
    def __init__(self):
        """Initialize the query parser."""
        self.financial_terms = self._load_financial_terms()
    
    def parse_query(self, query: str) -> ParsedQuery:
        """Parse a natural language query into structured components."""
        self.logger.debug(f"Parsing query: '{query}'")
        
        # Normalize query
        normalized_query = self._normalize_query(query)
        
        # Determine query intent
        intent = self._classify_intent(normalized_query)
        
        # Determine query type
        query_type = self._classify_query_type(normalized_query)
        
        # Extract search terms
        search_terms = self._extract_search_terms(normalized_query)
        
        # Extract filters
        filters = self._extract_filters(normalized_query)
        
        # Extract modifiers
        modifiers = self._extract_modifiers(normalized_query)
        
        # Calculate confidence
        confidence = self._calculate_confidence(normalized_query, intent, query_type)
        
        parsed_query = ParsedQuery(
            original_query=query,
            query_type=query_type,
            intent=intent,
            search_terms=search_terms,
            filters=filters,
            modifiers=modifiers,
            confidence=confidence
        )
        
        self.logger.debug(f"Parsed query - Type: {query_type.value}, Intent: {intent.value}, Terms: {search_terms}")
        return parsed_query
    
    def suggest_corrections(self, query: str) -> List[str]:
        """Suggest corrections for potentially misspelled queries."""
        suggestions = []
        
        words = query.lower().split()
        
        for word in words:
            # Check against financial terms
            if word not in self.financial_terms:
                # Find similar terms using simple edit distance
                similar_terms = self._find_similar_terms(word, self.financial_terms)
                if similar_terms:
                    corrected_query = query.replace(word, similar_terms[0])
                    suggestions.append(corrected_query)
        
        return suggestions[:3]  # Return top 3 suggestions
    
    def expand_abbreviations(self, query: str) -> str:
        """Expand common financial abbreviations."""
        abbreviations = {
            'a/r': 'accounts receivable',
            'a/p': 'accounts payable',
            'p&l': 'profit and loss',
            'b/s': 'balance sheet',
            'cf': 'cash flow',
            'cogs': 'cost of goods sold',
            'ebitda': 'earnings before interest taxes depreciation amortization',
            'roi': 'return on investment',
            'roe': 'return on equity',
            'roa': 'return on assets',
            'eps': 'earnings per share',
            'pe': 'price earnings',
            'ltm': 'last twelve months',
            'ytd': 'year to date',
            'qoq': 'quarter over quarter',
            'yoy': 'year over year'
        }
        
        expanded_query = query.lower()
        for abbrev, expansion in abbreviations.items():
            expanded_query = re.sub(r'\b' + re.escape(abbrev) + r'\b', expansion, expanded_query)
        
        return expanded_query
    
    def extract_entity_mentions(self, query: str) -> List[Tuple[str, str]]:
        """Extract mentions of specific entities (companies, dates, amounts)."""
        entities = []
        
        # Extract company names (capitalized words)
        company_pattern = r'\b[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*\s+(?:Inc|Corp|Company|Ltd)\b'
        companies = re.findall(company_pattern, query)
        for company in companies:
            entities.append(('COMPANY', company))
        
        # Extract dates
        date_patterns = [
            r'\b\d{4}\b',  # Year
            r'\b\d{1,2}/\d{1,2}/\d{4}\b',  # MM/DD/YYYY
            r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b'
        ]
        
        for pattern in date_patterns:
            dates = re.findall(pattern, query, re.IGNORECASE)
            for date in dates:
                entities.append(('DATE', date))
        
        # Extract monetary amounts
        money_pattern = r'\$[\d,]+(?:\.\d{2})?'
        amounts = re.findall(money_pattern, query)
        for amount in amounts:
            entities.append(('AMOUNT', amount))
        
        return entities
    
    def _normalize_query(self, query: str) -> str:
        """Normalize the query string."""
        # Convert to lowercase
        normalized = query.lower().strip()
        
        # Expand abbreviations
        normalized = self.expand_abbreviations(normalized)
        
        # Remove extra whitespace
        normalized = re.sub(r'\s+', ' ', normalized)
        
        # Remove punctuation except for important ones
        normalized = re.sub(r'[^\w\s\-/]', ' ', normalized)
        
        return normalized
    
    def _classify_intent(self, query: str) -> QueryIntent:
        """Classify the intent of the query."""
        query_lower = query.lower()
        
        intent_scores = {}
        
        for intent, keywords in self.INTENT_KEYWORDS.items():
            score = 0
            for keyword in keywords:
                if keyword in query_lower:
                    score += 1
            intent_scores[intent] = score
        
        # Return intent with highest score, default to FIND
        if intent_scores:
            best_intent = max(intent_scores.items(), key=lambda x: x[1])
            if best_intent[1] > 0:
                return best_intent[0]
        
        return QueryIntent.FIND
    
    def _classify_query_type(self, query: str) -> QueryType:
        """Classify the type of query."""
        query_lower = query.lower()
        
        for query_type, patterns in self.QUERY_TYPE_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, query_lower):
                    return query_type
        
        return QueryType.CONCEPT_SEARCH
    
    def _extract_search_terms(self, query: str) -> List[str]:
        """Extract search terms from the query."""
        # Remove intent and modifier words
        cleaned_query = query
        
        # Remove intent keywords
        for intent_keywords in self.INTENT_KEYWORDS.values():
            for keyword in intent_keywords:
                cleaned_query = re.sub(r'\b' + re.escape(keyword) + r'\b', '', cleaned_query)
        
        # Remove filter keywords
        for filter_values in self.FILTER_KEYWORDS.values():
            for value_keywords in filter_values.values():
                if isinstance(value_keywords, list):
                    for keyword in value_keywords:
                        cleaned_query = re.sub(r'\b' + re.escape(keyword) + r'\b', '', cleaned_query)
        
        # Extract meaningful terms
        terms = []
        words = cleaned_query.split()
        
        for word in words:
            word = word.strip()
            if len(word) > 2 and word.isalpha():
                terms.append(word)
        
        return terms
    
    def _extract_filters(self, query: str) -> Dict[str, Any]:
        """Extract filter criteria from the query."""
        filters = {}
        query_lower = query.lower()
        
        for filter_name, filter_values in self.FILTER_KEYWORDS.items():
            for value, keywords in filter_values.items():
                if isinstance(keywords, list):
                    for keyword in keywords:
                        if keyword in query_lower:
                            if filter_name == 'period_type':
                                filters[filter_name] = value
                            elif filter_name == 'balance_type':
                                filters[filter_name] = value
                            elif filter_name == 'abstract':
                                filters[filter_name] = value
                            else:
                                filters[filter_name] = value
                            break
        
        return filters
    
    def _extract_modifiers(self, query: str) -> Dict[str, Any]:
        """Extract query modifiers."""
        modifiers = {}
        
        for modifier_name, pattern in self.MODIFIER_KEYWORDS.items():
            match = re.search(pattern, query, re.IGNORECASE)
            if match:
                if modifier_name == 'limit':
                    modifiers['limit'] = int(match.group(1))
                elif modifier_name == 'sort':
                    modifiers['sort_by'] = match.group(1)
                elif modifier_name in ['include_abstract', 'exclude_abstract']:
                    modifiers['abstract_filter'] = modifier_name
        
        return modifiers
    
    def _calculate_confidence(self, query: str, intent: QueryIntent, 
                            query_type: QueryType) -> float:
        """Calculate confidence score for the parsed query."""
        confidence = 0.5  # Base confidence
        
        # Boost confidence if we found clear intent keywords
        for keyword in self.INTENT_KEYWORDS[intent]:
            if keyword in query:
                confidence += 0.1
        
        # Boost confidence if we found query type patterns
        if query_type != QueryType.CONCEPT_SEARCH:
            for pattern in self.QUERY_TYPE_PATTERNS[query_type]:
                if re.search(pattern, query):
                    confidence += 0.1
        
        # Boost confidence if we found financial terms
        financial_term_count = sum(1 for term in self.financial_terms if term in query)
        confidence += min(financial_term_count * 0.05, 0.2)
        
        return min(confidence, 1.0)
    
    def _load_financial_terms(self) -> Set[str]:
        """Load common financial terms for validation."""
        terms = {
            # Basic financial terms
            'asset', 'assets', 'liability', 'liabilities', 'equity', 'revenue', 'income',
            'expense', 'expenses', 'cost', 'costs', 'profit', 'loss', 'cash', 'debt',
            
            # Balance sheet terms
            'current', 'noncurrent', 'receivable', 'receivables', 'payable', 'payables',
            'inventory', 'goodwill', 'intangible', 'depreciation', 'amortization',
            
            # Income statement terms
            'sales', 'gross', 'operating', 'net', 'earnings', 'ebitda', 'interest',
            'tax', 'taxes', 'dividend', 'dividends',
            
            # Cash flow terms
            'operating', 'investing', 'financing', 'activities', 'flow', 'flows',
            
            # Financial ratios and metrics
            'ratio', 'margin', 'return', 'yield', 'rate', 'percentage', 'basis',
            
            # Time periods
            'annual', 'quarterly', 'monthly', 'year', 'quarter', 'period',
            'current', 'prior', 'comparative',
            
            # Common modifiers
            'total', 'subtotal', 'gross', 'net', 'adjusted', 'normalized',
            'consolidated', 'combined', 'segment', 'geographic'
        }
        
        return terms
    
    def _find_similar_terms(self, word: str, term_set: Set[str], max_distance: int = 2) -> List[str]:
        """Find similar terms using simple edit distance."""
        similar = []
        
        for term in term_set:
            if abs(len(word) - len(term)) <= max_distance:
                distance = self._edit_distance(word, term)
                if distance <= max_distance:
                    similar.append(term)
        
        return similar[:5]  # Return top 5 similar terms
    
    def _edit_distance(self, s1: str, s2: str) -> int:
        """Calculate edit distance between two strings."""
        if len(s1) < len(s2):
            return self._edit_distance(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = list(range(len(s2) + 1))
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]