"""
Tests for version management system.
"""

import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

from taxonomy_kb.core.version_manager import (
    VersionManager, 
    UpdateNotificationSystem,
    FileVersion,
    TaxonomyVersion,
    VersionChange,
    VersionComparison,
    ChangeType
)
from taxonomy_kb.models.base import Concept, Relationship


class TestVersionManager(unittest.TestCase):
    """Test cases for VersionManager."""
    
    def setUp(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.version_manager = VersionManager(storage_path=self.temp_dir)
        
        # Create test taxonomy files
        self.taxonomy_dir = Path(self.temp_dir) / "taxonomy"
        self.taxonomy_dir.mkdir()
        
        # Create sample XSD file
        self.test_xsd = self.taxonomy_dir / "test-2025.xsd"
        self.test_xsd.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<schema xmlns="http://www.w3.org/2001/XMLSchema">
    <element name="Assets" type="monetaryItemType"/>
    <element name="Liabilities" type="monetaryItemType"/>
</schema>""")
        
        # Create sample XML file
        self.test_xml = self.taxonomy_dir / "test-linkbase-2025.xml"
        self.test_xml.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<linkbase xmlns="http://www.xbrl.org/2003/linkbase">
    <presentationLink>
        <presentationArc from="Assets" to="CurrentAssets"/>
    </presentationLink>
</linkbase>""")
    
    def tearDown(self):
        """Clean up test environment."""
        shutil.rmtree(self.temp_dir)
    
    def test_file_version_serialization(self):
        """Test FileVersion serialization and deserialization."""
        file_version = FileVersion(
            file_path="test.xsd",
            version="2025",
            checksum="abc123",
            last_modified=datetime(2025, 1, 1, 12, 0, 0),
            size=1024
        )
        
        # Test to_dict
        data = file_version.to_dict()
        self.assertEqual(data['file_path'], "test.xsd")
        self.assertEqual(data['version'], "2025")
        self.assertEqual(data['checksum'], "abc123")
        self.assertEqual(data['size'], 1024)
        
        # Test from_dict
        restored = FileVersion.from_dict(data)
        self.assertEqual(restored.file_path, file_version.file_path)
        self.assertEqual(restored.version, file_version.version)
        self.assertEqual(restored.checksum, file_version.checksum)
        self.assertEqual(restored.size, file_version.size)
    
    def test_taxonomy_version_serialization(self):
        """Test TaxonomyVersion serialization and deserialization."""
        file_version = FileVersion(
            file_path="test.xsd",
            version="2025",
            checksum="abc123",
            last_modified=datetime(2025, 1, 1, 12, 0, 0),
            size=1024
        )
        
        taxonomy_version = TaxonomyVersion(
            version_id="GAAP_20250101_120000",
            taxonomy_name="GAAP",
            created_at=datetime(2025, 1, 1, 12, 0, 0),
            files={"test.xsd": file_version},
            concept_count=100,
            relationship_count=50,
            description="Test version"
        )
        
        # Test to_dict
        data = taxonomy_version.to_dict()
        self.assertEqual(data['version_id'], "GAAP_20250101_120000")
        self.assertEqual(data['taxonomy_name'], "GAAP")
        self.assertEqual(data['concept_count'], 100)
        
        # Test from_dict
        restored = TaxonomyVersion.from_dict(data)
        self.assertEqual(restored.version_id, taxonomy_version.version_id)
        self.assertEqual(restored.taxonomy_name, taxonomy_version.taxonomy_name)
        self.assertEqual(restored.concept_count, taxonomy_version.concept_count)
        self.assertEqual(len(restored.files), 1)
    
    def test_calculate_file_checksum(self):
        """Test file checksum calculation."""
        checksum = self.version_manager._calculate_file_checksum(str(self.test_xsd))
        self.assertIsInstance(checksum, str)
        self.assertEqual(len(checksum), 64)  # SHA-256 hex digest length
        
        # Same file should produce same checksum
        checksum2 = self.version_manager._calculate_file_checksum(str(self.test_xsd))
        self.assertEqual(checksum, checksum2)
    
    def test_extract_version_from_file(self):
        """Test version extraction from file names."""
        version = self.version_manager._extract_version_from_file("test-2025.xsd")
        self.assertEqual(version, "2025")
        
        version = self.version_manager._extract_version_from_file("gaap-2024-def.xml")
        self.assertEqual(version, "2024")
        
        # File without year should get current date version
        version = self.version_manager._extract_version_from_file("test.xsd")
        self.assertIsInstance(version, str)
        self.assertEqual(len(version), 8)  # YYYYMMDD format
    
    def test_detect_changes_initial_scan(self):
        """Test change detection on initial scan."""
        changed_files = self.version_manager.detect_changes(str(self.taxonomy_dir), "GAAP")
        
        self.assertIsNotNone(changed_files)
        self.assertEqual(len(changed_files), 2)  # XSD and XML files
        self.assertIn("test-2025.xsd", changed_files)
        self.assertIn("test-linkbase-2025.xml", changed_files)
    
    def test_detect_changes_no_changes(self):
        """Test change detection when no changes exist."""
        # First scan
        self.version_manager.detect_changes(str(self.taxonomy_dir), "GAAP")
        
        # Create a version snapshot
        concepts = [
            Concept(id="Assets", name="Assets", namespace="test", data_type="monetary", 
                   period_type="instant", balance_type="debit", abstract=False, 
                   labels={}, documentation=None, references=[], taxonomy_source="GAAP")
        ]
        relationships = []
        
        self.version_manager.create_version_snapshot(
            str(self.taxonomy_dir), "GAAP", concepts, relationships
        )
        
        # Second scan should detect no changes
        changed_files = self.version_manager.detect_changes(str(self.taxonomy_dir), "GAAP")
        self.assertIsNone(changed_files)
    
    def test_detect_changes_modified_file(self):
        """Test change detection when file is modified."""
        # Initial scan and version creation
        self.version_manager.detect_changes(str(self.taxonomy_dir), "GAAP")
        concepts = [
            Concept(id="Assets", name="Assets", namespace="test", data_type="monetary", 
                   period_type="instant", balance_type="debit", abstract=False, 
                   labels={}, documentation=None, references=[], taxonomy_source="GAAP")
        ]
        self.version_manager.create_version_snapshot(
            str(self.taxonomy_dir), "GAAP", concepts, []
        )
        
        # Modify file
        self.test_xsd.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<schema xmlns="http://www.w3.org/2001/XMLSchema">
    <element name="Assets" type="monetaryItemType"/>
    <element name="Liabilities" type="monetaryItemType"/>
    <element name="Equity" type="monetaryItemType"/>
</schema>""")
        
        # Should detect change
        changed_files = self.version_manager.detect_changes(str(self.taxonomy_dir), "GAAP")
        self.assertIsNotNone(changed_files)
        self.assertIn("test-2025.xsd", changed_files)
    
    def test_create_version_snapshot(self):
        """Test version snapshot creation."""
        concepts = [
            Concept(id="Assets", name="Assets", namespace="test", data_type="monetary", 
                   period_type="instant", balance_type="debit", abstract=False, 
                   labels={}, documentation=None, references=[], taxonomy_source="GAAP"),
            Concept(id="Liabilities", name="Liabilities", namespace="test", data_type="monetary", 
                   period_type="instant", balance_type="credit", abstract=False, 
                   labels={}, documentation=None, references=[], taxonomy_source="GAAP")
        ]
        
        relationships = [
            Relationship(from_concept="Assets", to_concept="CurrentAssets", 
                        relationship_type="parent-child", role="presentation", 
                        order=1.0, weight=None, preferred_label=None)
        ]
        
        version_id = self.version_manager.create_version_snapshot(
            str(self.taxonomy_dir), "GAAP", concepts, relationships, "Test snapshot"
        )
        
        self.assertIsInstance(version_id, str)
        self.assertTrue(version_id.startswith("GAAP_"))
        
        # Check version was stored
        version = self.version_manager.get_version_info(version_id)
        self.assertIsNotNone(version)
        self.assertEqual(version.taxonomy_name, "GAAP")
        self.assertEqual(version.concept_count, 2)
        self.assertEqual(version.relationship_count, 1)
        self.assertEqual(version.description, "Test snapshot")
        
        # Check current version was updated
        current = self.version_manager.get_current_version("GAAP")
        self.assertEqual(current.version_id, version_id)
    
    def test_list_versions(self):
        """Test version listing."""
        # Create multiple versions
        concepts = [
            Concept(id="Assets", name="Assets", namespace="test", data_type="monetary", 
                   period_type="instant", balance_type="debit", abstract=False, 
                   labels={}, documentation=None, references=[], taxonomy_source="GAAP")
        ]
        
        version1 = self.version_manager.create_version_snapshot(
            str(self.taxonomy_dir), "GAAP", concepts, []
        )
        
        version2 = self.version_manager.create_version_snapshot(
            str(self.taxonomy_dir), "SRT", concepts, []
        )
        
        # Test list all versions
        all_versions = self.version_manager.list_versions()
        self.assertEqual(len(all_versions), 2)
        
        # Test list GAAP versions only
        gaap_versions = self.version_manager.list_versions("GAAP")
        self.assertEqual(len(gaap_versions), 1)
        self.assertEqual(gaap_versions[0].version_id, version1)
        
        # Test list SRT versions only
        srt_versions = self.version_manager.list_versions("SRT")
        self.assertEqual(len(srt_versions), 1)
        self.assertEqual(srt_versions[0].version_id, version2)
    
    def test_compare_versions(self):
        """Test version comparison."""
        # Create first version
        concepts_v1 = [
            Concept(id="Assets", name="Assets", namespace="test", data_type="monetary", 
                   period_type="instant", balance_type="debit", abstract=False, 
                   labels={}, documentation=None, references=[], taxonomy_source="GAAP")
        ]
        relationships_v1 = []
        
        version1 = self.version_manager.create_version_snapshot(
            str(self.taxonomy_dir), "GAAP", concepts_v1, relationships_v1
        )
        
        # Create second version with changes
        concepts_v2 = [
            Concept(id="Assets", name="Assets", namespace="test", data_type="monetary", 
                   period_type="instant", balance_type="debit", abstract=False, 
                   labels={"standard": "Assets"}, documentation=None, references=[], 
                   taxonomy_source="GAAP"),  # Modified concept
            Concept(id="Liabilities", name="Liabilities", namespace="test", data_type="monetary", 
                   period_type="instant", balance_type="credit", abstract=False, 
                   labels={}, documentation=None, references=[], taxonomy_source="GAAP")  # Added concept
        ]
        relationships_v2 = [
            Relationship(from_concept="Assets", to_concept="CurrentAssets", 
                        relationship_type="parent-child", role="presentation", 
                        order=1.0, weight=None, preferred_label=None)  # Added relationship
        ]
        
        version2 = self.version_manager.create_version_snapshot(
            str(self.taxonomy_dir), "GAAP", concepts_v2, relationships_v2
        )
        
        # Compare versions
        comparison = self.version_manager.compare_versions(
            version1, version2, concepts_v1, concepts_v2, relationships_v1, relationships_v2
        )
        
        self.assertEqual(comparison.from_version, version1)
        self.assertEqual(comparison.to_version, version2)
        self.assertEqual(comparison.summary['added_concepts'], 1)
        self.assertEqual(comparison.summary['modified_concepts'], 1)
        self.assertEqual(comparison.summary['removed_concepts'], 0)
        self.assertEqual(comparison.summary['added_relationships'], 1)
        self.assertEqual(comparison.summary['total_changes'], 3)
        
        # Check specific changes
        added_concepts = comparison.get_changes_by_type(ChangeType.ADDED)
        added_concept_changes = [c for c in added_concepts if c.entity_type == 'concept']
        self.assertEqual(len(added_concept_changes), 1)
        self.assertEqual(added_concept_changes[0].entity_id, "Liabilities")
    
    @patch('shutil.copy2')
    def test_rollback_to_version(self, mock_copy):
        """Test version rollback functionality."""
        # Create version
        concepts = [
            Concept(id="Assets", name="Assets", namespace="test", data_type="monetary", 
                   period_type="instant", balance_type="debit", abstract=False, 
                   labels={}, documentation=None, references=[], taxonomy_source="GAAP")
        ]
        
        version_id = self.version_manager.create_version_snapshot(
            str(self.taxonomy_dir), "GAAP", concepts, []
        )
        
        # Test rollback
        target_path = str(Path(self.temp_dir) / "rollback_target")
        result = self.version_manager.rollback_to_version("GAAP", version_id, target_path)
        
        self.assertTrue(result)
        self.assertTrue(mock_copy.called)
        
        # Check current version was updated
        current_version_id = self.version_manager.current_versions.get("GAAP")
        self.assertEqual(current_version_id, version_id)
    
    def test_rollback_invalid_version(self):
        """Test rollback with invalid version ID."""
        target_path = str(Path(self.temp_dir) / "rollback_target")
        result = self.version_manager.rollback_to_version("GAAP", "invalid_version", target_path)
        self.assertFalse(result)
    
    def test_get_version_changes_summary(self):
        """Test version changes summary."""
        # Create multiple versions
        concepts = [
            Concept(id="Assets", name="Assets", namespace="test", data_type="monetary", 
                   period_type="instant", balance_type="debit", abstract=False, 
                   labels={}, documentation=None, references=[], taxonomy_source="GAAP")
        ]
        
        version1 = self.version_manager.create_version_snapshot(
            str(self.taxonomy_dir), "GAAP", concepts, []
        )
        
        version2 = self.version_manager.create_version_snapshot(
            str(self.taxonomy_dir), "GAAP", concepts, []
        )
        
        summary = self.version_manager.get_version_changes_summary("GAAP", limit=5)
        
        self.assertEqual(len(summary), 2)
        self.assertEqual(summary[0]['version_id'], version2)  # Most recent first
        self.assertEqual(summary[1]['version_id'], version1)
        
        # Check summary structure
        for item in summary:
            self.assertIn('version_id', item)
            self.assertIn('created_at', item)
            self.assertIn('concept_count', item)
            self.assertIn('relationship_count', item)
            self.assertIn('file_count', item)
            self.assertIn('has_changes', item)


class TestUpdateNotificationSystem(unittest.TestCase):
    """Test cases for UpdateNotificationSystem."""
    
    def setUp(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.notification_system = UpdateNotificationSystem(storage_path=self.temp_dir)
    
    def tearDown(self):
        """Clean up test environment."""
        shutil.rmtree(self.temp_dir)
    
    def test_subscribe_agent(self):
        """Test agent subscription."""
        result = self.notification_system.subscribe_agent(
            agent_id="test_agent",
            callback_url="http://example.com/webhook",
            taxonomies=["GAAP"],
            notification_types=["version_update"]
        )
        
        self.assertTrue(result)
        self.assertIn("test_agent", self.notification_system.subscribers)
        
        subscriber = self.notification_system.subscribers["test_agent"]
        self.assertEqual(subscriber['callback_url'], "http://example.com/webhook")
        self.assertEqual(subscriber['taxonomies'], ["GAAP"])
        self.assertEqual(subscriber['notification_types'], ["version_update"])
        self.assertTrue(subscriber['active'])
    
    def test_unsubscribe_agent(self):
        """Test agent unsubscription."""
        # First subscribe
        self.notification_system.subscribe_agent("test_agent")
        
        # Then unsubscribe
        result = self.notification_system.unsubscribe_agent("test_agent")
        
        self.assertTrue(result)
        self.assertFalse(self.notification_system.subscribers["test_agent"]['active'])
    
    def test_unsubscribe_nonexistent_agent(self):
        """Test unsubscribing non-existent agent."""
        result = self.notification_system.unsubscribe_agent("nonexistent_agent")
        self.assertFalse(result)
    
    @patch('taxonomy_kb.core.version_manager.UpdateNotificationSystem._deliver_notification')
    def test_notify_version_update(self, mock_deliver):
        """Test version update notification."""
        mock_deliver.return_value = True
        
        # Subscribe agent
        self.notification_system.subscribe_agent(
            "test_agent", 
            taxonomies=["GAAP"], 
            notification_types=["version_update"]
        )
        
        # Send notification
        changes_summary = {'added_concepts': 5, 'modified_concepts': 2}
        self.notification_system.notify_version_update("GAAP", "v1.0", changes_summary)
        
        # Check notification was created
        self.assertEqual(len(self.notification_system.notifications), 1)
        notification = self.notification_system.notifications[0]
        
        self.assertEqual(notification['type'], 'version_update')
        self.assertEqual(notification['taxonomy_name'], 'GAAP')
        self.assertEqual(notification['version_id'], 'v1.0')
        self.assertEqual(notification['changes_summary'], changes_summary)
        self.assertIn('test_agent', notification['delivered_to'])
        
        # Check delivery was attempted
        mock_deliver.assert_called_once()
    
    @patch('taxonomy_kb.core.version_manager.UpdateNotificationSystem._deliver_notification')
    def test_notify_file_changes(self, mock_deliver):
        """Test file change notification."""
        mock_deliver.return_value = True
        
        # Subscribe agent
        self.notification_system.subscribe_agent(
            "test_agent", 
            taxonomies=["SRT"], 
            notification_types=["file_change"]
        )
        
        # Send notification
        changed_files = ["file1.xsd", "file2.xml"]
        self.notification_system.notify_file_changes("SRT", changed_files)
        
        # Check notification was created
        self.assertEqual(len(self.notification_system.notifications), 1)
        notification = self.notification_system.notifications[0]
        
        self.assertEqual(notification['type'], 'file_change')
        self.assertEqual(notification['taxonomy_name'], 'SRT')
        self.assertEqual(notification['changed_files'], changed_files)
        self.assertIn('test_agent', notification['delivered_to'])
    
    def test_notification_filtering(self):
        """Test that notifications are properly filtered by subscription preferences."""
        # Subscribe agent to GAAP only
        self.notification_system.subscribe_agent(
            "gaap_agent", 
            taxonomies=["GAAP"], 
            notification_types=["version_update"]
        )
        
        # Subscribe agent to SRT only
        self.notification_system.subscribe_agent(
            "srt_agent", 
            taxonomies=["SRT"], 
            notification_types=["version_update"]
        )
        
        with patch.object(self.notification_system, '_deliver_notification', return_value=True):
            # Send GAAP notification
            self.notification_system.notify_version_update("GAAP", "v1.0", {})
            
            # Check only GAAP agent received it
            notification = self.notification_system.notifications[0]
            self.assertIn('gaap_agent', notification['delivered_to'])
            self.assertNotIn('srt_agent', notification['delivered_to'])
    
    @patch('requests.post')
    def test_deliver_notification_with_webhook(self, mock_post):
        """Test notification delivery via webhook."""
        mock_post.return_value.status_code = 200
        
        # Subscribe agent with webhook
        self.notification_system.subscribe_agent(
            "webhook_agent",
            callback_url="http://example.com/webhook"
        )
        
        notification = {
            'type': 'version_update',
            'taxonomy_name': 'GAAP',
            'version_id': 'v1.0'
        }
        
        result = self.notification_system._deliver_notification("webhook_agent", notification)
        
        self.assertTrue(result)
        mock_post.assert_called_once_with(
            "http://example.com/webhook",
            json=notification,
            timeout=10
        )
    
    def test_get_agent_notifications(self):
        """Test retrieving agent notifications."""
        # Subscribe agent
        self.notification_system.subscribe_agent("test_agent")
        
        with patch.object(self.notification_system, '_deliver_notification', return_value=True):
            # Send multiple notifications
            self.notification_system.notify_version_update("GAAP", "v1.0", {})
            self.notification_system.notify_file_changes("GAAP", ["file1.xsd"])
        
        # Get agent notifications
        notifications = self.notification_system.get_agent_notifications("test_agent")
        
        self.assertEqual(len(notifications), 2)
        # Should be sorted by timestamp (newest first)
        self.assertTrue(notifications[0]['timestamp'] >= notifications[1]['timestamp'])
    
    def test_mark_notification_read(self):
        """Test marking notification as read."""
        # Subscribe agent and send notification
        self.notification_system.subscribe_agent("test_agent")
        
        with patch.object(self.notification_system, '_deliver_notification', return_value=True):
            self.notification_system.notify_version_update("GAAP", "v1.0", {})
        
        notification_id = self.notification_system.notifications[0]['id']
        
        # Mark as read
        result = self.notification_system.mark_notification_read("test_agent", notification_id)
        
        self.assertTrue(result)
        
        # Check read status was recorded
        notification = self.notification_system.notifications[0]
        self.assertIn('read_by', notification)
        self.assertIn('test_agent', notification['read_by'])
    
    def test_mark_nonexistent_notification_read(self):
        """Test marking non-existent notification as read."""
        result = self.notification_system.mark_notification_read("test_agent", "nonexistent_id")
        self.assertFalse(result)


if __name__ == '__main__':
    unittest.main()