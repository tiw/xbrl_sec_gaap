"""Tests for XML parser functionality."""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

from taxonomy_kb.parsers.xml_parser import XMLParser
from taxonomy_kb.models.base import SchemaDefinition, LinkbaseData, Concept, PeriodType, BalanceType
from taxonomy_kb.core.exceptions import ParseError


class TestXMLParser:
    """Test cases for XMLParser class."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.parser = XMLParser()
    
    def test_init(self):
        """Test parser initialization."""
        assert self.parser.namespace_map == {}
        assert self.parser.base_path is None
        assert 'xs' in self.parser.NAMESPACES
        assert 'xbrli' in self.parser.NAMESPACES
    
    def test_update_namespaces(self):
        """Test namespace map updating."""
        # Create a mock XML element with namespace declarations
        root = ET.Element('schema')
        root.set('xmlns:us-gaap', 'http://fasb.org/us-gaap/2025')
        root.set('xmlns:xbrli', 'http://www.xbrl.org/2003/instance')
        
        self.parser._update_namespaces(root)
        
        assert 'us-gaap' in self.parser.namespace_map
        assert 'xbrli' in self.parser.namespace_map
        assert self.parser.namespace_map['us-gaap'] == 'http://fasb.org/us-gaap/2025'
    
    def test_extract_elements(self):
        """Test element extraction from schema."""
        # Create a mock schema root
        root = ET.fromstring('''
        <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
                   xmlns:xbrli="http://www.xbrl.org/2003/instance"
                   targetNamespace="http://fasb.org/us-gaap/2025">
            <xs:element name="Assets" type="xbrli:monetaryItemType" 
                       substitutionGroup="xbrli:item" 
                       xbrli:periodType="instant" 
                       xbrli:balance="debit" 
                       nillable="true" />
            <xs:element name="Revenues" type="xbrli:monetaryItemType" 
                       substitutionGroup="xbrli:item" 
                       xbrli:periodType="duration" 
                       xbrli:balance="credit" 
                       nillable="true" />
        </xs:schema>
        ''')
        
        elements = self.parser._extract_elements(root)
        
        assert len(elements) == 2
        assert 'Assets' in elements
        assert 'Revenues' in elements
        
        assets = elements['Assets']
        assert assets['name'] == 'Assets'
        assert assets['type'] == 'xbrli:monetaryItemType'
        assert assets['substitutionGroup'] == 'xbrli:item'
        assert assets['nillable'] is True
    
    def test_create_concept_from_element(self):
        """Test concept creation from element data."""
        element_data = {
            'name': 'Assets',
            'type': 'xbrli:monetaryItemType',
            'substitutionGroup': 'xbrli:item',
            'periodType': 'instant',
            'balance': 'debit',
            'nillable': True,
            'abstract': False
        }
        
        concept = self.parser._create_concept_from_element(
            'Assets', element_data, 'http://fasb.org/us-gaap/2025'
        )
        
        assert concept is not None
        assert concept.name == 'Assets'
        assert concept.period_type == PeriodType.INSTANT
        assert concept.balance_type == BalanceType.DEBIT
        assert concept.taxonomy_source == 'GAAP'
        assert concept.abstract is False
        assert concept.nillable is True
    
    def test_determine_link_type(self):
        """Test linkbase type determination."""
        # Test filename-based detection
        assert self.parser._determine_link_type('test-pre-2025.xml', None) == 'presentation'
        assert self.parser._determine_link_type('test-cal-2025.xml', None) == 'calculation'
        assert self.parser._determine_link_type('test-lab-2025.xml', None) == 'label'
        
        # Test content-based detection
        root = ET.fromstring('''
        <link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase">
            <link:presentationLink>
                <link:loc href="#test" label="test_loc" />
            </link:presentationLink>
        </link:linkbase>
        ''')
        
        assert self.parser._determine_link_type('unknown.xml', root) == 'presentation'
    
    @patch('xml.etree.ElementTree.parse')
    def test_parse_schema_file_not_found(self, mock_parse):
        """Test schema parsing with file not found."""
        mock_parse.side_effect = FileNotFoundError("File not found")
        
        with pytest.raises(FileNotFoundError):
            self.parser.parse_schema('nonexistent.xsd')
    
    @patch('xml.etree.ElementTree.parse')
    def test_parse_schema_xml_error(self, mock_parse):
        """Test schema parsing with XML parse error."""
        mock_parse.side_effect = ET.ParseError("Invalid XML")
        
        with pytest.raises(ET.ParseError):
            self.parser.parse_schema('invalid.xsd')
    
    def test_get_xbrl_attribute(self):
        """Test XBRL attribute extraction."""
        element = ET.fromstring('''
        <xs:element xmlns:xs="http://www.w3.org/2001/XMLSchema"
                   xmlns:xbrli="http://www.xbrl.org/2003/instance"
                   name="Assets" 
                   xbrli:periodType="instant" 
                   xbrli:balance="debit" />
        ''')
        
        # Update namespaces first
        self.parser.namespace_map['xbrli'] = 'http://www.xbrl.org/2003/instance'
        
        period_type = self.parser._get_xbrl_attribute(element, 'periodType')
        balance = self.parser._get_xbrl_attribute(element, 'balance')
        
        assert period_type == 'instant'
        assert balance == 'debit'
    
    def test_extract_imports(self):
        """Test import extraction from schema."""
        root = ET.fromstring('''
        <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
            <xs:import namespace="http://www.xbrl.org/2003/instance" 
                      schemaLocation="http://www.xbrl.org/2003/xbrl-instance-2003-12-31.xsd" />
            <xs:import namespace="http://fasb.org/us-types/2025" 
                      schemaLocation="us-types-2025.xsd" />
        </xs:schema>
        ''')
        
        imports = self.parser._extract_imports(root)
        
        assert len(imports) == 2
        assert 'http://www.xbrl.org/2003/xbrl-instance-2003-12-31.xsd' in imports
        assert 'us-types-2025.xsd' in imports


@pytest.fixture
def sample_schema_xml():
    """Sample schema XML for testing."""
    return '''<?xml version='1.0' encoding='UTF-8'?>
    <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
               xmlns:xbrli="http://www.xbrl.org/2003/instance"
               targetNamespace="http://fasb.org/us-gaap/2025"
               elementFormDefault="qualified">
        <xs:import namespace="http://www.xbrl.org/2003/instance" 
                  schemaLocation="http://www.xbrl.org/2003/xbrl-instance-2003-12-31.xsd" />
        
        <xs:element name="Assets" type="xbrli:monetaryItemType" 
                   substitutionGroup="xbrli:item" 
                   xbrli:periodType="instant" 
                   xbrli:balance="debit" 
                   nillable="true" />
        
        <xs:element name="StatementOfFinancialPositionAbstract" 
                   type="xbrli:stringItemType" 
                   substitutionGroup="xbrli:item" 
                   abstract="true" 
                   nillable="true" />
    </xs:schema>'''


@pytest.fixture
def sample_linkbase_xml():
    """Sample linkbase XML for testing."""
    return '''<?xml version='1.0' encoding='UTF-8'?>
    <link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase"
                   xmlns:xlink="http://www.w3.org/1999/xlink">
        <link:roleRef roleURI="http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition" 
                     xlink:href="us-roles-2025.xsd#sfp" xlink:type="simple" />
        
        <link:presentationLink xlink:role="http://fasb.org/us-gaap/role/statement/StatementOfFinancialPosition" 
                              xlink:type="extended">
            <link:loc xlink:href="us-gaap-2025.xsd#us-gaap_StatementOfFinancialPositionAbstract" 
                     xlink:label="loc_StatementOfFinancialPositionAbstract" xlink:type="locator" />
            <link:loc xlink:href="us-gaap-2025.xsd#us-gaap_Assets" 
                     xlink:label="loc_Assets" xlink:type="locator" />
            
            <link:presentationArc order="1.0" 
                                 xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child" 
                                 xlink:from="loc_StatementOfFinancialPositionAbstract" 
                                 xlink:to="loc_Assets" 
                                 xlink:type="arc" />
        </link:presentationLink>
    </link:linkbase>'''