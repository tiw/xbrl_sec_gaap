"""Tests for label processor functionality."""

import pytest
from unittest.mock import Mock

from taxonomy_kb.core.label_processor import LabelProcessor
from taxonomy_kb.models.base import Concept, LinkbaseData, PeriodType, BalanceType


class TestLabelProcessor:
    """Test cases for LabelProcessor class."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.processor = LabelProcessor()
    
    def test_init(self):
        """Test processor initialization."""
        assert self.processor.label_cache == {}
        assert len(self.processor.role_mappings) > 0
        assert 'http://www.xbrl.org/2003/role/label' in self.processor.role_mappings
    
    def test_normalize_role(self):
        """Test role URI normalization."""
        assert self.processor._normalize_role('http://www.xbrl.org/2003/role/label') == 'standard'
        assert self.processor._normalize_role('http://www.xbrl.org/2003/role/terseLabel') == 'terse'
        assert self.processor._normalize_role('http://fasb.org/us-gaap/role/label/negated') == 'negated'
        assert self.processor._normalize_role('http://custom.com/role') == 'custom'
    
    def test_extract_concept_id_from_href(self):
        """Test concept ID extraction from href."""
        assert self.processor._extract_concept_id_from_href('us-gaap-2025.xsd#us-gaap_Assets') == 'us-gaap_Assets'
        assert self.processor._extract_concept_id_from_href('#Assets') == 'Assets'
        assert self.processor._extract_concept_id_from_href('file.xsd') == 'file'
        assert self.processor._extract_concept_id_from_href('path/to/file.xsd') == 'file'
    
    def test_process_label_linkbase(self):
        """Test label linkbase processing."""
        linkbase_data = LinkbaseData(
            role_refs={},
            arcrole_refs={},
            links=[{
                'type': 'labelLink',
                'locators': [
                    {'label': 'loc_Assets', 'href': 'us-gaap-2025.xsd#us-gaap_Assets'},
                    {'label': 'loc_Revenues', 'href': 'us-gaap-2025.xsd#us-gaap_Revenues'}
                ],
                'resources': [
                    {
                        'type': 'label',
                        'label': 'loc_Assets',
                        'role': 'http://www.xbrl.org/2003/role/label',
                        'text': 'Assets'
                    },
                    {
                        'type': 'label',
                        'label': 'loc_Assets',
                        'role': 'http://www.xbrl.org/2003/role/terseLabel',
                        'text': 'Assets'
                    },
                    {
                        'type': 'label',
                        'label': 'loc_Revenues',
                        'role': 'http://www.xbrl.org/2003/role/label',
                        'text': 'Revenues'
                    }
                ],
                'arcs': []
            }],
            link_type='label'
        )
        
        concept_labels = self.processor.process_label_linkbase(linkbase_data)
        
        assert 'us-gaap_Assets' in concept_labels
        assert 'us-gaap_Revenues' in concept_labels
        
        assets_labels = concept_labels['us-gaap_Assets']
        assert 'standard' in assets_labels
        assert 'terse' in assets_labels
        assert assets_labels['standard'] == 'Assets'
        assert assets_labels['terse'] == 'Assets'
        
        revenues_labels = concept_labels['us-gaap_Revenues']
        assert 'standard' in revenues_labels
        assert revenues_labels['standard'] == 'Revenues'
    
    def test_apply_labels_to_concepts(self):
        """Test applying labels to concepts."""
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP'
            ),
            Concept(
                id='gaap:Revenues',
                name='Revenues',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.DURATION,
                taxonomy_source='GAAP'
            )
        ]
        
        label_mapping = {
            'Assets': {
                'standard': 'Assets',
                'terse': 'Assets',
                'documentation': 'Sum of the carrying amounts as of the balance sheet date of all assets.'
            },
            'Revenues': {
                'standard': 'Revenues',
                'terse': 'Revenue'
            }
        }
        
        updated_concepts = self.processor.apply_labels_to_concepts(concepts, label_mapping)
        
        assert len(updated_concepts) == 2
        
        # Check Assets concept
        assets_concept = next(c for c in updated_concepts if c.name == 'Assets')
        assert 'standard' in assets_concept.labels
        assert 'documentation' in assets_concept.labels
        assert assets_concept.labels['standard'] == 'Assets'
        
        # Check Revenues concept
        revenues_concept = next(c for c in updated_concepts if c.name == 'Revenues')
        assert 'standard' in revenues_concept.labels
        assert 'terse' in revenues_concept.labels
        assert revenues_concept.labels['terse'] == 'Revenue'
    
    def test_get_preferred_label(self):
        """Test preferred label selection."""
        concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP',
            labels={
                'standard': 'Assets',
                'terse': 'Assets',
                'verbose': 'Total Assets',
                'total': 'Assets, Total'
            }
        )
        
        # Test different contexts
        assert self.processor.get_preferred_label(concept, 'standard') == 'Assets'
        assert self.processor.get_preferred_label(concept, 'short') == 'Assets'  # terse preferred
        assert self.processor.get_preferred_label(concept, 'detailed') == 'Total Assets'  # verbose preferred
        assert self.processor.get_preferred_label(concept, 'total') == 'Assets, Total'
        
        # Test fallback to concept name
        concept_no_labels = Concept(
            id='gaap:Test',
            name='TestConcept',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='string',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP'
        )
        assert self.processor.get_preferred_label(concept_no_labels) == 'TestConcept'
    
    def test_validate_labels(self):
        """Test label validation."""
        concepts = [
            # Valid concept with labels
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': 'Assets', 'terse': 'Assets'}
            ),
            # Concept without labels
            Concept(
                id='gaap:NoLabels',
                name='NoLabels',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='string',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP'
            ),
            # Concept with empty label
            Concept(
                id='gaap:EmptyLabel',
                name='EmptyLabel',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='string',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': ''}
            )
        ]
        
        warnings, errors = self.processor.validate_labels(concepts)
        
        assert len(warnings) >= 1  # Should warn about missing labels
        assert len(errors) >= 1    # Should error on empty label
        
        # Check specific warnings/errors
        warning_messages = ' '.join(warnings)
        error_messages = ' '.join(errors)
        
        assert 'NoLabels' in warning_messages
        assert 'EmptyLabel' in error_messages
    
    def test_get_label_statistics(self):
        """Test label statistics generation."""
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': 'Assets', 'documentation': 'Assets documentation'}
            ),
            Concept(
                id='gaap:Revenues',
                name='Revenues',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.DURATION,
                taxonomy_source='GAAP',
                labels={'standard': 'Revenues'}
            ),
            Concept(
                id='gaap:NoLabels',
                name='NoLabels',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='string',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP'
            )
        ]
        
        stats = self.processor.get_label_statistics(concepts)
        
        assert stats['total_concepts'] == 3
        assert stats['concepts_with_labels'] == 2
        assert stats['concepts_with_standard_labels'] == 2
        assert stats['concepts_with_documentation'] == 1
        assert stats['total_labels'] == 3
        assert 'standard' in stats['label_roles']
        assert 'documentation' in stats['label_roles']
    
    def test_export_labels_json(self):
        """Test JSON export of labels."""
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': 'Assets', 'terse': 'Assets'}
            )
        ]
        
        json_output = self.processor.export_labels(concepts, 'json')
        
        assert isinstance(json_output, str)
        assert 'gaap:Assets' in json_output
        assert 'Assets' in json_output
        assert 'standard' in json_output
        
        # Verify it's valid JSON
        import json
        data = json.loads(json_output)
        assert 'gaap:Assets' in data
        assert data['gaap:Assets']['name'] == 'Assets'
    
    def test_export_labels_csv(self):
        """Test CSV export of labels."""
        concepts = [
            Concept(
                id='gaap:Assets',
                name='Assets',
                namespace='http://fasb.org/us-gaap/2025',
                data_type='monetary',
                period_type=PeriodType.INSTANT,
                taxonomy_source='GAAP',
                labels={'standard': 'Assets', 'terse': 'Assets'}
            )
        ]
        
        csv_output = self.processor.export_labels(concepts, 'csv')
        
        assert isinstance(csv_output, str)
        lines = csv_output.strip().split('\n')
        assert len(lines) >= 3  # Header + 2 data rows
        assert 'concept_id' in lines[0]  # Header
        assert 'gaap:Assets' in csv_output
    
    def test_get_concept_key(self):
        """Test concept key extraction."""
        concept = Concept(
            id='http://fasb.org/us-gaap/2025#Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP'
        )
        
        key = self.processor._get_concept_key(concept)
        assert key == 'Assets'
    
    def test_try_alternative_matching(self):
        """Test alternative concept matching strategies."""
        concept = Concept(
            id='gaap:Assets',
            name='Assets',
            namespace='http://fasb.org/us-gaap/2025',
            data_type='monetary',
            period_type=PeriodType.INSTANT,
            taxonomy_source='GAAP'
        )
        
        label_mapping = {
            'us-gaap_Assets': {'standard': 'Assets'},
            'ASSETS': {'standard': 'Assets (uppercase)'},
            'TotalAssets': {'standard': 'Total Assets'}
        }
        
        # Test case-insensitive matching
        result = self.processor._try_alternative_matching(concept, label_mapping)
        assert result in ['ASSETS', 'TotalAssets']  # Could match either