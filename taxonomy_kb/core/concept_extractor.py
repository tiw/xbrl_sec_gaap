"""Concept extractor for processing taxonomy elements into structured concepts."""

from typing import Dict, List, Optional, Set, Tuple
from pathlib import Path
import re

from ..models.base import Concept, SchemaDefinition, LinkbaseData, PeriodType, BalanceType, Reference
from ..core.logging_config import LoggerMixin
from ..core.exceptions import ValidationError, ConceptNotFoundError


class ConceptExtractor(LoggerMixin):
    """Extracts and enriches financial concepts from taxonomy schemas."""
    
    # Financial statement categories for concept classification
    STATEMENT_CATEGORIES = {
        'balance_sheet': {
            'keywords': ['asset', 'liability', 'equity', 'balance', 'position'],
            'concepts': ['Assets', 'Liabilities', 'Equity', 'StockholdersEquity']
        },
        'income_statement': {
            'keywords': ['revenue', 'income', 'expense', 'cost', 'profit', 'loss', 'earnings'],
            'concepts': ['Revenues', 'CostOfRevenue', 'OperatingExpenses', 'NetIncome']
        },
        'cash_flow': {
            'keywords': ['cash', 'flow', 'operating', 'investing', 'financing'],
            'concepts': ['CashFlowFromOperatingActivities', 'CashFlowFromInvestingActivities']
        },
        'equity': {
            'keywords': ['equity', 'stockholder', 'shareholder', 'retained', 'dividend'],
            'concepts': ['RetainedEarnings', 'CommonStock', 'PreferredStock']
        }
    }
    
    # Data type mappings for XBRL types
    DATA_TYPE_MAPPINGS = {
        'xbrli:monetaryItemType': 'monetary',
        'xbrli:sharesItemType': 'shares',
        'xbrli:percentItemType': 'percent',
        'xbrli:integerItemType': 'integer',
        'xbrli:decimalItemType': 'decimal',
        'xbrli:stringItemType': 'string',
        'xbrli:dateItemType': 'date',
        'xbrli:booleanItemType': 'boolean',
        'xbrli:anyURIItemType': 'uri'
    }
    
    def __init__(self):
        """Initialize the concept extractor."""
        self.concept_cache: Dict[str, Concept] = {}
        self.label_cache: Dict[str, Dict[str, str]] = {}
        self.reference_cache: Dict[str, List[Reference]] = {}
    
    def extract_concepts(self, schema: SchemaDefinition) -> List[Concept]:
        """Extract concepts from schema elements."""
        self.logger.info(f"Extracting concepts from schema: {schema.target_namespace}")
        
        concepts = []
        
        for element_name, element_data in schema.elements.items():
            try:
                concept = self._create_concept_from_element(
                    element_name, element_data, schema.target_namespace
                )
                if concept:
                    concepts.append(concept)
                    self.concept_cache[concept.id] = concept
                    
            except Exception as e:
                self.logger.warning(f"Failed to create concept from element {element_name}: {e}")
                continue
        
        self.logger.info(f"Extracted {len(concepts)} concepts")
        return concepts
    
    def enrich_with_labels(self, concepts: List[Concept], label_data: LinkbaseData) -> List[Concept]:
        """Enrich concepts with label information from linkbase data."""
        self.logger.info(f"Enriching {len(concepts)} concepts with labels")
        
        # Build label mapping from linkbase data
        label_mapping = self._build_label_mapping(label_data)
        
        enriched_concepts = []
        for concept in concepts:
            enriched_concept = self._add_labels_to_concept(concept, label_mapping)
            enriched_concepts.append(enriched_concept)
        
        self.logger.info(f"Enriched {len(enriched_concepts)} concepts with labels")
        return enriched_concepts
    
    def enrich_with_references(self, concepts: List[Concept], reference_data: LinkbaseData) -> List[Concept]:
        """Enrich concepts with reference information."""
        self.logger.info(f"Enriching {len(concepts)} concepts with references")
        
        # Build reference mapping from linkbase data
        reference_mapping = self._build_reference_mapping(reference_data)
        
        enriched_concepts = []
        for concept in concepts:
            enriched_concept = self._add_references_to_concept(concept, reference_mapping)
            enriched_concepts.append(enriched_concept)
        
        self.logger.info(f"Enriched {len(enriched_concepts)} concepts with references")
        return enriched_concepts
    
    def classify_concepts(self, concepts: List[Concept]) -> Dict[str, List[Concept]]:
        """Classify concepts by financial statement category."""
        self.logger.info(f"Classifying {len(concepts)} concepts")
        
        classified = {
            'balance_sheet': [],
            'income_statement': [],
            'cash_flow': [],
            'equity': [],
            'other': []
        }
        
        for concept in concepts:
            category = self._determine_concept_category(concept)
            classified[category].append(concept)
        
        # Log classification results
        for category, concept_list in classified.items():
            self.logger.info(f"Category '{category}': {len(concept_list)} concepts")
        
        return classified
    
    def validate_concepts(self, concepts: List[Concept]) -> Tuple[List[Concept], List[str]]:
        """Validate concepts and return valid concepts and error messages."""
        self.logger.info(f"Validating {len(concepts)} concepts")
        
        valid_concepts = []
        errors = []
        
        for concept in concepts:
            try:
                self._validate_concept(concept)
                valid_concepts.append(concept)
            except ValidationError as e:
                errors.append(f"Concept {concept.id}: {str(e)}")
                self.logger.warning(f"Validation failed for concept {concept.id}: {e}")
        
        self.logger.info(f"Validation complete: {len(valid_concepts)} valid, {len(errors)} errors")
        return valid_concepts, errors
    
    def _create_concept_from_element(self, element_name: str, element_data: Dict, 
                                   target_namespace: str) -> Optional[Concept]:
        """Create a Concept object from element data."""
        try:
            # Extract basic properties
            concept_id = f"{target_namespace}#{element_name}"
            
            # Determine period type
            period_type_str = element_data.get('periodType', 'duration')
            period_type = PeriodType(period_type_str) if period_type_str else PeriodType.DURATION
            
            # Determine balance type
            balance_str = element_data.get('balance')
            balance_type = BalanceType(balance_str) if balance_str else None
            
            # Determine taxonomy source
            taxonomy_source = self._determine_taxonomy_source(target_namespace)
            
            # Normalize data type
            data_type = self._normalize_data_type(element_data.get('type', 'xbrli:stringItemType'))
            
            concept = Concept(
                id=concept_id,
                name=element_name,
                namespace=target_namespace,
                data_type=data_type,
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
            self.logger.error(f"Error creating concept from element {element_name}: {e}")
            return None
    
    def _build_label_mapping(self, label_data: LinkbaseData) -> Dict[str, Dict[str, str]]:
        """Build mapping from concept references to labels."""
        label_mapping = {}
        
        for link in label_data.links:
            if link['type'] != 'labelLink':
                continue
            
            # Create mapping from locator labels to hrefs
            loc_to_href = {}
            for locator in link['locators']:
                loc_to_href[locator['label']] = locator['href']
            
            # Process label resources
            for resource in link['resources']:
                if resource['type'] == 'label':
                    # Find corresponding locator
                    resource_label = resource['label']
                    if resource_label in loc_to_href:
                        href = loc_to_href[resource_label]
                        concept_id = self._extract_concept_id_from_href(href)
                        
                        if concept_id not in label_mapping:
                            label_mapping[concept_id] = {}
                        
                        # Determine label role
                        role = resource.get('role', 'http://www.xbrl.org/2003/role/label')
                        role_key = self._normalize_label_role(role)
                        
                        label_mapping[concept_id][role_key] = resource.get('text', '').strip()
        
        return label_mapping
    
    def _build_reference_mapping(self, reference_data: LinkbaseData) -> Dict[str, List[Reference]]:
        """Build mapping from concept references to reference objects."""
        reference_mapping = {}
        
        for link in reference_data.links:
            if link['type'] != 'referenceLink':
                continue
            
            # Create mapping from locator labels to hrefs
            loc_to_href = {}
            for locator in link['locators']:
                loc_to_href[locator['label']] = locator['href']
            
            # Process reference resources
            for resource in link['resources']:
                if resource['type'] == 'reference':
                    resource_label = resource['label']
                    if resource_label in loc_to_href:
                        href = loc_to_href[resource_label]
                        concept_id = self._extract_concept_id_from_href(href)
                        
                        # Parse reference content (this would need to be more sophisticated)
                        reference = self._parse_reference_content(resource)
                        
                        if concept_id not in reference_mapping:
                            reference_mapping[concept_id] = []
                        
                        reference_mapping[concept_id].append(reference)
        
        return reference_mapping
    
    def _add_labels_to_concept(self, concept: Concept, label_mapping: Dict[str, Dict[str, str]]) -> Concept:
        """Add labels to a concept."""
        concept_key = self._get_concept_key_from_id(concept.id)
        
        if concept_key in label_mapping:
            concept.labels.update(label_mapping[concept_key])
        
        return concept
    
    def _add_references_to_concept(self, concept: Concept, reference_mapping: Dict[str, List[Reference]]) -> Concept:
        """Add references to a concept."""
        concept_key = self._get_concept_key_from_id(concept.id)
        
        if concept_key in reference_mapping:
            concept.references.extend(reference_mapping[concept_key])
        
        return concept
    
    def _determine_concept_category(self, concept: Concept) -> str:
        """Determine the financial statement category for a concept."""
        concept_name_lower = concept.name.lower()
        
        # Check each category
        for category, category_data in self.STATEMENT_CATEGORIES.items():
            # Check keywords
            for keyword in category_data['keywords']:
                if keyword in concept_name_lower:
                    return category
            
            # Check specific concept names
            for concept_name in category_data['concepts']:
                if concept_name.lower() in concept_name_lower:
                    return category
        
        # Additional logic based on balance type and period type
        if concept.balance_type == BalanceType.DEBIT and concept.period_type == PeriodType.INSTANT:
            if 'asset' in concept_name_lower or 'receivable' in concept_name_lower:
                return 'balance_sheet'
        elif concept.balance_type == BalanceType.CREDIT and concept.period_type == PeriodType.INSTANT:
            if 'liability' in concept_name_lower or 'payable' in concept_name_lower:
                return 'balance_sheet'
        elif concept.period_type == PeriodType.DURATION:
            if concept.balance_type == BalanceType.CREDIT:
                return 'income_statement'
            elif concept.balance_type == BalanceType.DEBIT:
                return 'income_statement'
        
        return 'other'
    
    def _determine_taxonomy_source(self, namespace: str) -> str:
        """Determine taxonomy source from namespace."""
        if 'us-gaap' in namespace:
            return 'GAAP'
        elif 'srt' in namespace:
            return 'SRT'
        elif 'dei' in namespace:
            return 'DEI'
        elif 'country' in namespace:
            return 'COUNTRY'
        elif 'currency' in namespace:
            return 'CURRENCY'
        else:
            return 'OTHER'
    
    def _normalize_data_type(self, xbrl_type: str) -> str:
        """Normalize XBRL data type to simplified form."""
        return self.DATA_TYPE_MAPPINGS.get(xbrl_type, xbrl_type)
    
    def _normalize_label_role(self, role_uri: str) -> str:
        """Normalize label role URI to simplified key."""
        role_mappings = {
            'http://www.xbrl.org/2003/role/label': 'standard',
            'http://www.xbrl.org/2003/role/terseLabel': 'terse',
            'http://www.xbrl.org/2003/role/verboseLabel': 'verbose',
            'http://www.xbrl.org/2003/role/documentation': 'documentation',
            'http://fasb.org/us-gaap/role/label/negated': 'negated',
            'http://fasb.org/us-gaap/role/label/periodStart': 'period_start',
            'http://fasb.org/us-gaap/role/label/periodEnd': 'period_end',
            'http://fasb.org/us-gaap/role/label/total': 'total'
        }
        
        return role_mappings.get(role_uri, 'custom')
    
    def _extract_concept_id_from_href(self, href: str) -> str:
        """Extract concept identifier from href."""
        # Handle different href formats
        if '#' in href:
            return href.split('#')[-1]
        else:
            # Extract from filename and fragment
            parts = href.split('/')
            if parts:
                filename = parts[-1]
                if '#' in filename:
                    return filename.split('#')[-1]
                else:
                    return filename.replace('.xsd', '')
        
        return href
    
    def _get_concept_key_from_id(self, concept_id: str) -> str:
        """Get concept key for mapping lookups."""
        if '#' in concept_id:
            return concept_id.split('#')[-1]
        return concept_id
    
    def _parse_reference_content(self, resource: Dict) -> Reference:
        """Parse reference content from resource data."""
        # This is a simplified implementation
        # In practice, you'd need to parse the actual reference XML structure
        
        text = resource.get('text', '')
        
        # Try to extract structured reference information
        reference = Reference(
            name=text[:100] if text else 'Unknown Reference',  # Truncate for name
            uri=resource.get('id')
        )
        
        return reference
    
    def _validate_concept(self, concept: Concept) -> None:
        """Validate a concept object."""
        if not concept.id:
            raise ValidationError("Concept ID cannot be empty")
        
        if not concept.name:
            raise ValidationError("Concept name cannot be empty")
        
        if not concept.namespace:
            raise ValidationError("Concept namespace cannot be empty")
        
        if not concept.data_type:
            raise ValidationError("Concept data type cannot be empty")
        
        # Validate period type
        if not isinstance(concept.period_type, PeriodType):
            raise ValidationError(f"Invalid period type: {concept.period_type}")
        
        # Validate balance type if present
        if concept.balance_type and not isinstance(concept.balance_type, BalanceType):
            raise ValidationError(f"Invalid balance type: {concept.balance_type}")
        
        # Validate monetary items have balance type
        if concept.data_type == 'monetary' and not concept.balance_type and not concept.abstract:
            self.logger.warning(f"Monetary concept {concept.id} missing balance type")
        
        # Validate abstract concepts
        if concept.abstract and concept.balance_type:
            self.logger.warning(f"Abstract concept {concept.id} should not have balance type")