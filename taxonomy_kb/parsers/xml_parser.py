"""Core XML parser for taxonomy files."""

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import logging
from urllib.parse import urljoin, urlparse

from ..models.base import SchemaDefinition, LinkbaseData, Concept, PeriodType, BalanceType


logger = logging.getLogger(__name__)


class XMLParser:
    """Core XML parser for XBRL taxonomy files."""
    
    # Common XBRL namespaces
    NAMESPACES = {
        'xs': 'http://www.w3.org/2001/XMLSchema',
        'xbrli': 'http://www.xbrl.org/2003/instance',
        'link': 'http://www.xbrl.org/2003/linkbase',
        'xlink': 'http://www.w3.org/1999/xlink',
        'xbrldt': 'http://xbrl.org/2005/xbrldt',
        'us-gaap': 'http://fasb.org/us-gaap/2025',
        'srt': 'http://fasb.org/srt/2025',
        'us-types': 'http://fasb.org/us-types/2025',
        'srt-types': 'http://fasb.org/srt-types/2025'
    }
    
    def __init__(self):
        """Initialize the XML parser."""
        self.namespace_map: Dict[str, str] = {}
        self.base_path: Optional[Path] = None
    
    def parse_schema(self, xsd_path: str) -> SchemaDefinition:
        """Parse an XSD schema file and extract element definitions."""
        try:
            path = Path(xsd_path)
            self.base_path = path.parent
            
            tree = ET.parse(path)
            root = tree.getroot()
            
            # Update namespace map from the document
            self._update_namespaces(root)
            
            # Extract target namespace
            target_namespace = root.get('targetNamespace', '')
            
            # Extract elements
            elements = self._extract_elements(root)
            
            # Extract imports
            imports = self._extract_imports(root)
            
            # Extract types
            types = self._extract_types(root)
            
            logger.info(f"Parsed schema {xsd_path}: {len(elements)} elements, {len(imports)} imports")
            
            return SchemaDefinition(
                target_namespace=target_namespace,
                elements=elements,
                imports=imports,
                types=types
            )
            
        except ET.ParseError as e:
            logger.error(f"XML parse error in {xsd_path}: {e}")
            raise
        except Exception as e:
            logger.error(f"Error parsing schema {xsd_path}: {e}")
            raise
    
    def parse_linkbase(self, xml_path: str) -> LinkbaseData:
        """Parse a linkbase XML file."""
        try:
            path = Path(xml_path)
            tree = ET.parse(path)
            root = tree.getroot()
            
            # Update namespace map
            self._update_namespaces(root)
            
            # Extract role references
            role_refs = self._extract_role_refs(root)
            
            # Extract arcrole references
            arcrole_refs = self._extract_arcrole_refs(root)
            
            # Extract links
            links = self._extract_links(root)
            
            # Determine link type from filename or content
            link_type = self._determine_link_type(xml_path, root)
            
            logger.info(f"Parsed linkbase {xml_path}: {len(links)} links, type: {link_type}")
            
            return LinkbaseData(
                role_refs=role_refs,
                arcrole_refs=arcrole_refs,
                links=links,
                link_type=link_type
            )
            
        except ET.ParseError as e:
            logger.error(f"XML parse error in {xml_path}: {e}")
            raise
        except Exception as e:
            logger.error(f"Error parsing linkbase {xml_path}: {e}")
            raise
    
    def extract_elements(self, schema: SchemaDefinition) -> List[Concept]:
        """Extract Concept objects from schema elements."""
        concepts = []
        
        for element_name, element_data in schema.elements.items():
            try:
                concept = self._create_concept_from_element(
                    element_name, element_data, schema.target_namespace
                )
                if concept:
                    concepts.append(concept)
            except Exception as e:
                logger.warning(f"Error creating concept from element {element_name}: {e}")
                continue
        
        logger.info(f"Extracted {len(concepts)} concepts from schema")
        return concepts
    
    def extract_relationships(self, linkbase: LinkbaseData) -> List[Any]:
        """Extract relationships from linkbase data."""
        relationships = []
        
        for link in linkbase.links:
            # Create mapping from locator labels to hrefs
            loc_to_href = {}
            for locator in link['locators']:
                loc_to_href[locator['label']] = locator['href']
            
            # Process arcs to create relationships
            for arc in link['arcs']:
                from_label = arc.get('from')
                to_label = arc.get('to')
                
                if from_label in loc_to_href and to_label in loc_to_href:
                    relationship = {
                        'from_concept': self._extract_concept_id_from_href(loc_to_href[from_label]),
                        'to_concept': self._extract_concept_id_from_href(loc_to_href[to_label]),
                        'relationship_type': arc.get('arcrole', ''),
                        'role': link.get('role', ''),
                        'order': arc.get('order', 1.0),
                        'weight': arc.get('weight'),
                        'preferred_label': arc.get('preferredLabel'),
                        'use': arc.get('use', 'optional'),
                        'priority': arc.get('priority', 0)
                    }
                    relationships.append(relationship)
        
        logger.info(f"Extracted {len(relationships)} relationships from linkbase")
        return relationships
    
    def _update_namespaces(self, root: ET.Element) -> None:
        """Update namespace mappings from XML root element."""
        # Get namespace declarations from the root element
        for prefix, uri in root.attrib.items():
            if prefix.startswith('xmlns:'):
                prefix = prefix[6:]  # Remove 'xmlns:' prefix
                self.namespace_map[prefix] = uri
            elif prefix == 'xmlns':
                self.namespace_map[''] = uri  # Default namespace
        
        # Register namespaces for XPath queries
        for prefix, uri in self.namespace_map.items():
            if prefix:  # Don't register empty prefix
                ET.register_namespace(prefix, uri)
    
    def _extract_elements(self, root: ET.Element) -> Dict[str, Any]:
        """Extract element definitions from schema."""
        elements = {}
        
        # Find all xs:element declarations
        for element in root.findall('.//xs:element', self.NAMESPACES):
            name = element.get('name')
            if name:
                element_data = {
                    'name': name,
                    'type': element.get('type'),
                    'substitutionGroup': element.get('substitutionGroup'),
                    'abstract': element.get('abstract') == 'true',
                    'nillable': element.get('nillable', 'true') == 'true',
                    'id': element.get('id'),
                    'periodType': self._get_xbrl_attribute(element, 'periodType'),
                    'balance': self._get_xbrl_attribute(element, 'balance'),
                }
                elements[name] = element_data
        
        return elements
    
    def _extract_imports(self, root: ET.Element) -> List[str]:
        """Extract import declarations from schema."""
        imports = []
        
        for import_elem in root.findall('.//xs:import', self.NAMESPACES):
            schema_location = import_elem.get('schemaLocation')
            if schema_location:
                imports.append(schema_location)
        
        return imports
    
    def _extract_types(self, root: ET.Element) -> Dict[str, Any]:
        """Extract type definitions from schema."""
        types = {}
        
        # Extract complex types
        for complex_type in root.findall('.//xs:complexType', self.NAMESPACES):
            name = complex_type.get('name')
            if name:
                types[name] = {'type': 'complex', 'definition': complex_type}
        
        # Extract simple types
        for simple_type in root.findall('.//xs:simpleType', self.NAMESPACES):
            name = simple_type.get('name')
            if name:
                types[name] = {'type': 'simple', 'definition': simple_type}
        
        return types
    
    def _extract_role_refs(self, root: ET.Element) -> Dict[str, str]:
        """Extract role references from linkbase."""
        role_refs = {}
        
        for role_ref in root.findall('.//link:roleRef', self.NAMESPACES):
            role_uri = role_ref.get('roleURI')
            href = role_ref.get('{http://www.w3.org/1999/xlink}href')
            if role_uri and href:
                role_refs[role_uri] = href
        
        return role_refs
    
    def _extract_arcrole_refs(self, root: ET.Element) -> Dict[str, str]:
        """Extract arcrole references from linkbase."""
        arcrole_refs = {}
        
        for arcrole_ref in root.findall('.//link:arcroleRef', self.NAMESPACES):
            arcrole_uri = arcrole_ref.get('arcroleURI')
            href = arcrole_ref.get('{http://www.w3.org/1999/xlink}href')
            if arcrole_uri and href:
                arcrole_refs[arcrole_uri] = href
        
        return arcrole_refs
    
    def _extract_links(self, root: ET.Element) -> List[Any]:
        """Extract link elements from linkbase."""
        links = []
        
        # Find all link elements (presentationLink, calculationLink, etc.)
        for link_elem in root.findall('.//link:*Link', self.NAMESPACES):
            if link_elem.tag.endswith('Link'):
                link_data = {
                    'type': link_elem.tag.split('}')[-1],  # Remove namespace
                    'role': link_elem.get('{http://www.w3.org/1999/xlink}role'),
                    'locators': [],
                    'arcs': [],
                    'resources': []
                }
                
                # Extract locators
                for loc in link_elem.findall('.//link:loc', self.NAMESPACES):
                    link_data['locators'].append({
                        'href': loc.get('{http://www.w3.org/1999/xlink}href'),
                        'label': loc.get('{http://www.w3.org/1999/xlink}label')
                    })
                
                # Extract arcs (presentationArc, calculationArc, etc.)
                for arc in link_elem.findall('.//*Arc', self.NAMESPACES):
                    link_data['arcs'].append({
                        'type': arc.tag.split('}')[-1],
                        'from': arc.get('{http://www.w3.org/1999/xlink}from'),
                        'to': arc.get('{http://www.w3.org/1999/xlink}to'),
                        'arcrole': arc.get('{http://www.w3.org/1999/xlink}arcrole'),
                        'order': float(arc.get('order', '1.0')),
                        'weight': arc.get('weight'),
                        'preferredLabel': arc.get('preferredLabel'),
                        'use': arc.get('use', 'optional'),
                        'priority': int(arc.get('priority', '0'))
                    })
                
                # Extract resources (labels, references, etc.)
                for resource in link_elem.findall('.//*', self.NAMESPACES):
                    if resource.tag.endswith(('label', 'reference')):
                        link_data['resources'].append({
                            'type': resource.tag.split('}')[-1],
                            'label': resource.get('{http://www.w3.org/1999/xlink}label'),
                            'role': resource.get('{http://www.w3.org/1999/xlink}role'),
                            'lang': resource.get('{http://www.w3.org/XML/1998/namespace}lang'),
                            'text': resource.text,
                            'id': resource.get('id')
                        })
                
                links.append(link_data)
        
        return links
    
    def _determine_link_type(self, xml_path: str, root: ET.Element) -> str:
        """Determine the type of linkbase from filename or content."""
        path = Path(xml_path)
        filename = path.name.lower()
        
        if 'pre' in filename or 'presentation' in filename:
            return 'presentation'
        elif 'cal' in filename or 'calculation' in filename:
            return 'calculation'
        elif 'def' in filename or 'definition' in filename:
            return 'definition'
        elif 'lab' in filename or 'label' in filename:
            return 'label'
        elif 'ref' in filename or 'reference' in filename:
            return 'reference'
        
        # Try to determine from content
        for link in root.findall('.//link:*Link', self.NAMESPACES):
            tag = link.tag.split('}')[-1].lower()
            if 'presentation' in tag:
                return 'presentation'
            elif 'calculation' in tag:
                return 'calculation'
            elif 'definition' in tag:
                return 'definition'
            elif 'label' in tag:
                return 'label'
            elif 'reference' in tag:
                return 'reference'
        
        return 'unknown'
    
    def _get_xbrl_attribute(self, element: ET.Element, attr_name: str) -> Optional[str]:
        """Get XBRL-specific attribute value."""
        # Try different namespace prefixes
        for prefix in ['xbrli', 'xbrldt']:
            if prefix in self.NAMESPACES:
                attr_value = element.get(f'{{{self.NAMESPACES[prefix]}}}{attr_name}')
                if attr_value:
                    return attr_value
        return None
    
    def _create_concept_from_element(self, element_name: str, element_data: Dict[str, Any], 
                                   target_namespace: str) -> Optional[Concept]:
        """Create a Concept object from element data."""
        try:
            # Determine period type
            period_type_str = element_data.get('periodType', 'duration')
            period_type = PeriodType(period_type_str) if period_type_str else PeriodType.DURATION
            
            # Determine balance type
            balance_str = element_data.get('balance')
            balance_type = BalanceType(balance_str) if balance_str else None
            
            # Determine taxonomy source from namespace
            taxonomy_source = 'GAAP' if 'us-gaap' in target_namespace else 'SRT' if 'srt' in target_namespace else 'OTHER'
            
            concept = Concept(
                id=f"{target_namespace}#{element_name}",
                name=element_name,
                namespace=target_namespace,
                data_type=element_data.get('type', 'xbrli:stringItemType'),
                period_type=period_type,
                balance_type=balance_type,
                abstract=element_data.get('abstract', False),
                nillable=element_data.get('nillable', True),
                taxonomy_source=taxonomy_source,
                substitution_group=element_data.get('substitutionGroup'),
                type_name=element_data.get('type')
            )
            
            return concept
            
        except Exception as e:
            logger.error(f"Error creating concept from element {element_name}: {e}")
            return None