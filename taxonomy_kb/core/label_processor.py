"""Label processor for handling taxonomy label linkbases."""

from typing import Dict, List, Optional, Set, Tuple
import xml.etree.ElementTree as ET
from pathlib import Path

from ..models.base import LinkbaseData, Concept
from ..core.logging_config import LoggerMixin
from ..core.exceptions import ParseError


class LabelProcessor(LoggerMixin):
    """Processes label linkbases and manages concept labels."""
    
    # Standard XBRL label roles
    STANDARD_LABEL_ROLES = {
        'http://www.xbrl.org/2003/role/label': 'standard',
        'http://www.xbrl.org/2003/role/terseLabel': 'terse',
        'http://www.xbrl.org/2003/role/verboseLabel': 'verbose',
        'http://www.xbrl.org/2003/role/documentation': 'documentation',
        'http://www.xbrl.org/2003/role/definitionGuidance': 'definition_guidance',
        'http://www.xbrl.org/2003/role/disclosureGuidance': 'disclosure_guidance',
        'http://www.xbrl.org/2003/role/presentationGuidance': 'presentation_guidance',
        'http://www.xbrl.org/2003/role/measurementGuidance': 'measurement_guidance',
        'http://www.xbrl.org/2003/role/commentaryGuidance': 'commentary_guidance',
        'http://www.xbrl.org/2003/role/exampleGuidance': 'example_guidance'
    }
    
    # US-GAAP specific label roles
    GAAP_LABEL_ROLES = {
        'http://fasb.org/us-gaap/role/label/negated': 'negated',
        'http://fasb.org/us-gaap/role/label/periodStart': 'period_start',
        'http://fasb.org/us-gaap/role/label/periodEnd': 'period_end',
        'http://fasb.org/us-gaap/role/label/total': 'total',
        'http://fasb.org/us-gaap/role/label/axisDefault': 'axis_default'
    }
    
    def __init__(self):
        """Initialize the label processor."""
        self.label_cache: Dict[str, Dict[str, str]] = {}
        self.role_mappings = {**self.STANDARD_LABEL_ROLES, **self.GAAP_LABEL_ROLES}
    
    def process_label_linkbase(self, linkbase_data: LinkbaseData) -> Dict[str, Dict[str, str]]:
        """Process label linkbase data and return concept-to-labels mapping."""
        self.logger.info("Processing label linkbase data")
        
        if linkbase_data.link_type != 'label':
            self.logger.warning(f"Expected label linkbase, got {linkbase_data.link_type}")
        
        concept_labels = {}
        
        for link in linkbase_data.links:
            if link['type'] == 'labelLink':
                labels = self._process_label_link(link)
                concept_labels.update(labels)
        
        self.logger.info(f"Processed labels for {len(concept_labels)} concepts")
        return concept_labels
    
    def apply_labels_to_concepts(self, concepts: List[Concept], 
                               label_mapping: Dict[str, Dict[str, str]]) -> List[Concept]:
        """Apply labels to concepts."""
        self.logger.info(f"Applying labels to {len(concepts)} concepts")
        
        updated_concepts = []
        applied_count = 0
        
        for concept in concepts:
            # Try different ways to match concept with labels
            concept_key = self._get_concept_key(concept)
            
            if concept_key in label_mapping:
                concept.labels.update(label_mapping[concept_key])
                applied_count += 1
            else:
                # Try alternative matching strategies
                alt_key = self._try_alternative_matching(concept, label_mapping)
                if alt_key:
                    concept.labels.update(label_mapping[alt_key])
                    applied_count += 1
            
            updated_concepts.append(concept)
        
        self.logger.info(f"Applied labels to {applied_count} concepts")
        return updated_concepts
    
    def extract_documentation(self, concepts: List[Concept]) -> Dict[str, str]:
        """Extract documentation labels from concepts."""
        documentation = {}
        
        for concept in concepts:
            doc_label = concept.labels.get('documentation')
            if doc_label:
                documentation[concept.id] = doc_label
        
        return documentation
    
    def get_preferred_label(self, concept: Concept, context: str = 'standard') -> str:
        """Get the preferred label for a concept in a given context."""
        # Priority order for label selection
        label_priority = {
            'standard': ['standard', 'terse', 'verbose'],
            'short': ['terse', 'standard', 'verbose'],
            'detailed': ['verbose', 'standard', 'terse'],
            'total': ['total', 'standard', 'terse'],
            'negated': ['negated', 'standard', 'terse']
        }
        
        priorities = label_priority.get(context, ['standard', 'terse', 'verbose'])
        
        for priority in priorities:
            if priority in concept.labels:
                return concept.labels[priority]
        
        # Fallback to concept name if no labels available
        return concept.name
    
    def validate_labels(self, concepts: List[Concept]) -> Tuple[List[str], List[str]]:
        """Validate concept labels and return warnings and errors."""
        warnings = []
        errors = []
        
        for concept in concepts:
            # Check if concept has any labels
            if not concept.labels:
                warnings.append(f"Concept {concept.id} has no labels")
                continue
            
            # Check for standard label
            if 'standard' not in concept.labels:
                warnings.append(f"Concept {concept.id} missing standard label")
            
            # Validate label content
            for role, label_text in concept.labels.items():
                if not label_text or not label_text.strip():
                    errors.append(f"Concept {concept.id} has empty {role} label")
                elif len(label_text) > 500:
                    warnings.append(f"Concept {concept.id} has very long {role} label ({len(label_text)} chars)")
        
        return warnings, errors
    
    def _process_label_link(self, link: Dict) -> Dict[str, Dict[str, str]]:
        """Process a single label link."""
        concept_labels = {}
        
        # Build locator mapping
        locator_map = {}
        for locator in link['locators']:
            locator_map[locator['label']] = locator['href']
        
        # Process label resources
        for resource in link['resources']:
            if resource['type'] == 'label':
                concept_id = self._extract_concept_from_resource(resource, locator_map)
                if concept_id:
                    if concept_id not in concept_labels:
                        concept_labels[concept_id] = {}
                    
                    # Get label role and text
                    role = resource.get('role', 'http://www.xbrl.org/2003/role/label')
                    role_key = self._normalize_role(role)
                    label_text = resource.get('text', '').strip()
                    
                    if label_text:
                        concept_labels[concept_id][role_key] = label_text
        
        return concept_labels
    
    def _extract_concept_from_resource(self, resource: Dict, locator_map: Dict[str, str]) -> Optional[str]:
        """Extract concept identifier from label resource."""
        resource_label = resource.get('label')
        if not resource_label:
            return None
        
        href = locator_map.get(resource_label)
        if not href:
            return None
        
        return self._extract_concept_id_from_href(href)
    
    def _extract_concept_id_from_href(self, href: str) -> str:
        """Extract concept ID from href."""
        # Handle different href formats
        if '#' in href:
            # Format: file.xsd#conceptName or namespace#conceptName
            return href.split('#')[-1]
        else:
            # Handle relative paths
            parts = href.split('/')
            if parts:
                filename = parts[-1]
                return filename.replace('.xsd', '')
        
        return href
    
    def _normalize_role(self, role_uri: str) -> str:
        """Normalize role URI to a simple key."""
        return self.role_mappings.get(role_uri, 'custom')
    
    def _get_concept_key(self, concept: Concept) -> str:
        """Get the key used for concept matching in label mappings."""
        # Try different formats
        if '#' in concept.id:
            return concept.id.split('#')[-1]
        return concept.name
    
    def _try_alternative_matching(self, concept: Concept, 
                                label_mapping: Dict[str, Dict[str, str]]) -> Optional[str]:
        """Try alternative strategies to match concept with labels."""
        # Strategy 1: Try with namespace prefix
        namespace_parts = concept.namespace.split('/')
        if namespace_parts:
            namespace_prefix = namespace_parts[-1]  # Get last part of namespace
            prefixed_key = f"{namespace_prefix}_{concept.name}"
            if prefixed_key in label_mapping:
                return prefixed_key
        
        # Strategy 2: Try case-insensitive matching
        concept_name_lower = concept.name.lower()
        for key in label_mapping.keys():
            if key.lower() == concept_name_lower:
                return key
        
        # Strategy 3: Try partial matching
        for key in label_mapping.keys():
            if concept.name in key or key in concept.name:
                return key
        
        return None
    
    def get_label_statistics(self, concepts: List[Concept]) -> Dict[str, int]:
        """Get statistics about label coverage."""
        stats = {
            'total_concepts': len(concepts),
            'concepts_with_labels': 0,
            'concepts_with_standard_labels': 0,
            'concepts_with_documentation': 0,
            'total_labels': 0
        }
        
        role_counts = {}
        
        for concept in concepts:
            if concept.labels:
                stats['concepts_with_labels'] += 1
                stats['total_labels'] += len(concept.labels)
                
                if 'standard' in concept.labels:
                    stats['concepts_with_standard_labels'] += 1
                
                if 'documentation' in concept.labels:
                    stats['concepts_with_documentation'] += 1
                
                # Count by role
                for role in concept.labels.keys():
                    role_counts[role] = role_counts.get(role, 0) + 1
        
        stats['label_roles'] = role_counts
        return stats
    
    def export_labels(self, concepts: List[Concept], format: str = 'json') -> str:
        """Export concept labels in specified format."""
        if format == 'json':
            return self._export_labels_json(concepts)
        elif format == 'csv':
            return self._export_labels_csv(concepts)
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    def _export_labels_json(self, concepts: List[Concept]) -> str:
        """Export labels as JSON."""
        import json
        
        labels_data = {}
        for concept in concepts:
            if concept.labels:
                labels_data[concept.id] = {
                    'name': concept.name,
                    'namespace': concept.namespace,
                    'labels': concept.labels
                }
        
        return json.dumps(labels_data, indent=2, ensure_ascii=False)
    
    def _export_labels_csv(self, concepts: List[Concept]) -> str:
        """Export labels as CSV."""
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['concept_id', 'concept_name', 'namespace', 'label_role', 'label_text'])
        
        # Write data
        for concept in concepts:
            if concept.labels:
                for role, label_text in concept.labels.items():
                    writer.writerow([
                        concept.id,
                        concept.name,
                        concept.namespace,
                        role,
                        label_text
                    ])
        
        return output.getvalue()