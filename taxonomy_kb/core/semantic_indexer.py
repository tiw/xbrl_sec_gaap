"""Semantic indexer for building searchable indexes of taxonomy concepts."""

import re
import math
from typing import Dict, List, Set, Tuple, Optional, Any
from collections import defaultdict, Counter
from dataclasses import dataclass

from ..models.base import Concept
from ..core.logging_config import LoggerMixin


@dataclass
class SearchResult:
    """Represents a search result with scoring information."""
    concept: Concept
    score: float
    matched_fields: List[str]
    matched_terms: List[str]
    snippet: str = ""


@dataclass
class TextIndex:
    """Text search index structure."""
    term_to_concepts: Dict[str, Set[str]]  # term -> concept_ids
    concept_to_terms: Dict[str, Set[str]]  # concept_id -> terms
    term_frequencies: Dict[str, Dict[str, int]]  # concept_id -> {term: frequency}
    document_frequencies: Dict[str, int]  # term -> number of documents containing term
    total_documents: int


@dataclass
class SynonymMap:
    """Synonym mapping structure."""
    term_to_synonyms: Dict[str, Set[str]]
    synonym_to_canonical: Dict[str, str]


class SemanticIndexer(LoggerMixin):
    """Builds and manages semantic indexes for concept search."""
    
    # Common financial terms and their synonyms
    FINANCIAL_SYNONYMS = {
        'revenue': {'sales', 'income', 'turnover', 'receipts'},
        'expense': {'cost', 'expenditure', 'outlay', 'spending'},
        'asset': {'property', 'resource', 'holding'},
        'liability': {'debt', 'obligation', 'payable'},
        'equity': {'capital', 'ownership', 'stockholder', 'shareholder'},
        'cash': {'money', 'funds', 'liquid'},
        'profit': {'earnings', 'gain', 'surplus'},
        'loss': {'deficit', 'shortfall', 'negative'},
        'current': {'short-term', 'immediate'},
        'noncurrent': {'long-term', 'fixed'},
        'receivable': {'due', 'owed', 'outstanding'},
        'payable': {'owing', 'due', 'outstanding'},
        'inventory': {'stock', 'goods', 'merchandise'},
        'depreciation': {'amortization', 'writedown'},
        'goodwill': {'intangible', 'brand value'},
        'dividend': {'distribution', 'payout'},
        'interest': {'finance charge', 'borrowing cost'}
    }
    
    # Stop words to exclude from indexing
    STOP_WORDS = {
        'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from',
        'has', 'he', 'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the',
        'to', 'was', 'will', 'with', 'or', 'but', 'not', 'this', 'these',
        'those', 'they', 'them', 'their', 'there', 'where', 'when', 'what',
        'which', 'who', 'how', 'can', 'could', 'should', 'would', 'may',
        'might', 'must', 'shall', 'do', 'does', 'did', 'have', 'had'
    }
    
    def __init__(self):
        """Initialize the semantic indexer."""
        self.text_index: Optional[TextIndex] = None
        self.synonym_map: Optional[SynonymMap] = None
        self.concepts_by_id: Dict[str, Concept] = {}
        self.search_cache: Dict[str, List[SearchResult]] = {}
    
    def build_text_index(self, concepts: List[Concept]) -> TextIndex:
        """Build a text search index from concepts."""
        self.logger.info(f"Building text index for {len(concepts)} concepts")
        
        # Initialize index structures
        term_to_concepts = defaultdict(set)
        concept_to_terms = defaultdict(set)
        term_frequencies = defaultdict(lambda: defaultdict(int))
        document_frequencies = defaultdict(int)
        
        # Store concepts for later retrieval
        for concept in concepts:
            self.concepts_by_id[concept.id] = concept
        
        # Process each concept
        for concept in concepts:
            # Extract text from various fields
            text_fields = self._extract_text_fields(concept)
            all_terms = set()
            
            for field_name, text in text_fields.items():
                terms = self._tokenize_and_normalize(text)
                
                for term in terms:
                    if term not in self.STOP_WORDS and len(term) > 1:
                        term_to_concepts[term].add(concept.id)
                        concept_to_terms[concept.id].add(term)
                        term_frequencies[concept.id][term] += 1
                        all_terms.add(term)
            
            # Update document frequencies
            for term in all_terms:
                document_frequencies[term] += 1
        
        self.text_index = TextIndex(
            term_to_concepts=dict(term_to_concepts),
            concept_to_terms=dict(concept_to_terms),
            term_frequencies=dict(term_frequencies),
            document_frequencies=dict(document_frequencies),
            total_documents=len(concepts)
        )
        
        self.logger.info(f"Built text index with {len(self.text_index.term_to_concepts)} unique terms")
        return self.text_index
    
    def create_synonym_mapping(self, concepts: List[Concept]) -> SynonymMap:
        """Create synonym mappings for financial terms."""
        self.logger.info("Creating synonym mappings")
        
        term_to_synonyms = {}
        synonym_to_canonical = {}
        
        # Add predefined financial synonyms
        for canonical, synonyms in self.FINANCIAL_SYNONYMS.items():
            term_to_synonyms[canonical] = synonyms.copy()
            synonym_to_canonical[canonical] = canonical
            
            for synonym in synonyms:
                synonym_to_canonical[synonym] = canonical
                if synonym not in term_to_synonyms:
                    term_to_synonyms[synonym] = {canonical}
                else:
                    term_to_synonyms[synonym].add(canonical)
        
        # Extract domain-specific synonyms from concept labels
        self._extract_label_synonyms(concepts, term_to_synonyms, synonym_to_canonical)
        
        self.synonym_map = SynonymMap(
            term_to_synonyms=term_to_synonyms,
            synonym_to_canonical=synonym_to_canonical
        )
        
        self.logger.info(f"Created synonym mappings for {len(term_to_synonyms)} terms")
        return self.synonym_map
    
    def build_semantic_embeddings(self, concepts: List[Concept]) -> Dict[str, List[float]]:
        """Build simple semantic embeddings based on term co-occurrence."""
        self.logger.info("Building semantic embeddings")
        
        if not self.text_index:
            self.build_text_index(concepts)
        
        embeddings = {}
        
        # Create simple embeddings based on TF-IDF vectors
        for concept in concepts:
            embedding = self._create_tfidf_vector(concept.id)
            embeddings[concept.id] = embedding
        
        self.logger.info(f"Built embeddings for {len(embeddings)} concepts")
        return embeddings
    
    def create_search_index(self, concepts: List[Concept]) -> Dict[str, Any]:
        """Create a comprehensive search index."""
        self.logger.info("Creating comprehensive search index")
        
        # Build all index components
        text_index = self.build_text_index(concepts)
        synonym_map = self.create_synonym_mapping(concepts)
        embeddings = self.build_semantic_embeddings(concepts)
        
        # Create additional indexes
        category_index = self._build_category_index(concepts)
        attribute_index = self._build_attribute_index(concepts)
        
        search_index = {
            'text_index': text_index,
            'synonym_map': synonym_map,
            'embeddings': embeddings,
            'category_index': category_index,
            'attribute_index': attribute_index,
            'concepts_by_id': self.concepts_by_id
        }
        
        self.logger.info("Comprehensive search index created")
        return search_index
    
    def search_concepts(self, query: str, max_results: int = 20, 
                       filters: Dict[str, Any] = None) -> List[SearchResult]:
        """Search for concepts using the query string."""
        if not self.text_index:
            raise ValueError("Text index not built. Call build_text_index first.")
        
        # Check cache
        cache_key = f"{query}:{max_results}:{str(filters)}"
        if cache_key in self.search_cache:
            return self.search_cache[cache_key]
        
        self.logger.debug(f"Searching for: '{query}'")
        
        # Tokenize and normalize query
        query_terms = self._tokenize_and_normalize(query)
        query_terms = [term for term in query_terms if term not in self.STOP_WORDS]
        
        if not query_terms:
            return []
        
        # Expand query with synonyms
        expanded_terms = self._expand_query_with_synonyms(query_terms)
        
        # Find candidate concepts
        candidate_scores = self._calculate_candidate_scores(expanded_terms, query_terms)
        
        # Apply filters
        if filters:
            candidate_scores = self._apply_filters(candidate_scores, filters)
        
        # Sort by score and create results
        sorted_candidates = sorted(candidate_scores.items(), key=lambda x: x[1], reverse=True)
        
        results = []
        for concept_id, score in sorted_candidates[:max_results]:
            concept = self.concepts_by_id[concept_id]
            matched_fields, matched_terms = self._get_match_details(concept, expanded_terms)
            snippet = self._create_snippet(concept, query_terms)
            
            result = SearchResult(
                concept=concept,
                score=score,
                matched_fields=matched_fields,
                matched_terms=matched_terms,
                snippet=snippet
            )
            results.append(result)
        
        # Cache results
        self.search_cache[cache_key] = results
        
        self.logger.debug(f"Found {len(results)} results for query: '{query}'")
        return results
    
    def find_similar_concepts(self, concept_id: str, max_results: int = 10) -> List[SearchResult]:
        """Find concepts similar to the given concept."""
        if concept_id not in self.concepts_by_id:
            return []
        
        concept = self.concepts_by_id[concept_id]
        
        # Use concept name and labels as query
        query_parts = [concept.name]
        if concept.labels:
            query_parts.extend(concept.labels.values())
        
        query = ' '.join(query_parts)
        
        # Search and exclude the original concept
        results = self.search_concepts(query, max_results + 1)
        return [r for r in results if r.concept.id != concept_id][:max_results]
    
    def get_search_suggestions(self, partial_query: str, max_suggestions: int = 10) -> List[str]:
        """Get search suggestions for partial queries."""
        if not self.text_index or len(partial_query) < 2:
            return []
        
        partial_lower = partial_query.lower()
        suggestions = []
        
        # Find terms that start with the partial query
        for term in self.text_index.term_to_concepts.keys():
            if term.startswith(partial_lower):
                suggestions.append(term)
        
        # Sort by document frequency (popularity)
        suggestions.sort(key=lambda t: self.text_index.document_frequencies.get(t, 0), reverse=True)
        
        return suggestions[:max_suggestions]
    
    def _extract_text_fields(self, concept: Concept) -> Dict[str, str]:
        """Extract searchable text fields from a concept."""
        fields = {
            'name': concept.name,
            'id': concept.id.split('#')[-1] if '#' in concept.id else concept.id
        }
        
        # Add labels
        for role, label in concept.labels.items():
            fields[f'label_{role}'] = label
        
        # Add documentation
        if concept.documentation:
            fields['documentation'] = concept.documentation
        
        # Add taxonomy source
        fields['taxonomy'] = concept.taxonomy_source
        
        # Add data type
        fields['data_type'] = concept.data_type
        
        return fields
    
    def _tokenize_and_normalize(self, text: str) -> List[str]:
        """Tokenize and normalize text."""
        if not text:
            return []
        
        # Convert to lowercase
        text = text.lower()
        
        # Split on word boundaries and extract alphanumeric tokens
        tokens = re.findall(r'\b[a-zA-Z][a-zA-Z0-9]*\b', text)
        
        # Additional processing for camelCase and compound terms
        expanded_tokens = []
        for token in tokens:
            # Split camelCase
            camel_parts = re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\b)', token)
            if len(camel_parts) > 1:
                expanded_tokens.extend([part.lower() for part in camel_parts])
            else:
                expanded_tokens.append(token.lower())
        
        return expanded_tokens
    
    def _extract_label_synonyms(self, concepts: List[Concept], 
                               term_to_synonyms: Dict[str, Set[str]], 
                               synonym_to_canonical: Dict[str, str]) -> None:
        """Extract synonyms from concept labels."""
        # Group concepts with similar meanings based on labels
        label_groups = defaultdict(list)
        
        for concept in concepts:
            if concept.labels:
                standard_label = concept.labels.get('standard', concept.name)
                # Normalize label for grouping
                normalized = re.sub(r'[^a-zA-Z\s]', '', standard_label.lower()).strip()
                if normalized:
                    label_groups[normalized].append(concept)
        
        # Create synonyms from grouped labels
        for normalized_label, concept_group in label_groups.items():
            if len(concept_group) > 1:
                # Extract all label variations
                all_labels = set()
                for concept in concept_group:
                    all_labels.add(concept.name.lower())
                    for label in concept.labels.values():
                        all_labels.add(label.lower())
                
                # Create synonym relationships
                canonical = min(all_labels, key=len)  # Use shortest as canonical
                synonyms = all_labels - {canonical}
                
                if canonical not in term_to_synonyms:
                    term_to_synonyms[canonical] = set()
                term_to_synonyms[canonical].update(synonyms)
                
                for synonym in synonyms:
                    synonym_to_canonical[synonym] = canonical
    
    def _expand_query_with_synonyms(self, query_terms: List[str]) -> List[str]:
        """Expand query terms with synonyms."""
        if not self.synonym_map:
            return query_terms
        
        expanded = set(query_terms)
        
        for term in query_terms:
            if term in self.synonym_map.term_to_synonyms:
                expanded.update(self.synonym_map.term_to_synonyms[term])
            
            # Also check if term is a synonym of something else
            if term in self.synonym_map.synonym_to_canonical:
                canonical = self.synonym_map.synonym_to_canonical[term]
                expanded.add(canonical)
                if canonical in self.synonym_map.term_to_synonyms:
                    expanded.update(self.synonym_map.term_to_synonyms[canonical])
        
        return list(expanded)
    
    def _calculate_candidate_scores(self, expanded_terms: List[str], 
                                  original_terms: List[str]) -> Dict[str, float]:
        """Calculate relevance scores for candidate concepts."""
        candidate_scores = defaultdict(float)
        
        for term in expanded_terms:
            if term in self.text_index.term_to_concepts:
                # Calculate IDF (Inverse Document Frequency)
                df = self.text_index.document_frequencies[term]
                idf = math.log(self.text_index.total_documents / df) if df > 0 else 0
                
                # Boost score for original query terms
                term_boost = 2.0 if term in original_terms else 1.0
                
                for concept_id in self.text_index.term_to_concepts[term]:
                    # Calculate TF (Term Frequency)
                    tf = self.text_index.term_frequencies[concept_id].get(term, 0)
                    
                    # TF-IDF score with boost
                    score = tf * idf * term_boost
                    candidate_scores[concept_id] += score
        
        return dict(candidate_scores)
    
    def _apply_filters(self, candidate_scores: Dict[str, float], 
                      filters: Dict[str, Any]) -> Dict[str, float]:
        """Apply filters to candidate concepts."""
        filtered_scores = {}
        
        for concept_id, score in candidate_scores.items():
            concept = self.concepts_by_id[concept_id]
            
            # Apply filters
            include = True
            
            if 'taxonomy_source' in filters:
                if concept.taxonomy_source != filters['taxonomy_source']:
                    include = False
            
            if 'data_type' in filters:
                if concept.data_type != filters['data_type']:
                    include = False
            
            if 'period_type' in filters:
                if concept.period_type.value != filters['period_type']:
                    include = False
            
            if 'balance_type' in filters:
                expected_balance = filters['balance_type']
                if expected_balance is None:
                    if concept.balance_type is not None:
                        include = False
                else:
                    if concept.balance_type is None or concept.balance_type.value != expected_balance:
                        include = False
            
            if 'abstract' in filters:
                if concept.abstract != filters['abstract']:
                    include = False
            
            if include:
                filtered_scores[concept_id] = score
        
        return filtered_scores
    
    def _get_match_details(self, concept: Concept, 
                          expanded_terms: List[str]) -> Tuple[List[str], List[str]]:
        """Get details about which fields and terms matched."""
        matched_fields = []
        matched_terms = []
        
        text_fields = self._extract_text_fields(concept)
        
        for field_name, text in text_fields.items():
            field_terms = self._tokenize_and_normalize(text)
            field_matches = set(field_terms) & set(expanded_terms)
            
            if field_matches:
                matched_fields.append(field_name)
                matched_terms.extend(field_matches)
        
        return matched_fields, list(set(matched_terms))
    
    def _create_snippet(self, concept: Concept, query_terms: List[str]) -> str:
        """Create a search result snippet."""
        # Use standard label if available, otherwise use name
        snippet = concept.labels.get('standard', concept.name)
        
        # Add documentation snippet if available
        if concept.documentation:
            doc_words = concept.documentation.split()
            if len(doc_words) > 20:
                snippet += f" - {' '.join(doc_words[:20])}..."
            else:
                snippet += f" - {concept.documentation}"
        
        return snippet
    
    def _create_tfidf_vector(self, concept_id: str) -> List[float]:
        """Create a TF-IDF vector for a concept."""
        if concept_id not in self.text_index.concept_to_terms:
            return []
        
        # Get all unique terms in the corpus
        all_terms = sorted(self.text_index.term_to_concepts.keys())
        
        vector = []
        concept_terms = self.text_index.concept_to_terms[concept_id]
        
        for term in all_terms:
            if term in concept_terms:
                tf = self.text_index.term_frequencies[concept_id][term]
                df = self.text_index.document_frequencies[term]
                idf = math.log(self.text_index.total_documents / df) if df > 0 else 0
                tfidf = tf * idf
            else:
                tfidf = 0.0
            
            vector.append(tfidf)
        
        return vector
    
    def _build_category_index(self, concepts: List[Concept]) -> Dict[str, List[str]]:
        """Build an index by concept categories."""
        category_index = defaultdict(list)
        
        for concept in concepts:
            # Index by taxonomy source
            category_index[f"taxonomy:{concept.taxonomy_source}"].append(concept.id)
            
            # Index by data type
            category_index[f"data_type:{concept.data_type}"].append(concept.id)
            
            # Index by period type
            category_index[f"period_type:{concept.period_type.value}"].append(concept.id)
            
            # Index by balance type
            if concept.balance_type:
                category_index[f"balance_type:{concept.balance_type.value}"].append(concept.id)
            
            # Index by abstract/concrete
            category_index[f"abstract:{concept.abstract}"].append(concept.id)
        
        return dict(category_index)
    
    def _build_attribute_index(self, concepts: List[Concept]) -> Dict[str, Dict[str, List[str]]]:
        """Build an index by concept attributes."""
        attribute_index = {
            'by_first_letter': defaultdict(list),
            'by_length': defaultdict(list),
            'by_word_count': defaultdict(list)
        }
        
        for concept in concepts:
            # Index by first letter
            first_letter = concept.name[0].upper() if concept.name else 'Z'
            attribute_index['by_first_letter'][first_letter].append(concept.id)
            
            # Index by name length
            length_bucket = f"{len(concept.name) // 10 * 10}-{len(concept.name) // 10 * 10 + 9}"
            attribute_index['by_length'][length_bucket].append(concept.id)
            
            # Index by word count
            word_count = len(self._tokenize_and_normalize(concept.name))
            attribute_index['by_word_count'][str(word_count)].append(concept.id)
        
        return {k: dict(v) for k, v in attribute_index.items()}