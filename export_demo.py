#!/usr/bin/env python3
"""Demo script for export functionality."""

import asyncio
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock

from taxonomy_kb.core.export_manager import ExportManager, ExportRequest, ExportFormat
from taxonomy_kb.models.base import Concept, Relationship, CalculationRule, PeriodType, BalanceType, RelationshipType


def create_sample_data():
    """Create sample data for testing."""
    concepts = [
        Concept(
            id="gaap:Assets",
            name="Assets",
            namespace="http://fasb.org/us-gaap/2025",
            data_type="monetary",
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            abstract=False,
            taxonomy_source="GAAP",
            labels={"standard": "Assets", "terse": "Assets"},
            documentation="Sum of the carrying amounts of all assets"
        ),
        Concept(
            id="gaap:Liabilities",
            name="Liabilities",
            namespace="http://fasb.org/us-gaap/2025",
            data_type="monetary",
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.CREDIT,
            abstract=False,
            taxonomy_source="GAAP",
            labels={"standard": "Liabilities", "terse": "Liabilities"},
            documentation="Sum of the carrying amounts of all liabilities"
        ),
        Concept(
            id="gaap:Equity",
            name="Stockholders Equity",
            namespace="http://fasb.org/us-gaap/2025",
            data_type="monetary",
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.CREDIT,
            abstract=False,
            taxonomy_source="GAAP",
            labels={"standard": "Stockholders' Equity", "terse": "Equity"}
        )
    ]
    
    relationships = [
        Relationship(
            from_concept="gaap:BalanceSheet",
            to_concept="gaap:Assets",
            relationship_type=RelationshipType.PARENT_CHILD,
            role="http://www.xbrl.org/2003/role/link",
            order=1.0
        ),
        Relationship(
            from_concept="gaap:BalanceSheet",
            to_concept="gaap:Liabilities",
            relationship_type=RelationshipType.PARENT_CHILD,
            role="http://www.xbrl.org/2003/role/link",
            order=2.0
        ),
        Relationship(
            from_concept="gaap:BalanceSheet",
            to_concept="gaap:Equity",
            relationship_type=RelationshipType.PARENT_CHILD,
            role="http://www.xbrl.org/2003/role/link",
            order=3.0
        )
    ]
    
    calculation_rules = [
        CalculationRule(
            parent_concept="gaap:Assets",
            child_concepts=["gaap:CurrentAssets", "gaap:NoncurrentAssets"],
            weights={"gaap:CurrentAssets": 1.0, "gaap:NoncurrentAssets": 1.0},
            role="http://www.xbrl.org/2003/role/link"
        )
    ]
    
    return concepts, relationships, calculation_rules


def create_mock_db(concepts, relationships, calculation_rules):
    """Create a mock database with sample data."""
    db = Mock()
    db.query_concepts.return_value = concepts
    db.get_all_relationships.return_value = relationships
    db.get_all_calculation_rules.return_value = calculation_rules
    db.count_concepts.return_value = len(concepts)
    db.count_relationships.return_value = len(relationships)
    db.count_calculation_rules.return_value = len(calculation_rules)
    return db


async def demo_json_export():
    """Demo JSON export functionality."""
    print("=== JSON Export Demo ===")
    
    # Create sample data
    concepts, relationships, calculation_rules = create_sample_data()
    
    # Create mock database
    mock_db = create_mock_db(concepts, relationships, calculation_rules)
    
    # Create temporary directory for exports
    temp_dir = tempfile.mkdtemp()
    print(f"Export directory: {temp_dir}")
    
    try:
        # Create export manager
        export_manager = ExportManager(mock_db, temp_dir)
        
        # Create export request
        request = ExportRequest(
            format=ExportFormat.JSON,
            include_concepts=True,
            include_relationships=True,
            include_calculations=True,
            compress=True,
            taxonomy_sources=["GAAP"]
        )
        
        # Create export task
        task_id = await export_manager.create_export_task(request)
        print(f"Created export task: {task_id}")
        
        # Wait for completion
        max_wait = 10  # seconds
        waited = 0
        while waited < max_wait:
            task = await export_manager.get_task_status(task_id)
            print(f"Task status: {task.status.value}, Progress: {task.progress:.1f}%")
            
            if task.status.value in ['completed', 'failed']:
                break
            
            await asyncio.sleep(0.5)
            waited += 0.5
        
        # Check final status
        task = await export_manager.get_task_status(task_id)
        if task.status.value == 'completed':
            print(f"✅ Export completed successfully!")
            print(f"File: {task.file_path}")
            print(f"Size: {task.file_size} bytes")
            print(f"Checksum: {task.checksum}")
            
            # Validate integrity
            validation = await export_manager.validate_export_integrity(task_id)
            print(f"Integrity check: {'✅ Valid' if validation['valid'] else '❌ Invalid'}")
            
            # Show file contents (first few lines)
            if task.file_path and Path(task.file_path).exists():
                print("\n--- File Contents (preview) ---")
                if task.file_path.endswith('.zip'):
                    print("(Compressed file - cannot preview)")
                else:
                    with open(task.file_path, 'r') as f:
                        lines = f.readlines()[:10]
                        for line in lines:
                            print(line.rstrip())
                    if len(lines) == 10:
                        print("... (truncated)")
        else:
            print(f"❌ Export failed: {task.error_message}")
    
    finally:
        # Cleanup
        shutil.rmtree(temp_dir)
        print(f"Cleaned up temporary directory: {temp_dir}")


async def demo_csv_export():
    """Demo CSV export functionality."""
    print("\n=== CSV Export Demo ===")
    
    # Create sample data
    concepts, relationships, calculation_rules = create_sample_data()
    
    # Create mock database
    mock_db = create_mock_db(concepts, relationships, calculation_rules)
    
    # Create temporary directory for exports
    temp_dir = tempfile.mkdtemp()
    print(f"Export directory: {temp_dir}")
    
    try:
        # Create export manager
        export_manager = ExportManager(mock_db, temp_dir)
        
        # Create export request
        request = ExportRequest(
            format=ExportFormat.CSV,
            include_concepts=True,
            include_relationships=True,
            include_calculations=False,
            compress=False,
            taxonomy_sources=["GAAP"]
        )
        
        # Create export task
        task_id = await export_manager.create_export_task(request)
        print(f"Created export task: {task_id}")
        
        # Wait for completion
        max_wait = 10  # seconds
        waited = 0
        while waited < max_wait:
            task = await export_manager.get_task_status(task_id)
            print(f"Task status: {task.status.value}, Progress: {task.progress:.1f}%")
            
            if task.status.value in ['completed', 'failed']:
                break
            
            await asyncio.sleep(0.5)
            waited += 0.5
        
        # Check final status
        task = await export_manager.get_task_status(task_id)
        if task.status.value == 'completed':
            print(f"✅ Export completed successfully!")
            print(f"File: {task.file_path}")
            print(f"Size: {task.file_size} bytes")
        else:
            print(f"❌ Export failed: {task.error_message}")
    
    finally:
        # Cleanup
        shutil.rmtree(temp_dir)
        print(f"Cleaned up temporary directory: {temp_dir}")


async def demo_bulk_export():
    """Demo bulk export functionality."""
    print("\n=== Bulk Export Demo ===")
    
    # Create sample data
    concepts, relationships, calculation_rules = create_sample_data()
    
    # Create mock database
    mock_db = create_mock_db(concepts, relationships, calculation_rules)
    
    # Create temporary directory for exports
    temp_dir = tempfile.mkdtemp()
    print(f"Export directory: {temp_dir}")
    
    try:
        # Create export manager
        export_manager = ExportManager(mock_db, temp_dir)
        
        # Create multiple export requests
        requests = [
            ExportRequest(
                format=ExportFormat.JSON,
                include_concepts=True,
                include_relationships=False,
                taxonomy_sources=["GAAP"]
            ),
            ExportRequest(
                format=ExportFormat.CSV,
                include_concepts=False,
                include_relationships=True,
                taxonomy_sources=["GAAP"]
            )
        ]
        
        # Create export tasks
        task_ids = []
        for i, request in enumerate(requests):
            task_id = await export_manager.create_export_task(request)
            task_ids.append(task_id)
            print(f"Created export task {i+1}: {task_id}")
        
        # Wait for all tasks to complete
        print("Waiting for all tasks to complete...")
        max_wait = 15  # seconds
        waited = 0
        
        while waited < max_wait:
            all_done = True
            for task_id in task_ids:
                task = await export_manager.get_task_status(task_id)
                if task.status.value not in ['completed', 'failed']:
                    all_done = False
                    break
            
            if all_done:
                break
            
            await asyncio.sleep(1)
            waited += 1
        
        # Check final status of all tasks
        print("\n--- Final Results ---")
        for i, task_id in enumerate(task_ids):
            task = await export_manager.get_task_status(task_id)
            status_icon = "✅" if task.status.value == 'completed' else "❌"
            print(f"Task {i+1}: {status_icon} {task.status.value}")
            if task.status.value == 'completed':
                print(f"  File: {Path(task.file_path).name}")
                print(f"  Size: {task.file_size} bytes")
    
    finally:
        # Cleanup
        shutil.rmtree(temp_dir)
        print(f"Cleaned up temporary directory: {temp_dir}")


async def main():
    """Run all export demos."""
    print("🚀 Taxonomy Knowledge Base Export Demo")
    print("=" * 50)
    
    try:
        await demo_json_export()
        await demo_csv_export()
        await demo_bulk_export()
        
        print("\n🎉 All demos completed successfully!")
        
    except Exception as e:
        print(f"❌ Demo failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())