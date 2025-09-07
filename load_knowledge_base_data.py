#!/usr/bin/env python3
"""Load knowledge base data into the taxonomy database."""

import json
import sqlite3
from pathlib import Path
from typing import Dict, Any
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_tables(conn: sqlite3.Connection):
    """Create necessary database tables."""
    
    # Create concepts table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS concepts (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            namespace TEXT,
            data_type TEXT,
            period_type TEXT,
            balance_type TEXT,
            abstract BOOLEAN,
            nillable BOOLEAN,
            taxonomy_source TEXT,
            substitution_group TEXT,
            type_name TEXT,
            labels TEXT,  -- JSON string
            documentation TEXT,
            concept_references TEXT  -- JSON string
        )
    """)
    
    # Create relationships table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS relationships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_concept TEXT,
            to_concept TEXT,
            relationship_type TEXT,
            role TEXT,
            order_value INTEGER,
            weight REAL,
            preferred_label TEXT,
            use_value TEXT,
            priority INTEGER
        )
    """)
    
    # Create calculation_rules table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS calculation_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            parent_concept TEXT,
            child_concept TEXT,
            weight REAL,
            role TEXT,
            order_value INTEGER
        )
    """)
    
    conn.commit()
    logger.info("Database tables created successfully")


def load_taxonomy_data(conn: sqlite3.Connection, taxonomy_file: Path, taxonomy_name: str):
    """Load taxonomy data from JSON file into database."""
    
    logger.info(f"Loading {taxonomy_name} data from {taxonomy_file}")
    
    with open(taxonomy_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Load concepts
    concepts_data = data.get('concepts', {})
    concept_count = 0
    
    for concept_id, concept_info in concepts_data.items():
        try:
            # Prepare concept data
            labels_json = json.dumps(concept_info.get('labels', {}))
            references_json = json.dumps(concept_info.get('references', []))
            
            conn.execute("""
                INSERT OR REPLACE INTO concepts (
                    id, name, namespace, data_type, period_type, balance_type,
                    abstract, nillable, taxonomy_source, substitution_group,
                    type_name, labels, documentation, concept_references
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                concept_id,
                concept_info.get('name', concept_id),
                concept_info.get('namespace', data.get('namespace')),
                concept_info.get('type', 'string'),
                concept_info.get('period_type', 'instant'),
                concept_info.get('balance', None),
                concept_info.get('abstract', False),
                concept_info.get('nillable', True),
                taxonomy_name,
                concept_info.get('substitution_group', None),
                concept_info.get('type_name', None),
                labels_json,
                concept_info.get('documentation', ''),
                references_json
            ))
            concept_count += 1
            
        except Exception as e:
            logger.error(f"Error loading concept {concept_id}: {e}")
    
    logger.info(f"Loaded {concept_count} concepts from {taxonomy_name}")
    
    # Load relationships
    relationships_data = data.get('relationships', {})
    relationship_count = 0
    
    for role, role_relationships in relationships_data.items():
        for rel_type, relations in role_relationships.items():
            for relation in relations:
                try:
                    conn.execute("""
                        INSERT INTO relationships (
                            from_concept, to_concept, relationship_type, role,
                            order_value, weight, preferred_label, use_value, priority
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        relation.get('from'),
                        relation.get('to'),
                        rel_type,
                        role,
                        relation.get('order', 0),
                        relation.get('weight', 1.0),
                        relation.get('preferredLabel', None),
                        relation.get('use', None),
                        relation.get('priority', 0)
                    ))
                    relationship_count += 1
                    
                except Exception as e:
                    logger.error(f"Error loading relationship: {e}")
    
    logger.info(f"Loaded {relationship_count} relationships from {taxonomy_name}")
    
    # Load calculation rules
    calculations_data = data.get('calculations', {})
    calculation_count = 0
    
    for role, calculations in calculations_data.items():
        for calc in calculations:
            try:
                parent = calc.get('parent')
                for child_info in calc.get('children', []):
                    conn.execute("""
                        INSERT INTO calculation_rules (
                            parent_concept, child_concept, weight, role, order_value
                        ) VALUES (?, ?, ?, ?, ?)
                    """, (
                        parent,
                        child_info.get('concept'),
                        child_info.get('weight', 1.0),
                        role,
                        child_info.get('order', 0)
                    ))
                    calculation_count += 1
                    
            except Exception as e:
                logger.error(f"Error loading calculation: {e}")
    
    logger.info(f"Loaded {calculation_count} calculation rules from {taxonomy_name}")
    conn.commit()


def create_sample_data(conn: sqlite3.Connection):
    """Create sample data for testing if no real data is available."""
    
    logger.info("Creating sample data for testing")
    
    # Sample concepts
    sample_concepts = [
        {
            'id': 'gaap:Assets',
            'name': 'Assets',
            'namespace': 'http://fasb.org/us-gaap/2025',
            'data_type': 'monetary',
            'period_type': 'instant',
            'balance_type': 'debit',
            'abstract': False,
            'taxonomy_source': 'us-gaap-2025',
            'labels': {'standard': 'Assets', 'terse': 'Assets'},
            'documentation': 'Sum of the carrying amounts as of the balance sheet date of all assets that are recognized.'
        },
        {
            'id': 'gaap:CurrentAssets',
            'name': 'Current Assets',
            'namespace': 'http://fasb.org/us-gaap/2025',
            'data_type': 'monetary',
            'period_type': 'instant',
            'balance_type': 'debit',
            'abstract': False,
            'taxonomy_source': 'us-gaap-2025',
            'labels': {'standard': 'Current Assets', 'terse': 'Current Assets'},
            'documentation': 'Sum of the carrying amounts of assets that are expected to be realized in cash, sold, or consumed within one year.'
        },
        {
            'id': 'gaap:NoncurrentAssets',
            'name': 'Noncurrent Assets',
            'namespace': 'http://fasb.org/us-gaap/2025',
            'data_type': 'monetary',
            'period_type': 'instant',
            'balance_type': 'debit',
            'abstract': False,
            'taxonomy_source': 'us-gaap-2025',
            'labels': {'standard': 'Noncurrent Assets', 'terse': 'Noncurrent Assets'},
            'documentation': 'Sum of the carrying amounts of assets that are not expected to be realized in cash, sold, or consumed within one year.'
        },
        {
            'id': 'gaap:Revenue',
            'name': 'Revenue',
            'namespace': 'http://fasb.org/us-gaap/2025',
            'data_type': 'monetary',
            'period_type': 'duration',
            'balance_type': 'credit',
            'abstract': False,
            'taxonomy_source': 'us-gaap-2025',
            'labels': {'standard': 'Revenue', 'terse': 'Revenue'},
            'documentation': 'Amount of revenue recognized from goods sold, services rendered, insurance premiums, or other activities.'
        },
        {
            'id': 'gaap:Revenues',
            'name': 'Revenues',
            'namespace': 'http://fasb.org/us-gaap/2025',
            'data_type': 'monetary',
            'period_type': 'duration',
            'balance_type': 'credit',
            'abstract': False,
            'taxonomy_source': 'us-gaap-2025',
            'labels': {'standard': 'Revenues', 'terse': 'Revenues'},
            'documentation': 'Total amount of revenue recognized from all sources.'
        }
    ]
    
    for concept in sample_concepts:
        labels_json = json.dumps(concept['labels'])
        
        conn.execute("""
            INSERT OR REPLACE INTO concepts (
                id, name, namespace, data_type, period_type, balance_type,
                abstract, nillable, taxonomy_source, substitution_group,
                type_name, labels, documentation, concept_references
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            concept['id'],
            concept['name'],
            concept['namespace'],
            concept['data_type'],
            concept['period_type'],
            concept['balance_type'],
            concept['abstract'],
            True,  # nillable
            concept['taxonomy_source'],
            None,  # substitution_group
            None,  # type_name
            labels_json,
            concept['documentation'],
            '[]'  # references
        ))
    
    # Sample relationships
    sample_relationships = [
        {
            'from_concept': 'gaap:Assets',
            'to_concept': 'gaap:CurrentAssets',
            'relationship_type': 'summation-item',
            'role': 'http://www.xbrl.org/2003/role/link',
            'weight': 1.0
        },
        {
            'from_concept': 'gaap:Assets',
            'to_concept': 'gaap:NoncurrentAssets',
            'relationship_type': 'summation-item',
            'role': 'http://www.xbrl.org/2003/role/link',
            'weight': 1.0
        }
    ]
    
    for rel in sample_relationships:
        conn.execute("""
            INSERT INTO relationships (
                from_concept, to_concept, relationship_type, role,
                order_value, weight, preferred_label, use_value, priority
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            rel['from_concept'],
            rel['to_concept'],
            rel['relationship_type'],
            rel['role'],
            0,  # order_value
            rel['weight'],
            None,  # preferred_label
            None,  # use_value
            0   # priority
        ))
    
    # Sample calculation rules
    conn.execute("""
        INSERT INTO calculation_rules (
            parent_concept, child_concept, weight, role, order_value
        ) VALUES (?, ?, ?, ?, ?)
    """, (
        'gaap:Assets',
        'gaap:CurrentAssets',
        1.0,
        'http://www.xbrl.org/2003/role/link',
        1
    ))
    
    conn.execute("""
        INSERT INTO calculation_rules (
            parent_concept, child_concept, weight, role, order_value
        ) VALUES (?, ?, ?, ?, ?)
    """, (
        'gaap:Assets',
        'gaap:NoncurrentAssets',
        1.0,
        'http://www.xbrl.org/2003/role/link',
        2
    ))
    
    conn.commit()
    logger.info("Sample data created successfully")


def main():
    """Main function to load data."""
    
    # Database file
    db_file = Path("taxonomy.db")
    
    # Connect to database
    conn = sqlite3.connect(str(db_file))
    
    try:
        # Create tables
        create_tables(conn)
        
        # Check if knowledge base files exist
        kb_dir = Path("knowledge_base")
        us_gaap_file = kb_dir / "us-gaap-2025.json"
        srt_file = kb_dir / "srt-2025.json"
        
        if us_gaap_file.exists():
            logger.info("Loading US-GAAP data from knowledge base")
            load_taxonomy_data(conn, us_gaap_file, "us-gaap-2025")
        else:
            logger.warning(f"US-GAAP file not found: {us_gaap_file}")
        
        if srt_file.exists():
            logger.info("Loading SRT data from knowledge base")
            load_taxonomy_data(conn, srt_file, "srt-2025")
        else:
            logger.warning(f"SRT file not found: {srt_file}")
        
        # If no real data was loaded, create sample data
        cursor = conn.execute("SELECT COUNT(*) FROM concepts")
        concept_count = cursor.fetchone()[0]
        
        if concept_count == 0:
            logger.info("No real data found, creating sample data")
            create_sample_data(conn)
        
        # Final statistics
        cursor = conn.execute("SELECT COUNT(*) FROM concepts")
        concept_count = cursor.fetchone()[0]
        
        cursor = conn.execute("SELECT COUNT(*) FROM relationships")
        relationship_count = cursor.fetchone()[0]
        
        cursor = conn.execute("SELECT COUNT(*) FROM calculation_rules")
        calculation_count = cursor.fetchone()[0]
        
        logger.info(f"Data loading completed:")
        logger.info(f"  Concepts: {concept_count}")
        logger.info(f"  Relationships: {relationship_count}")
        logger.info(f"  Calculation rules: {calculation_count}")
        
    except Exception as e:
        logger.error(f"Error loading data: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()