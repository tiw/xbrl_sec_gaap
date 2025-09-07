"""Knowledge graph database for storing and querying taxonomy concepts and relationships."""

import json
import sqlite3
from typing import Dict, List, Optional, Set, Tuple, Any, Union
from pathlib import Path
from dataclasses import asdict
import networkx as nx
from contextlib import contextmanager

from ..models.base import Concept, Relationship, CalculationRule, HierarchyNode, RelationshipType
from ..core.logging_config import LoggerMixin
from ..core.exceptions import StorageError, ConceptNotFoundError


class KnowledgeGraphDB(LoggerMixin):
    """Knowledge graph database for taxonomy concepts and relationships."""
    
    def __init__(self, db_path: str = ":memory:"):
        """Initialize the knowledge graph database."""
        self.db_path = db_path
        self.connection: Optional[sqlite3.Connection] = None
        self._initialize_database()
    
    def _initialize_database(self) -> None:
        """Initialize the database schema."""
        try:
            self.connection = sqlite3.connect(self.db_path, check_same_thread=False)
            self.connection.row_factory = sqlite3.Row
            
            # Enable foreign keys
            self.connection.execute("PRAGMA foreign_keys = ON")
            
            # Create tables
            self._create_tables()
            
            self.logger.info(f"Initialized knowledge graph database at {self.db_path}")
            
        except Exception as e:
            raise StorageError(f"Failed to initialize database: {e}")
    
    def _create_tables(self) -> None:
        """Create database tables."""
        # Concepts table
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS concepts (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                namespace TEXT NOT NULL,
                data_type TEXT NOT NULL,
                period_type TEXT NOT NULL,
                balance_type TEXT,
                abstract BOOLEAN NOT NULL DEFAULT FALSE,
                nillable BOOLEAN NOT NULL DEFAULT TRUE,
                taxonomy_source TEXT NOT NULL,
                substitution_group TEXT,
                type_name TEXT,
                labels TEXT,  -- JSON
                documentation TEXT,
                concept_references TEXT,  -- JSON
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Relationships table
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS relationships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                from_concept TEXT NOT NULL,
                to_concept TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                role TEXT NOT NULL,
                order_value REAL DEFAULT 1.0,
                weight REAL,
                preferred_label TEXT,
                use_type TEXT DEFAULT 'optional',
                priority INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (from_concept) REFERENCES concepts (id),
                FOREIGN KEY (to_concept) REFERENCES concepts (id),
                UNIQUE(from_concept, to_concept, relationship_type, role)
            )
        """)
        
        # Calculation rules table
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS calculation_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                parent_concept TEXT NOT NULL,
                role TEXT NOT NULL,
                child_concepts TEXT NOT NULL,  -- JSON array
                weights TEXT NOT NULL,  -- JSON object
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (parent_concept) REFERENCES concepts (id),
                UNIQUE(parent_concept, role)
            )
        """)
        
        # Hierarchies table
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS hierarchies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                root_concept TEXT,
                hierarchy_data TEXT NOT NULL,  -- JSON
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (root_concept) REFERENCES concepts (id),
                UNIQUE(role)
            )
        """)
        
        # Create indexes
        self._create_indexes()
        
        self.connection.commit()
    
    def _create_indexes(self) -> None:
        """Create database indexes for performance."""
        indexes = [
            "CREATE INDEX IF NOT EXISTS idx_concepts_name ON concepts (name)",
            "CREATE INDEX IF NOT EXISTS idx_concepts_namespace ON concepts (namespace)",
            "CREATE INDEX IF NOT EXISTS idx_concepts_taxonomy_source ON concepts (taxonomy_source)",
            "CREATE INDEX IF NOT EXISTS idx_concepts_data_type ON concepts (data_type)",
            "CREATE INDEX IF NOT EXISTS idx_concepts_period_type ON concepts (period_type)",
            "CREATE INDEX IF NOT EXISTS idx_concepts_balance_type ON concepts (balance_type)",
            "CREATE INDEX IF NOT EXISTS idx_relationships_from ON relationships (from_concept)",
            "CREATE INDEX IF NOT EXISTS idx_relationships_to ON relationships (to_concept)",
            "CREATE INDEX IF NOT EXISTS idx_relationships_type ON relationships (relationship_type)",
            "CREATE INDEX IF NOT EXISTS idx_relationships_role ON relationships (role)",
            "CREATE INDEX IF NOT EXISTS idx_calculation_rules_parent ON calculation_rules (parent_concept)"
        ]
        
        for index_sql in indexes:
            self.connection.execute(index_sql)
    
    @contextmanager
    def transaction(self):
        """Context manager for database transactions."""
        try:
            yield self.connection
            self.connection.commit()
        except Exception as e:
            self.connection.rollback()
            raise StorageError(f"Transaction failed: {e}")
    
    def store_concepts(self, concepts: List[Concept]) -> bool:
        """Store concepts in the database."""
        try:
            with self.transaction():
                for concept in concepts:
                    self._store_concept(concept)
            
            self.logger.info(f"Stored {len(concepts)} concepts")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to store concepts: {e}")
            raise StorageError(f"Failed to store concepts: {e}")
    
    def store_relationships(self, relationships: List[Relationship]) -> bool:
        """Store relationships in the database."""
        try:
            with self.transaction():
                for relationship in relationships:
                    self._store_relationship(relationship)
            
            self.logger.info(f"Stored {len(relationships)} relationships")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to store relationships: {e}")
            raise StorageError(f"Failed to store relationships: {e}")
    
    def store_calculation_rules(self, rules: List[CalculationRule]) -> bool:
        """Store calculation rules in the database."""
        try:
            with self.transaction():
                for rule in rules:
                    self._store_calculation_rule(rule)
            
            self.logger.info(f"Stored {len(rules)} calculation rules")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to store calculation rules: {e}")
            raise StorageError(f"Failed to store calculation rules: {e}")
    
    def store_hierarchy(self, role: str, hierarchy: HierarchyNode) -> bool:
        """Store a hierarchy in the database."""
        try:
            hierarchy_data = self._serialize_hierarchy(hierarchy)
            root_concept_id = hierarchy.concept.id if hierarchy.concept else None
            
            with self.transaction():
                self.connection.execute("""
                    INSERT OR REPLACE INTO hierarchies 
                    (role, root_concept, hierarchy_data, updated_at)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                """, (role, root_concept_id, json.dumps(hierarchy_data)))
            
            self.logger.info(f"Stored hierarchy for role: {role}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to store hierarchy: {e}")
            raise StorageError(f"Failed to store hierarchy: {e}")
    
    def query_concept(self, concept_id: str) -> Optional[Concept]:
        """Query a specific concept by ID."""
        try:
            cursor = self.connection.execute(
                "SELECT * FROM concepts WHERE id = ?", (concept_id,)
            )
            row = cursor.fetchone()
            
            if row:
                return self._row_to_concept(row)
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to query concept {concept_id}: {e}")
            raise StorageError(f"Failed to query concept: {e}")
    
    def query_concepts(self, filters: Dict[str, Any] = None, 
                      limit: int = None, offset: int = 0) -> List[Concept]:
        """Query concepts with optional filters."""
        try:
            query = "SELECT * FROM concepts"
            params = []
            
            if filters:
                conditions = []
                for key, value in filters.items():
                    if key in ['name', 'namespace', 'data_type', 'period_type', 
                              'balance_type', 'taxonomy_source']:
                        if isinstance(value, str) and '%' in value:
                            conditions.append(f"{key} LIKE ?")
                        else:
                            conditions.append(f"{key} = ?")
                        params.append(value)
                    elif key == 'abstract':
                        conditions.append("abstract = ?")
                        params.append(1 if value else 0)
                
                if conditions:
                    query += " WHERE " + " AND ".join(conditions)
            
            query += " ORDER BY name"
            
            if limit:
                query += f" LIMIT {limit}"
                if offset:
                    query += f" OFFSET {offset}"
            
            cursor = self.connection.execute(query, params)
            rows = cursor.fetchall()
            
            return [self._row_to_concept(row) for row in rows]
            
        except Exception as e:
            self.logger.error(f"Failed to query concepts: {e}")
            raise StorageError(f"Failed to query concepts: {e}")
    
    def query_relationships(self, concept_id: str, 
                          relation_type: str = None) -> List[Relationship]:
        """Query relationships for a concept."""
        try:
            query = """
                SELECT * FROM relationships 
                WHERE from_concept = ? OR to_concept = ?
            """
            params = [concept_id, concept_id]
            
            if relation_type:
                query += " AND relationship_type = ?"
                params.append(relation_type)
            
            query += " ORDER BY order_value, priority"
            
            cursor = self.connection.execute(query, params)
            rows = cursor.fetchall()
            
            return [self._row_to_relationship(row) for row in rows]
            
        except Exception as e:
            self.logger.error(f"Failed to query relationships: {e}")
            raise StorageError(f"Failed to query relationships: {e}")
    
    def traverse_hierarchy(self, root_concept: str, depth: int = None) -> Dict[str, Any]:
        """Traverse hierarchy starting from a root concept."""
        try:
            # Find hierarchies containing this concept
            cursor = self.connection.execute("""
                SELECT role, hierarchy_data FROM hierarchies 
                WHERE root_concept = ? OR hierarchy_data LIKE ?
            """, (root_concept, f'%{root_concept}%'))
            
            results = []
            for row in cursor.fetchall():
                role = row['role']
                hierarchy_data = json.loads(row['hierarchy_data'])
                
                # Find the node in the hierarchy
                node = self._find_node_in_hierarchy(hierarchy_data, root_concept)
                if node:
                    traversal_result = self._traverse_node(node, depth or float('inf'), 0)
                    results.append({
                        'role': role,
                        'traversal': traversal_result
                    })
            
            return {
                'concept_id': root_concept,
                'hierarchies': results
            }
            
        except Exception as e:
            self.logger.error(f"Failed to traverse hierarchy: {e}")
            raise StorageError(f"Failed to traverse hierarchy: {e}")
    
    def get_calculation_chain(self, concept_id: str) -> List[CalculationRule]:
        """Get calculation rules involving a concept."""
        try:
            # Find rules where concept is parent
            cursor = self.connection.execute(
                "SELECT * FROM calculation_rules WHERE parent_concept = ?",
                (concept_id,)
            )
            rules = [self._row_to_calculation_rule(row) for row in cursor.fetchall()]
            
            # Find rules where concept is child
            cursor = self.connection.execute(
                "SELECT * FROM calculation_rules WHERE child_concepts LIKE ?",
                (f'%{concept_id}%',)
            )
            
            for row in cursor.fetchall():
                rule = self._row_to_calculation_rule(row)
                if concept_id in rule.child_concepts:
                    rules.append(rule)
            
            return rules
            
        except Exception as e:
            self.logger.error(f"Failed to get calculation chain: {e}")
            raise StorageError(f"Failed to get calculation chain: {e}")
    
    def search_concepts_by_text(self, search_text: str, limit: int = 20) -> List[Concept]:
        """Search concepts by text in name, labels, or documentation."""
        try:
            query = """
                SELECT * FROM concepts 
                WHERE name LIKE ? 
                   OR labels LIKE ? 
                   OR documentation LIKE ?
                ORDER BY 
                    CASE 
                        WHEN name LIKE ? THEN 1
                        WHEN labels LIKE ? THEN 2
                        ELSE 3
                    END,
                    name
                LIMIT ?
            """
            
            search_pattern = f"%{search_text}%"
            name_pattern = f"%{search_text}%"
            
            cursor = self.connection.execute(query, [
                search_pattern, search_pattern, search_pattern,
                name_pattern, name_pattern, limit
            ])
            
            rows = cursor.fetchall()
            return [self._row_to_concept(row) for row in rows]
            
        except Exception as e:
            self.logger.error(f"Failed to search concepts: {e}")
            raise StorageError(f"Failed to search concepts: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics."""
        try:
            stats = {}
            
            # Concept statistics
            cursor = self.connection.execute("SELECT COUNT(*) FROM concepts")
            stats['total_concepts'] = cursor.fetchone()[0]
            
            cursor = self.connection.execute("""
                SELECT taxonomy_source, COUNT(*) 
                FROM concepts 
                GROUP BY taxonomy_source
            """)
            stats['concepts_by_taxonomy'] = dict(cursor.fetchall())
            
            cursor = self.connection.execute("""
                SELECT data_type, COUNT(*) 
                FROM concepts 
                GROUP BY data_type
            """)
            stats['concepts_by_data_type'] = dict(cursor.fetchall())
            
            # Relationship statistics
            cursor = self.connection.execute("SELECT COUNT(*) FROM relationships")
            stats['total_relationships'] = cursor.fetchone()[0]
            
            cursor = self.connection.execute("""
                SELECT relationship_type, COUNT(*) 
                FROM relationships 
                GROUP BY relationship_type
            """)
            stats['relationships_by_type'] = dict(cursor.fetchall())
            
            # Calculation rule statistics
            cursor = self.connection.execute("SELECT COUNT(*) FROM calculation_rules")
            stats['total_calculation_rules'] = cursor.fetchone()[0]
            
            # Hierarchy statistics
            cursor = self.connection.execute("SELECT COUNT(*) FROM hierarchies")
            stats['total_hierarchies'] = cursor.fetchone()[0]
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Failed to get statistics: {e}")
            raise StorageError(f"Failed to get statistics: {e}")
    
    def close(self) -> None:
        """Close the database connection."""
        if self.connection:
            self.connection.close()
            self.connection = None
            self.logger.info("Closed database connection")
    
    def get_all_relationships(self, filters: Optional[Dict[str, Any]] = None, 
                            taxonomy_sources: Optional[List[str]] = None) -> List[Relationship]:
        """Get all relationships with optional filters."""
        try:
            query = """
                SELECT r.* FROM relationships r
                JOIN concepts c1 ON r.from_concept = c1.id
                JOIN concepts c2 ON r.to_concept = c2.id
                WHERE 1=1
            """
            params = []
            
            if taxonomy_sources:
                placeholders = ','.join(['?' for _ in taxonomy_sources])
                query += f" AND (c1.taxonomy_source IN ({placeholders}) OR c2.taxonomy_source IN ({placeholders}))"
                params.extend(taxonomy_sources)
                params.extend(taxonomy_sources)
            
            if filters:
                if 'relationship_type' in filters:
                    query += " AND r.relationship_type = ?"
                    params.append(filters['relationship_type'])
                if 'role' in filters:
                    query += " AND r.role = ?"
                    params.append(filters['role'])
            
            cursor = self.connection.execute(query, params)
            rows = cursor.fetchall()
            
            return [self._row_to_relationship(row) for row in rows]
            
        except Exception as e:
            raise StorageError(f"Failed to get all relationships: {e}")
    
    def get_all_calculation_rules(self, taxonomy_sources: Optional[List[str]] = None) -> List[CalculationRule]:
        """Get all calculation rules with optional taxonomy source filter."""
        try:
            if taxonomy_sources:
                placeholders = ','.join(['?' for _ in taxonomy_sources])
                query = f"""
                    SELECT DISTINCT cr.* FROM calculation_rules cr
                    JOIN concepts c ON cr.parent_concept = c.id
                    WHERE c.taxonomy_source IN ({placeholders})
                """
                cursor = self.connection.execute(query, taxonomy_sources)
            else:
                query = "SELECT * FROM calculation_rules"
                cursor = self.connection.execute(query)
            
            rows = cursor.fetchall()
            return [self._row_to_calculation_rule(row) for row in rows]
            
        except Exception as e:
            raise StorageError(f"Failed to get all calculation rules: {e}")
    
    def count_concepts(self, filters: Optional[Dict[str, Any]] = None) -> int:
        """Count concepts matching filters."""
        try:
            query = "SELECT COUNT(*) FROM concepts WHERE 1=1"
            params = []
            
            if filters:
                if 'taxonomy_source' in filters:
                    if isinstance(filters['taxonomy_source'], list):
                        placeholders = ','.join(['?' for _ in filters['taxonomy_source']])
                        query += f" AND taxonomy_source IN ({placeholders})"
                        params.extend(filters['taxonomy_source'])
                    else:
                        query += " AND taxonomy_source = ?"
                        params.append(filters['taxonomy_source'])
                
                if 'data_type' in filters:
                    query += " AND data_type = ?"
                    params.append(filters['data_type'])
                
                if 'period_type' in filters:
                    query += " AND period_type = ?"
                    params.append(filters['period_type'])
                
                if 'balance_type' in filters:
                    query += " AND balance_type = ?"
                    params.append(filters['balance_type'])
                
                if 'abstract' in filters:
                    query += " AND abstract = ?"
                    params.append(filters['abstract'])
                
                if 'name' in filters:
                    query += " AND name LIKE ?"
                    params.append(f"%{filters['name']}%")
            
            cursor = self.connection.execute(query, params)
            return cursor.fetchone()[0]
            
        except Exception as e:
            raise StorageError(f"Failed to count concepts: {e}")
    
    def count_relationships(self, filters: Optional[Dict[str, Any]] = None, 
                          taxonomy_sources: Optional[List[str]] = None) -> int:
        """Count relationships matching filters."""
        try:
            query = """
                SELECT COUNT(*) FROM relationships r
                JOIN concepts c1 ON r.from_concept = c1.id
                JOIN concepts c2 ON r.to_concept = c2.id
                WHERE 1=1
            """
            params = []
            
            if taxonomy_sources:
                placeholders = ','.join(['?' for _ in taxonomy_sources])
                query += f" AND (c1.taxonomy_source IN ({placeholders}) OR c2.taxonomy_source IN ({placeholders}))"
                params.extend(taxonomy_sources)
                params.extend(taxonomy_sources)
            
            if filters:
                if 'relationship_type' in filters:
                    query += " AND r.relationship_type = ?"
                    params.append(filters['relationship_type'])
                if 'role' in filters:
                    query += " AND r.role = ?"
                    params.append(filters['role'])
            
            cursor = self.connection.execute(query, params)
            return cursor.fetchone()[0]
            
        except Exception as e:
            raise StorageError(f"Failed to count relationships: {e}")
    
    def count_calculation_rules(self, taxonomy_sources: Optional[List[str]] = None) -> int:
        """Count calculation rules."""
        try:
            if taxonomy_sources:
                placeholders = ','.join(['?' for _ in taxonomy_sources])
                query = f"""
                    SELECT COUNT(DISTINCT cr.parent_concept) FROM calculation_rules cr
                    JOIN concepts c ON cr.parent_concept = c.id
                    WHERE c.taxonomy_source IN ({placeholders})
                """
                cursor = self.connection.execute(query, taxonomy_sources)
            else:
                query = "SELECT COUNT(*) FROM calculation_rules"
                cursor = self.connection.execute(query)
            
            return cursor.fetchone()[0]
            
        except Exception as e:
            raise StorageError(f"Failed to count calculation rules: {e}")
    
    def _store_concept(self, concept: Concept) -> None:
        """Store a single concept."""
        labels_json = json.dumps(concept.labels) if concept.labels else None
        references_json = json.dumps([asdict(ref) for ref in concept.references]) if concept.references else None
        
        self.connection.execute("""
            INSERT OR REPLACE INTO concepts 
            (id, name, namespace, data_type, period_type, balance_type, 
             abstract, nillable, taxonomy_source, substitution_group, type_name,
             labels, documentation, concept_references, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            concept.id, concept.name, concept.namespace, concept.data_type,
            concept.period_type.value, concept.balance_type.value if concept.balance_type else None,
            concept.abstract, concept.nillable, concept.taxonomy_source,
            concept.substitution_group, concept.type_name,
            labels_json, concept.documentation, references_json
        ))
    
    def _store_relationship(self, relationship: Relationship) -> None:
        """Store a single relationship."""
        self.connection.execute("""
            INSERT OR REPLACE INTO relationships 
            (from_concept, to_concept, relationship_type, role, order_value,
             weight, preferred_label, use_type, priority)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            relationship.from_concept, relationship.to_concept,
            relationship.relationship_type.value, relationship.role,
            relationship.order, relationship.weight,
            relationship.preferred_label, relationship.use, relationship.priority
        ))
    
    def _store_calculation_rule(self, rule: CalculationRule) -> None:
        """Store a single calculation rule."""
        child_concepts_json = json.dumps(rule.child_concepts)
        weights_json = json.dumps(rule.weights)
        
        self.connection.execute("""
            INSERT OR REPLACE INTO calculation_rules 
            (parent_concept, role, child_concepts, weights)
            VALUES (?, ?, ?, ?)
        """, (rule.parent_concept, rule.role, child_concepts_json, weights_json))
    
    def _row_to_concept(self, row: sqlite3.Row) -> Concept:
        """Convert database row to Concept object."""
        from ..models.base import PeriodType, BalanceType, Reference
        
        labels = json.loads(row['labels']) if row['labels'] else {}
        references = []
        if row['concept_references']:
            ref_data = json.loads(row['concept_references'])
            references = [Reference(**ref) for ref in ref_data]
        
        return Concept(
            id=row['id'],
            name=row['name'],
            namespace=row['namespace'],
            data_type=row['data_type'],
            period_type=PeriodType(row['period_type']),
            balance_type=BalanceType(row['balance_type']) if row['balance_type'] else None,
            abstract=bool(row['abstract']),
            nillable=bool(row['nillable']),
            taxonomy_source=row['taxonomy_source'],
            substitution_group=row['substitution_group'],
            type_name=row['type_name'],
            labels=labels,
            documentation=row['documentation'],
            references=references
        )
    
    def _row_to_relationship(self, row: sqlite3.Row) -> Relationship:
        """Convert database row to Relationship object."""
        return Relationship(
            from_concept=row['from_concept'],
            to_concept=row['to_concept'],
            relationship_type=RelationshipType(row['relationship_type']),
            role=row['role'],
            order=row['order_value'],
            weight=row['weight'],
            preferred_label=row['preferred_label'],
            use=row['use_type'],
            priority=row['priority']
        )
    
    def _row_to_calculation_rule(self, row: sqlite3.Row) -> CalculationRule:
        """Convert database row to CalculationRule object."""
        child_concepts = json.loads(row['child_concepts'])
        weights = json.loads(row['weights'])
        
        return CalculationRule(
            parent_concept=row['parent_concept'],
            child_concepts=child_concepts,
            weights=weights,
            role=row['role']
        )
    
    def _serialize_hierarchy(self, node: HierarchyNode) -> Dict[str, Any]:
        """Serialize hierarchy node to dictionary."""
        result = {
            'level': node.level,
            'order': node.order,
            'concept_id': node.concept.id if node.concept else None,
            'children': [self._serialize_hierarchy(child) for child in node.children]
        }
        return result
    
    def _find_node_in_hierarchy(self, hierarchy_data: Dict[str, Any], concept_id: str) -> Optional[Dict[str, Any]]:
        """Find a node in hierarchy data."""
        if hierarchy_data.get('concept_id') == concept_id:
            return hierarchy_data
        
        for child in hierarchy_data.get('children', []):
            result = self._find_node_in_hierarchy(child, concept_id)
            if result:
                return result
        
        return None
    
    def _traverse_node(self, node: Dict[str, Any], max_depth: int, current_depth: int) -> Dict[str, Any]:
        """Traverse a node up to max depth."""
        result = {
            'concept_id': node.get('concept_id'),
            'level': node.get('level'),
            'order': node.get('order'),
            'children': []
        }
        
        if current_depth < max_depth:
            for child in node.get('children', []):
                child_result = self._traverse_node(child, max_depth, current_depth + 1)
                result['children'].append(child_result)
        
        return result