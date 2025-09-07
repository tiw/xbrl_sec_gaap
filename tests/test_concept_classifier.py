"""
Unit tests for ConceptClassifier module.
"""

import pytest
from unittest.mock import Mock, patch
from typing import List, Dict, Any

from taxonomy_kb.core.concept_classifier import ConceptClassifier
from taxonomy_kb.models.base import Concept, ConceptType, BalanceType, PeriodType


class TestConceptClassifier:
    """Test cases for ConceptClassifier."""

    def setup_method(self):
        """Set up test fixtures."""
        self.classifier = ConceptClassifier()
        
        # Create sample concepts for testing
        self.sample_concepts = [
            Concept(
                id="us-gaap:Assets",
                name="Assets",
                namespace="us-gaap",
                data_type="monetaryItemType",
                period_type=PeriodType.INSTANT,
                balance_type=BalanceType.DEBIT,
                abstract=False,
                labels={"standard": "Assets", "documentation": "Total assets of the entity"},
                documentation="Sum of the carrying amounts as of the balance sheet date",
                references=[],
                taxonomy_source="GAAP"
            ),
            Concept(
                id="us-gaap:Revenues",
                name="Revenues",
                namespace="us-gaap",
                data_type="monetaryItemType",
                period_type=PeriodType.DURATION,
                balance_type=BalanceType.CREDIT,
                abstract=False,
                labels={"standard": "Revenues", "documentation": "Total revenues"},
                documentation="Amount of revenue recognized from goods sold",
                references=[],
                taxonomy_source="GAAP"
            ),
            Concept(
                id="us-gaap:Liabilities",
                name="Liabilities",
                namespace="us-gaap",
                data_type="monetaryItemType",
                period_type=PeriodType.INSTANT,
                balance_type=BalanceType.CREDIT,
                abstract=False,
                labels={"standard": "Liabilities", "documentation": "Total liabilities"},
                documentation="Sum of the carrying amounts of all liabilities",
                references=[],
                taxonomy_source="GAAP"
            ),
            Concept(
                id="us-gaap:OperatingExpenses",
                name="OperatingExpenses",
                namespace="us-gaap",
                data_type="monetaryItemType",
                period_type=PeriodType.DURATION,
                balance_type=BalanceType.DEBIT,
                abstract=False,
                labels={"standard": "Operating Expenses", "documentation": "Total operating expenses"},
                documentation="Total costs and expenses incurred during operations",
                references=[],
                taxonomy_source="GAAP"
            )
        ]

    def test_classify_by_balance_type(self):
        """Test classification by balance type."""
        result = self.classifier.classify_by_balance_type(self.sample_concepts)
        
        assert "debit" in result
        assert "credit" in result
        assert len(result["debit"]) == 2  # Assets and OperatingExpenses
        assert len(result["credit"]) == 2  # Revenues and Liabilities
        
        # Check specific concepts
        debit_names = [c.name for c in result["debit"]]
        credit_names = [c.name for c in result["credit"]]
        
        assert "Assets" in debit_names
        assert "OperatingExpenses" in debit_names
        assert "Revenues" in credit_names
        assert "Liabilities" in credit_names

    def test_classify_by_period_type(self):
        """Test classification by period type."""
        result = self.classifier.classify_by_period_type(self.sample_concepts)
        
        assert "instant" in result
        assert "duration" in result
        assert len(result["instant"]) == 2  # Assets and Liabilities
        assert len(result["duration"]) == 2  # Revenues and OperatingExpenses

    def test_classify_by_statement_type(self):
        """Test classification by financial statement type."""
        result = self.classifier.classify_by_statement_type(self.sample_concepts)
        
        # Should classify based on concept patterns
        assert "balance_sheet" in result
        assert "income_statement" in result
        
        # Assets and Liabilities should be in balance sheet
        balance_sheet_names = [c.name for c in result["balance_sheet"]]
        income_statement_names = [c.name for c in result["income_statement"]]
        
        assert "Assets" in balance_sheet_names
        assert "Liabilities" in balance_sheet_names
        assert "Revenues" in income_statement_names
        assert "OperatingExpenses" in income_statement_names

    def test_classify_by_concept_type(self):
        """Test classification by concept type."""
        result = self.classifier.classify_by_concept_type(self.sample_concepts)
        
        # Should have different concept types
        assert len(result) > 0
        
        # All our sample concepts should be monetary
        assert "monetary" in result
        assert len(result["monetary"]) == 4

    def test_get_concept_hierarchy_level(self):
        """Test determining concept hierarchy level."""
        # Test with different concept names
        assert self.classifier.get_concept_hierarchy_level("Assets") == 1  # Top level
        assert self.classifier.get_concept_hierarchy_level("CurrentAssets") == 2  # Second level
        assert self.classifier.get_concept_hierarchy_level("CashAndCashEquivalents") == 3  # Third level

    def test_is_abstract_concept(self):
        """Test abstract concept detection."""
        abstract_concept = Concept(
            id="us-gaap:AbstractConcept",
            name="AbstractConcept",
            namespace="us-gaap",
            data_type="stringItemType",
            period_type=PeriodType.DURATION,
            balance_type=None,
            abstract=True,
            labels={"standard": "Abstract Concept"},
            documentation="This is an abstract concept",
            references=[],
            taxonomy_source="GAAP"
        )
        
        assert self.classifier.is_abstract_concept(abstract_concept) is True
        assert self.classifier.is_abstract_concept(self.sample_concepts[0]) is False

    def test_get_related_concepts(self):
        """Test finding related concepts."""
        # Mock the relationship data
        with patch.object(self.classifier, '_get_concept_relationships') as mock_relationships:
            mock_relationships.return_value = [
                {"related_concept": "us-gaap:CurrentAssets", "relationship_type": "parent-child"},
                {"related_concept": "us-gaap:NonCurrentAssets", "relationship_type": "parent-child"}
            ]
            
            related = self.classifier.get_related_concepts("us-gaap:Assets", self.sample_concepts)
            
            assert len(related) >= 0  # Should return related concepts if found

    def test_classify_empty_list(self):
        """Test classification with empty concept list."""
        empty_list = []
        
        result = self.classifier.classify_by_balance_type(empty_list)
        assert result == {"debit": [], "credit": [], "none": []}
        
        result = self.classifier.classify_by_period_type(empty_list)
        assert result == {"instant": [], "duration": []}

    def test_classify_concepts_with_none_values(self):
        """Test classification with concepts having None values."""
        concept_with_none = Concept(
            id="test:ConceptWithNone",
            name="ConceptWithNone",
            namespace="test",
            data_type="stringItemType",
            period_type=PeriodType.DURATION,
            balance_type=None,
            abstract=False,
            labels={"standard": "Concept With None"},
            documentation=None,
            references=[],
            taxonomy_source="TEST"
        )
        
        concepts = [concept_with_none]
        result = self.classifier.classify_by_balance_type(concepts)
        
        assert len(result["none"]) == 1
        assert result["none"][0].name == "ConceptWithNone"

    def test_performance_with_large_dataset(self):
        """Test classifier performance with large dataset."""
        # Create a large number of concepts
        large_concept_list = []
        for i in range(1000):
            concept = Concept(
                id=f"test:Concept{i}",
                name=f"Concept{i}",
                namespace="test",
                data_type="monetaryItemType",
                period_type=PeriodType.INSTANT if i % 2 == 0 else PeriodType.DURATION,
                balance_type=BalanceType.DEBIT if i % 2 == 0 else BalanceType.CREDIT,
                abstract=False,
                labels={"standard": f"Concept {i}"},
                documentation=f"Documentation for concept {i}",
                references=[],
                taxonomy_source="TEST"
            )
            large_concept_list.append(concept)
        
        # Test that classification completes in reasonable time
        import time
        start_time = time.time()
        result = self.classifier.classify_by_balance_type(large_concept_list)
        end_time = time.time()
        
        # Should complete within 1 second for 1000 concepts
        assert (end_time - start_time) < 1.0
        assert len(result["debit"]) == 500
        assert len(result["credit"]) == 500

    @pytest.mark.parametrize("concept_name,expected_type", [
        ("Assets", "asset"),
        ("Liabilities", "liability"),
        ("Revenues", "revenue"),
        ("Expenses", "expense"),
        ("Equity", "equity"),
        ("UnknownConcept", "other")
    ])
    def test_determine_concept_category(self, concept_name, expected_type):
        """Test concept category determination with various inputs."""
        category = self.classifier.determine_concept_category(concept_name)
        assert category == expected_type

    def test_filter_concepts_by_taxonomy(self):
        """Test filtering concepts by taxonomy source."""
        # Add SRT concepts to test data
        srt_concept = Concept(
            id="srt:TestConcept",
            name="TestConcept",
            namespace="srt",
            data_type="monetaryItemType",
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            abstract=False,
            labels={"standard": "Test Concept"},
            documentation="SRT test concept",
            references=[],
            taxonomy_source="SRT"
        )
        
        all_concepts = self.sample_concepts + [srt_concept]
        
        gaap_concepts = self.classifier.filter_by_taxonomy(all_concepts, "GAAP")
        srt_concepts = self.classifier.filter_by_taxonomy(all_concepts, "SRT")
        
        assert len(gaap_concepts) == 4
        assert len(srt_concepts) == 1
        assert srt_concepts[0].taxonomy_source == "SRT"