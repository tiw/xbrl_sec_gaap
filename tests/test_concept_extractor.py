"""Tests for concept extractor functionality."""

import pytest
from unittest.mock import Mock, patch

from taxonomy_kb.core.concept_extractor import ConceptExtractor
from taxonomy_kb.models.base import (
    Concept, SchemaDefinition, LinkbaseData, PeriodType, BalanceType, Reference
)
from taxonomy_kb.core.exceptions import ValidationError


class TestConceptExtractor:
    """Test cases for ConceptExtractor class."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.extractor = ConceptExtractor()
    
    def test_init(self):
        """Test extractor initialization."""
        assert self.extractor.concept_cache == {}
        assert self.extractor.label_cache == {}
        assert self.extractor.reference_cache == {}
        assert 'balance_sheet' in self.extractor.STATEMENT_CATEGORIES
        assert 'xbrli:monetaryItemType' in self.extractor.DATA_TYPE_MAPPINGS
    
    def test_extract_concepts(self):
        """Test concept extraction from schema."""
        schema = SchemaDefinition(
            target_namespace='http://fasb.org/us-gaap/2025',
            elements={
                'Assets': {
                    'name': 'Assets',
                    'type': 'xbrli:monetaryItemType',
                    'periodType': 'instant',
                    'balance': 'debit',
                    'abstract': False,
                    'nillable': True
                },
                'Revenues': {
                    'name': 'Revenues',
                    'type': 'xbrli:monetaryItemType',
                    'periodType': 'duration',
                    'balance': 'credit',
                    'abstract': False,
                    'nillable': True
                }
            },
            imports=[]
        )
        
        concepts = self.extractor.extract_concepts(schema)
        
        assert len(concepts) == 2
        assert all(isinstance(c, Concept) for c in concepts)
        
        # Check Assets concept
        assets_concept = next(c for c in concepts if c.name == 'Assets')
        assert assets_concept.period_type == PeriodType.INSTANT
        assert assets_concept.balance_type == BalanceType.DEBIT
        assert assets_concept.taxonomy_source == 'GAAP'
        assert assets_concept.data_type == 'monetary'
    
    def test_classify_concepts(self):
        """Test concept classification."""
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                balance_type=BalanceType.DEBIT,
                taxonomy_source='GAAP'
            ),
            Concept(
                id='gaap:Revenues',
                name='Revenues',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.DURATION,
                balance_type=BalanceType.CREDIT,
                taxonomy_source='GAAP'
            ),
            Concept(
                id='gaap:CashFlowFromOperatingActivities',
                name='CashFlowFromOperatingActivities',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.DURATION,
                taxonomy_source='GAAP'
            )
        ]
        
        classified = self.extractor.classify_concepts(concepts)
        
        assert 'balance_sheet' in classified
        assert 'income_statement' in classified
        assert 'cash_flow' in classified
        
        # Check that Assets is classified as balance sheet
        balance_sheet_concepts = [c.name for c in classified['balance_sheet']]
        assert 'Assets' in balance_sheet_concepts
        
        # Check that Revenues is classified as income statement
        income_concepts = [c.name for c in classified['income_statement']]
        assert 'Revenues' in income_concepts
    
    def test_validate_concepts(self):
        """Test concept validation."""
        valid_concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP'
        )
        
        invalid_concept = Concept(
            id='',  # Invalid: empty ID
            name='',  # Invalid: empty name
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP'
        )
        
        concepts = [valid_concept, invalid_concept]
        valid_concepts, errors = self.extractor.validate_concepts(concepts)
        
        assert len(valid_concepts) == 1
        assert len(errors) >= 1
        assert valid_concepts[0].id == 'gaap:Assets'
    
    def test_determine_taxonomy_source(self):
        """Test taxonomy source determination."""
        assert self.extractor._determine_taxonomy_source('http://fasb.org/us-gaap/2025') == 'GAAP'
        assert self.extractor._determine_taxonomy_source('http://fasb.org/srt/2025') == 'SRT'
        assert self.extractor._determine_taxonomy_source('http://xbrl.sec.gov/dei/2025') == 'DEI'
        assert self.extractor._determine_taxonomy_source('http://example.com/custom') == 'OTHER'
    
    def test_normalize_data_type(self):
        """Test data type normalization."""
        assert self.extractor._normalize_data_type('xbrli:monetaryItemType') == 'monetary'
        assert self.extractor._normalize_data_type('xbrli:sharesItemType') == 'shares'
        assert self.extractor._normalize_data_type('xbrli:stringItemType') == 'string'
        assert self.extractor._normalize_data_type('custom:customType') == 'custom:customType'
    
    def test_determine_concept_category(self):
        """Test concept category determination."""
        # Test asset concept
        asset_concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP'
        )
        assert self.extractor._determine_concept_category(asset_concept) == 'balance_sheet'
        
        # Test revenue concept
        revenue_concept = Concept(
            id='gaap:Revenues',
            name='Revenues',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.DURATION,
            balance_type=BalanceType.CREDIT,
            taxonomy_source='GAAP'
        )
        assert self.extractor._determine_concept_category(revenue_concept) == 'income_statement'
    
    def test_enrich_with_labels(self):
        """Test label enrichment."""
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP'
            )
        ]
        
        # Mock label data
        label_data = LinkbaseData(
            role_refs={},
            arcrole_refs={},
            links=[{
                'type': 'labelLink',
                'locators': [{'label': 'loc_Assets', 'href': 'us-gaap-2025.xsd#us-gaap_Assets'}],
                'resources': [{
                    'type': 'label',
                    'label': 'loc_Assets',
                    'role': 'http://www.xbrl.org/2003/role/label',
                    'text': 'Assets'
                }],
                'arcs': []
            }],
            link_type='label'
        )
        
        enriched = self.extractor.enrich_with_labels(concepts, label_data)
        
        assert len(enriched) == 1
        assert 'standard' in enriched[0].labels
        assert enriched[0].labels['standard'] == 'Assets'
    
    def test_extract_concept_id_from_href(self):
        """Test concept ID extraction from href."""
        assert self.extractor._extract_concept_id_from_href('us-gaap-2025.xsd#us-gaap_Assets') == 'us-gaap_Assets'
        assert self.extractor._extract_concept_id_from_href('#Assets') == 'Assets'
        assert self.extractor._extract_concept_id_from_href('file.xsd') == 'file'
    
    def test_normalize_label_role(self):
        """Test label role normalization."""
        assert self.extractor._normalize_label_role('http://www.xbrl.org/2003/role/label') == 'standard'
        assert self.extractor._normalize_label_role('http://www.xbrl.org/2003/role/terseLabel') == 'terse'
        assert self.extractor._normalize_label_role('http://fasb.org/us-gaap/role/label/negated') == 'negated'
        assert self.extractor._normalize_label_role('http://custom.com/role') == 'custom'


@pytest.fixture
def sample_concepts():
    """Sample concepts for testing."""
    return [
        Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            taxonomy_source='GAAP'
        ),
        Concept(
            id='gaap:Liabilities',
            name='Liabilities',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.CREDIT,
            taxonomy_source='GAAP'
        ),
        Concept(
            id='gaap:Revenues',
            name='Revenues',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.DURATION,
            balance_type=BalanceType.CREDIT,
            taxonomy_source='GAAP'
        )
    ]


def test_concept_extractor_integration(sample_concepts):
    """Integration test for concept extractor."""
    extractor = ConceptExtractor()
    
    # Test classification
    classified = extractor.classify_concepts(sample_concepts)
    assert len(classified) > 0
    
    # Test validation
    valid_concepts, errors = extractor.validate_concepts(sample_concepts)
    assert len(valid_concepts) == len(sample_concepts)
    assert len(errors) == 0