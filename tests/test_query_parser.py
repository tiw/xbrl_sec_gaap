"""Tests for query parser functionality."""

import pytest

from taxonomy_kb.core.query_parser import QueryParser, ParsedQuery, QueryType, QueryIntent


class TestQueryParser:
    """Test cases for QueryParser class."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.parser = QueryParser()
    
    def test_init(self):
        """Test parser initialization."""
        assert len(self.parser.INTENT_KEYWORDS) > 0
        assert len(self.parser.QUERY_TYPE_PATTERNS) > 0
        assert len(self.parser.FILTER_KEYWORDS) > 0
        assert len(self.parser.financial_terms) > 0
    
    def test_normalize_query(self):
        """Test query normalization."""
        # Test basic normalization
        normalized = self.parser._normalize_query("  Find ASSETS  ")
        assert normalized == "find assets"
        
        # Test punctuation removal
        normalized = self.parser._normalize_query("What are assets?")
        assert "?" not in normalized
        
        # Test abbreviation expansion
        normalized = self.parser._normalize_query("Show me A/R")
        assert "accounts receivable" in normalized
    
    def test_classify_intent(self):
        """Test intent classification."""
        # Test FIND intent
        intent = self.parser._classify_intent("find assets")
        assert intent == QueryIntent.FIND
        
        # Test LIST intent
        intent = self.parser._classify_intent("list all revenues")
        assert intent == QueryIntent.LIST
        
        # Test SHOW intent
        intent = self.parser._classify_intent("show me the balance sheet")
        assert intent == QueryIntent.SHOW
        
        # Test EXPLAIN intent
        intent = self.parser._classify_intent("explain what assets are")
        assert intent == QueryIntent.EXPLAIN
        
        # Test default intent
        intent = self.parser._classify_intent("random text")
        assert intent == QueryIntent.FIND
    
    def test_classify_query_type(self):
        """Test query type classification."""
        # Test hierarchy query
        query_type = self.parser._classify_query_type("show children of assets")
        assert query_type == QueryType.HIERARCHY_QUERY
        
        # Test calculation query
        query_type = self.parser._classify_query_type("what is the calculation for total assets")
        assert query_type == QueryType.CALCULATION_QUERY
        
        # Test relationship query
        query_type = self.parser._classify_query_type("what is related to revenue")
        assert query_type == QueryType.RELATIONSHIP_QUERY
        
        # Test default query type
        query_type = self.parser._classify_query_type("find assets")
        assert query_type == QueryType.CONCEPT_SEARCH
    
    def test_extract_search_terms(self):
        """Test search term extraction."""
        # Test basic term extraction
        terms = self.parser._extract_search_terms("find current assets")
        assert 'current' in terms
        assert 'assets' in terms
        assert 'find' not in terms  # Intent word should be removed
        
        # Test with filters
        terms = self.parser._extract_search_terms("find gaap monetary assets")
        assert 'assets' in terms
        # 'gaap' and 'monetary' might be filtered out as filter keywords
    
    def test_extract_filters(self):
        """Test filter extraction."""
        # Test taxonomy filter
        filters = self.parser._extract_filters("find gaap concepts")
        assert filters.get('taxonomy_source') == 'gaap'
        
        # Test period type filter
        filters = self.parser._extract_filters("show instant concepts")
        assert filters.get('period_type') == 'instant'
        
        # Test balance type filter
        filters = self.parser._extract_filters("find debit balance items")
        assert filters.get('balance_type') == 'debit'
        
        # Test data type filter
        filters = self.parser._extract_filters("show monetary concepts")
        assert filters.get('data_type') == 'monetary'
        
        # Test abstract filter
        filters = self.parser._extract_filters("find abstract concepts")
        assert filters.get('abstract') == True
    
    def test_extract_modifiers(self):
        """Test modifier extraction."""
        # Test limit modifier
        modifiers = self.parser._extract_modifiers("find top 10 assets")
        assert modifiers.get('limit') == 10
        
        # Test sort modifier
        modifiers = self.parser._extract_modifiers("list concepts sort by name")
        assert modifiers.get('sort_by') == 'name'
        
        # Test abstract inclusion/exclusion
        modifiers = self.parser._extract_modifiers("find concepts exclude abstract")
        assert modifiers.get('abstract_filter') == 'exclude_abstract'
        
        modifiers = self.parser._extract_modifiers("show all include abstract")
        assert modifiers.get('abstract_filter') == 'include_abstract'
    
    def test_parse_query_comprehensive(self):
        """Test comprehensive query parsing."""
        query = "find top 5 gaap monetary assets exclude abstract"
        
        parsed = self.parser.parse_query(query)
        
        assert isinstance(parsed, ParsedQuery)
        assert parsed.original_query == query
        assert parsed.intent == QueryIntent.FIND
        assert parsed.query_type == QueryType.CONCEPT_SEARCH
        assert 'assets' in parsed.search_terms
        assert parsed.filters.get('taxonomy_source') == 'gaap'
        assert parsed.filters.get('data_type') == 'monetary'
        assert parsed.modifiers.get('limit') == 5
        assert parsed.modifiers.get('abstract_filter') == 'exclude_abstract'
        assert 0 <= parsed.confidence <= 1
    
    def test_expand_abbreviations(self):
        """Test abbreviation expansion."""
        # Test common financial abbreviations
        expanded = self.parser.expand_abbreviations("Show A/R and A/P")
        assert "accounts receivable" in expanded
        assert "accounts payable" in expanded
        
        expanded = self.parser.expand_abbreviations("What is COGS?")
        assert "cost of goods sold" in expanded
        
        expanded = self.parser.expand_abbreviations("Calculate ROI")
        assert "return on investment" in expanded
    
    def test_extract_entity_mentions(self):
        """Test entity mention extraction."""
        query = "Find Apple Inc revenue for 2023 worth $100,000"
        
        entities = self.parser.extract_entity_mentions(query)
        
        # Should find company, date, and amount
        entity_types = [entity[0] for entity in entities]
        assert 'COMPANY' in entity_types
        assert 'DATE' in entity_types
        assert 'AMOUNT' in entity_types
        
        # Check specific values
        company_entities = [entity[1] for entity in entities if entity[0] == 'COMPANY']
        assert any('Apple Inc' in company for company in company_entities)
        
        date_entities = [entity[1] for entity in entities if entity[0] == 'DATE']
        assert any('2023' in date for date in date_entities)
        
        amount_entities = [entity[1] for entity in entities if entity[0] == 'AMOUNT']
        assert any('$100,000' in amount for amount in amount_entities)
    
    def test_suggest_corrections(self):
        """Test spelling correction suggestions."""
        # Test with misspelled financial term
        suggestions = self.parser.suggest_corrections("find assetts")
        
        assert isinstance(suggestions, list)
        # Should suggest corrections if misspellings are detected
    
    def test_calculate_confidence(self):
        """Test confidence calculation."""
        # High confidence query with clear intent and financial terms
        confidence = self.parser._calculate_confidence(
            "find gaap assets", 
            QueryIntent.FIND, 
            QueryType.CONCEPT_SEARCH
        )
        assert confidence > 0.5
        
        # Lower confidence for unclear query
        confidence = self.parser._calculate_confidence(
            "random text", 
            QueryIntent.FIND, 
            QueryType.CONCEPT_SEARCH
        )
        assert confidence <= 0.6
    
    def test_edit_distance(self):
        """Test edit distance calculation."""
        # Test identical strings
        distance = self.parser._edit_distance("assets", "assets")
        assert distance == 0
        
        # Test single character difference
        distance = self.parser._edit_distance("assets", "assetz")
        assert distance == 1
        
        # Test multiple differences
        distance = self.parser._edit_distance("assets", "liabilities")
        assert distance > 5
    
    def test_find_similar_terms(self):
        """Test finding similar terms."""
        terms = {'assets', 'liabilities', 'equity', 'revenue'}
        
        # Test finding similar terms
        similar = self.parser._find_similar_terms('asset', terms)
        assert 'assets' in similar
        
        # Test with no similar terms
        similar = self.parser._find_similar_terms('xyz', terms)
        assert len(similar) == 0


def test_query_parser_integration():
    """Integration test for query parser."""
    parser = QueryParser()
    
    # Test various query types
    test_queries = [
        "find current assets",
        "show children of assets",
        "what is the calculation for total revenue",
        "list all gaap concepts",
        "find top 10 monetary items exclude abstract",
        "explain what goodwill means",
        "compare assets and liabilities"
    ]
    
    for query in test_queries:
        parsed = parser.parse_query(query)
        
        assert isinstance(parsed, ParsedQuery)
        assert parsed.original_query == query
        assert isinstance(parsed.intent, QueryIntent)
        assert isinstance(parsed.query_type, QueryType)
        assert isinstance(parsed.search_terms, list)
        assert isinstance(parsed.filters, dict)
        assert isinstance(parsed.modifiers, dict)
        assert 0 <= parsed.confidence <= 1


def test_complex_queries():
    """Test parsing of complex queries."""
    parser = QueryParser()
    
    # Complex query with multiple components
    query = "find top 15 gaap instant monetary debit balance concepts related to current assets exclude abstract sort by name"
    
    parsed = parser.parse_query(query)
    
    # Check that all components are parsed correctly
    assert parsed.intent == QueryIntent.FIND
    assert 'assets' in parsed.search_terms or 'current' in parsed.search_terms
    assert parsed.filters.get('taxonomy_source') == 'gaap'
    assert parsed.filters.get('period_type') == 'instant'
    assert parsed.filters.get('data_type') == 'monetary'
    assert parsed.filters.get('balance_type') == 'debit'
    assert parsed.modifiers.get('limit') == 15
    assert parsed.modifiers.get('abstract_filter') == 'exclude_abstract'
    assert parsed.modifiers.get('sort_by') == 'name'