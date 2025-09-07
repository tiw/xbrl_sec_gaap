#!/usr/bin/env python3
"""
Demonstration script for taxonomy version management functionality.

This script demonstrates the key features implemented in task 7:
- Version detection and change tracking
- Version snapshot creation
- Version comparison
- Update notifications
- Rollback functionality
"""

import tempfile
import shutil
from pathlib import Path
from datetime import datetime

from taxonomy_kb.core.version_integration import TaxonomyVersionController
from taxonomy_kb.models.base import Concept, Relationship


def create_sample_taxonomy_files(taxonomy_dir: Path) -> None:
    """Create sample taxonomy files for demonstration."""
    # Create sample XSD file
    xsd_content = """<?xml version="1.0" encoding="UTF-8"?>
<schema xmlns="http://www.w3.org/2001/XMLSchema" 
        targetNamespace="http://example.com/taxonomy/2025"
        xmlns:tns="http://example.com/taxonomy/2025">
    
    <element name="Assets" type="monetaryItemType" 
             substitutionGroup="xbrli:item" 
             xbrli:periodType="instant" 
             xbrli:balance="debit"/>
    
    <element name="CurrentAssets" type="monetaryItemType" 
             substitutionGroup="xbrli:item" 
             xbrli:periodType="instant" 
             xbrli:balance="debit"/>
    
    <element name="Liabilities" type="monetaryItemType" 
             substitutionGroup="xbrli:item" 
             xbrli:periodType="instant" 
             xbrli:balance="credit"/>
    
</schema>"""
    
    # Create sample linkbase file
    linkbase_content = """<?xml version="1.0" encoding="UTF-8"?>
<linkbase xmlns="http://www.xbrl.org/2003/linkbase"
          xmlns:xlink="http://www.w3.org/1999/xlink">
    
    <presentationLink xlink:type="extended" xlink:role="http://example.com/role/BalanceSheet">
        <loc xlink:type="locator" xlink:href="#Assets" xlink:label="Assets"/>
        <loc xlink:type="locator" xlink:href="#CurrentAssets" xlink:label="CurrentAssets"/>
        <loc xlink:type="locator" xlink:href="#Liabilities" xlink:label="Liabilities"/>
        
        <presentationArc xlink:type="arc" 
                        xlink:from="Assets" 
                        xlink:to="CurrentAssets" 
                        order="1.0"/>
    </presentationLink>
    
</linkbase>"""
    
    # Write files
    (taxonomy_dir / "sample-2025.xsd").write_text(xsd_content)
    (taxonomy_dir / "sample-presentation-2025.xml").write_text(linkbase_content)


def create_sample_concepts_and_relationships():
    """Create sample concepts and relationships for demonstration."""
    concepts = [
        Concept(
            id="Assets",
            name="Assets",
            namespace="http://example.com/taxonomy/2025",
            data_type="monetary",
            period_type="instant",
            balance_type="debit",
            abstract=False,
            labels={"standard": "Assets", "documentation": "Total assets of the entity"},
            documentation="Represents the total assets of the entity",
            references=[],
            taxonomy_source="DEMO"
        ),
        Concept(
            id="CurrentAssets",
            name="Current Assets",
            namespace="http://example.com/taxonomy/2025",
            data_type="monetary",
            period_type="instant",
            balance_type="debit",
            abstract=False,
            labels={"standard": "Current Assets", "documentation": "Assets expected to be converted to cash within one year"},
            documentation="Assets expected to be converted to cash within one year",
            references=[],
            taxonomy_source="DEMO"
        ),
        Concept(
            id="Liabilities",
            name="Liabilities",
            namespace="http://example.com/taxonomy/2025",
            data_type="monetary",
            period_type="instant",
            balance_type="credit",
            abstract=False,
            labels={"standard": "Liabilities", "documentation": "Total liabilities of the entity"},
            documentation="Represents the total liabilities of the entity",
            references=[],
            taxonomy_source="DEMO"
        )
    ]
    
    relationships = [
        Relationship(
            from_concept="Assets",
            to_concept="CurrentAssets",
            relationship_type="parent-child",
            role="http://example.com/role/BalanceSheet",
            order=1.0,
            weight=None,
            preferred_label=None
        )
    ]
    
    return concepts, relationships


def demonstrate_version_management():
    """Demonstrate version management functionality."""
    print("🚀 Taxonomy Version Management Demonstration")
    print("=" * 50)
    
    # Create temporary directory for demonstration
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        taxonomy_dir = temp_path / "taxonomy"
        taxonomy_dir.mkdir()
        
        # Initialize version controller
        version_controller = TaxonomyVersionController(
            storage_path=str(temp_path / "versions")
        )
        
        print("\n1. 📁 Creating sample taxonomy files...")
        create_sample_taxonomy_files(taxonomy_dir)
        print(f"   Created taxonomy files in: {taxonomy_dir}")
        
        # Demonstrate change detection
        print("\n2. 🔍 Detecting initial changes...")
        changed_files = version_controller.version_manager.detect_changes(
            str(taxonomy_dir), "DEMO"
        )
        print(f"   Detected {len(changed_files) if changed_files else 0} files:")
        if changed_files:
            for file_path in changed_files:
                print(f"     - {file_path}")
        
        # Create first version
        print("\n3. 📸 Creating first version snapshot...")
        concepts, relationships = create_sample_concepts_and_relationships()
        
        version1_id = version_controller.version_manager.create_version_snapshot(
            str(taxonomy_dir), "DEMO", concepts, relationships,
            "Initial version with basic balance sheet concepts"
        )
        print(f"   Created version: {version1_id}")
        
        # Show current version info
        current_version = version_controller.version_manager.get_current_version("DEMO")
        print(f"   Current version info:")
        print(f"     - Concepts: {current_version.concept_count}")
        print(f"     - Relationships: {current_version.relationship_count}")
        print(f"     - Files: {len(current_version.files)}")
        
        # Demonstrate no changes detection
        print("\n4. 🔄 Checking for changes (should be none)...")
        changed_files = version_controller.version_manager.detect_changes(
            str(taxonomy_dir), "DEMO"
        )
        if changed_files:
            print(f"   Unexpected changes detected: {changed_files}")
        else:
            print("   ✓ No changes detected (as expected)")
        
        # Modify files to simulate changes
        print("\n5. ✏️  Modifying taxonomy files...")
        xsd_file = taxonomy_dir / "sample-2025.xsd"
        content = xsd_file.read_text()
        modified_content = content + '\n    <element name="Equity" type="monetaryItemType"/>\n'
        xsd_file.write_text(modified_content)
        print("   Added new Equity element to XSD file")
        
        # Detect changes
        print("\n6. 🔍 Detecting changes after modification...")
        changed_files = version_controller.version_manager.detect_changes(
            str(taxonomy_dir), "DEMO"
        )
        print(f"   Detected {len(changed_files) if changed_files else 0} changed files:")
        if changed_files:
            for file_path in changed_files:
                print(f"     - {file_path}")
        
        # Create second version
        print("\n7. 📸 Creating second version with changes...")
        # Add new concept
        new_concept = Concept(
            id="Equity",
            name="Equity",
            namespace="http://example.com/taxonomy/2025",
            data_type="monetary",
            period_type="instant",
            balance_type="credit",
            abstract=False,
            labels={"standard": "Equity", "documentation": "Total equity of the entity"},
            documentation="Represents the total equity of the entity",
            references=[],
            taxonomy_source="DEMO"
        )
        concepts.append(new_concept)
        
        version2_id = version_controller.version_manager.create_version_snapshot(
            str(taxonomy_dir), "DEMO", concepts, relationships,
            "Added Equity concept"
        )
        print(f"   Created version: {version2_id}")
        
        # List all versions
        print("\n8. 📋 Listing all versions...")
        versions = version_controller.version_manager.list_versions("DEMO")
        for i, version in enumerate(versions, 1):
            print(f"   {i}. {version.version_id}")
            print(f"      Created: {version.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"      Concepts: {version.concept_count}")
            print(f"      Description: {version.description}")
        
        # Demonstrate version comparison
        print("\n9. 🔄 Comparing versions...")
        # Create concepts for comparison (simplified)
        concepts_v1 = concepts[:-1]  # Without Equity
        concepts_v2 = concepts       # With Equity
        
        comparison = version_controller.version_manager.compare_versions(
            version1_id, version2_id,
            concepts_v1, concepts_v2,
            relationships, relationships
        )
        
        print(f"   Comparison {version1_id} -> {version2_id}:")
        print(f"     Added concepts: {comparison.summary['added_concepts']}")
        print(f"     Modified concepts: {comparison.summary['modified_concepts']}")
        print(f"     Removed concepts: {comparison.summary['removed_concepts']}")
        print(f"     Total changes: {comparison.summary['total_changes']}")
        
        # Demonstrate notification system
        print("\n10. 🔔 Testing notification system...")
        notification_system = version_controller.notification_system
        
        # Subscribe an agent
        success = notification_system.subscribe_agent(
            "demo_agent",
            callback_url=None,
            taxonomies=["DEMO"],
            notification_types=["version_update", "file_change"]
        )
        print(f"   Agent subscription: {'✓ Success' if success else '✗ Failed'}")
        
        # Send test notification
        notification_system.notify_version_update(
            "DEMO", version2_id, comparison.summary
        )
        print("   Sent version update notification")
        
        # Get agent notifications
        notifications = notification_system.get_agent_notifications("demo_agent")
        print(f"   Agent has {len(notifications)} notifications")
        if notifications:
            latest = notifications[0]
            print(f"     Latest: {latest['type']} for {latest['taxonomy_name']}")
        
        # Demonstrate rollback
        print("\n11. ⏪ Testing rollback functionality...")
        rollback_dir = temp_path / "rollback_test"
        rollback_dir.mkdir()
        
        success = version_controller.version_manager.rollback_to_version(
            "DEMO", version1_id, str(rollback_dir)
        )
        print(f"   Rollback to {version1_id}: {'✓ Success' if success else '✗ Failed'}")
        
        if success:
            # Check rollback files
            rollback_files = list(rollback_dir.rglob("*"))
            print(f"   Restored {len([f for f in rollback_files if f.is_file()])} files")
        
        # Get taxonomy status
        print("\n12. 📊 Getting taxonomy status...")
        status = version_controller.get_taxonomy_status("DEMO")
        print(f"   Taxonomy: {status['taxonomy_name']}")
        print(f"   Current version: {status['current_version']}")
        print(f"   Total versions: {status['total_versions']}")
        print(f"   Current concepts: {status['current_concept_count']}")
        print(f"   Current relationships: {status['current_relationship_count']}")
        
        print("\n✅ Version management demonstration completed!")
        print("\nKey features demonstrated:")
        print("  ✓ Automatic change detection")
        print("  ✓ Version snapshot creation")
        print("  ✓ Version comparison")
        print("  ✓ Update notifications")
        print("  ✓ Rollback functionality")
        print("  ✓ Status reporting")


if __name__ == "__main__":
    demonstrate_version_management()