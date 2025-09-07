"""
Version management system for taxonomy knowledge base.

This module provides functionality for:
- Detecting taxonomy file version changes
- Managing incremental updates
- Version comparison and rollback
- Update notifications
"""

import hashlib
import json
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Any
from dataclasses import dataclass, asdict
from enum import Enum

from ..models.base import Concept, Relationship


class ChangeType(Enum):
    """Types of changes that can occur in taxonomy versions."""
    ADDED = "added"
    MODIFIED = "modified"
    REMOVED = "removed"


@dataclass
class FileVersion:
    """Represents version information for a taxonomy file."""
    file_path: str
    version: str
    checksum: str
    last_modified: datetime
    size: int
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'file_path': self.file_path,
            'version': self.version,
            'checksum': self.checksum,
            'last_modified': self.last_modified.isoformat(),
            'size': self.size
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'FileVersion':
        """Create from dictionary."""
        return cls(
            file_path=data['file_path'],
            version=data['version'],
            checksum=data['checksum'],
            last_modified=datetime.fromisoformat(data['last_modified']),
            size=data['size']
        )


@dataclass
class TaxonomyVersion:
    """Represents a complete taxonomy version."""
    version_id: str
    taxonomy_name: str  # GAAP or SRT
    created_at: datetime
    files: Dict[str, FileVersion]
    concept_count: int
    relationship_count: int
    description: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'version_id': self.version_id,
            'taxonomy_name': self.taxonomy_name,
            'created_at': self.created_at.isoformat(),
            'files': {k: v.to_dict() for k, v in self.files.items()},
            'concept_count': self.concept_count,
            'relationship_count': self.relationship_count,
            'description': self.description
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TaxonomyVersion':
        """Create from dictionary."""
        return cls(
            version_id=data['version_id'],
            taxonomy_name=data['taxonomy_name'],
            created_at=datetime.fromisoformat(data['created_at']),
            files={k: FileVersion.from_dict(v) for k, v in data['files'].items()},
            concept_count=data['concept_count'],
            relationship_count=data['relationship_count'],
            description=data.get('description')
        )


@dataclass
class VersionChange:
    """Represents a change between taxonomy versions."""
    change_type: ChangeType
    entity_type: str  # 'concept' or 'relationship'
    entity_id: str
    old_value: Optional[Dict[str, Any]] = None
    new_value: Optional[Dict[str, Any]] = None
    file_path: Optional[str] = None


@dataclass
class VersionComparison:
    """Results of comparing two taxonomy versions."""
    from_version: str
    to_version: str
    changes: List[VersionChange]
    summary: Dict[str, int]
    
    def get_changes_by_type(self, change_type: ChangeType) -> List[VersionChange]:
        """Get changes filtered by type."""
        return [c for c in self.changes if c.change_type == change_type]


class VersionManager:
    """Manages taxonomy versions, updates, and comparisons."""
    
    def __init__(self, storage_path: str = "versions"):
        """
        Initialize version manager.
        
        Args:
            storage_path: Path to store version information
        """
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(exist_ok=True)
        
        self.versions_file = self.storage_path / "versions.json"
        self.current_version_file = self.storage_path / "current_version.json"
        
        self.logger = logging.getLogger(__name__)
        
        # Load existing versions
        self.versions: Dict[str, TaxonomyVersion] = self._load_versions()
        self.current_versions: Dict[str, str] = self._load_current_versions()
    
    def _load_versions(self) -> Dict[str, TaxonomyVersion]:
        """Load version history from storage."""
        if not self.versions_file.exists():
            return {}
        
        try:
            with open(self.versions_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return {k: TaxonomyVersion.from_dict(v) for k, v in data.items()}
        except Exception as e:
            self.logger.error(f"Failed to load versions: {e}")
            return {}
    
    def _save_versions(self) -> None:
        """Save version history to storage."""
        try:
            data = {k: v.to_dict() for k, v in self.versions.items()}
            with open(self.versions_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.logger.error(f"Failed to save versions: {e}")
    
    def _load_current_versions(self) -> Dict[str, str]:
        """Load current version information."""
        if not self.current_version_file.exists():
            return {}
        
        try:
            with open(self.current_version_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"Failed to load current versions: {e}")
            return {}
    
    def _save_current_versions(self) -> None:
        """Save current version information."""
        try:
            with open(self.current_version_file, 'w', encoding='utf-8') as f:
                json.dump(self.current_versions, f, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to save current versions: {e}")
    
    def _calculate_file_checksum(self, file_path: str) -> str:
        """Calculate SHA-256 checksum of a file."""
        sha256_hash = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(chunk)
            return sha256_hash.hexdigest()
        except Exception as e:
            self.logger.error(f"Failed to calculate checksum for {file_path}: {e}")
            return ""
    
    def _extract_version_from_file(self, file_path: str) -> str:
        """Extract version information from taxonomy file."""
        # Try to extract version from filename or content
        file_name = Path(file_path).name
        
        # Look for year pattern (e.g., 2025)
        import re
        year_match = re.search(r'(\d{4})', file_name)
        if year_match:
            return year_match.group(1)
        
        # Default version based on current date
        return datetime.now().strftime("%Y%m%d")
    
    def detect_changes(self, taxonomy_path: str, taxonomy_name: str) -> Optional[List[str]]:
        """
        Detect changes in taxonomy files.
        
        Args:
            taxonomy_path: Path to taxonomy files
            taxonomy_name: Name of taxonomy (GAAP or SRT)
            
        Returns:
            List of changed file paths, or None if no changes
        """
        current_files = {}
        changed_files = []
        
        # Scan all XML and XSD files
        for ext in ['*.xml', '*.xsd']:
            for file_path in Path(taxonomy_path).rglob(ext):
                if file_path.is_file():
                    rel_path = str(file_path.relative_to(taxonomy_path))
                    checksum = self._calculate_file_checksum(str(file_path))
                    version = self._extract_version_from_file(str(file_path))
                    
                    file_version = FileVersion(
                        file_path=rel_path,
                        version=version,
                        checksum=checksum,
                        last_modified=datetime.fromtimestamp(file_path.stat().st_mtime),
                        size=file_path.stat().st_size
                    )
                    
                    current_files[rel_path] = file_version
        
        # Compare with previous version
        current_version_id = self.current_versions.get(taxonomy_name)
        if current_version_id and current_version_id in self.versions:
            previous_version = self.versions[current_version_id]
            
            # Check for changes
            for file_path, file_version in current_files.items():
                if file_path not in previous_version.files:
                    changed_files.append(file_path)
                    self.logger.info(f"New file detected: {file_path}")
                elif previous_version.files[file_path].checksum != file_version.checksum:
                    changed_files.append(file_path)
                    self.logger.info(f"Modified file detected: {file_path}")
            
            # Check for removed files
            for file_path in previous_version.files:
                if file_path not in current_files:
                    changed_files.append(file_path)
                    self.logger.info(f"Removed file detected: {file_path}")
        else:
            # First time scanning - all files are "new"
            changed_files = list(current_files.keys())
            self.logger.info(f"Initial scan for {taxonomy_name}: {len(changed_files)} files")
        
        return changed_files if changed_files else None
    
    def create_version_snapshot(
        self, 
        taxonomy_path: str, 
        taxonomy_name: str,
        concepts: List[Concept],
        relationships: List[Relationship],
        description: Optional[str] = None
    ) -> str:
        """
        Create a new version snapshot.
        
        Args:
            taxonomy_path: Path to taxonomy files
            taxonomy_name: Name of taxonomy (GAAP or SRT)
            concepts: List of concepts in this version
            relationships: List of relationships in this version
            description: Optional description of this version
            
        Returns:
            Version ID of the created snapshot
        """
        # Generate version ID
        timestamp = datetime.now()
        version_id = f"{taxonomy_name}_{timestamp.strftime('%Y%m%d_%H%M%S')}"
        
        # Collect file information
        files = {}
        for ext in ['*.xml', '*.xsd']:
            for file_path in Path(taxonomy_path).rglob(ext):
                if file_path.is_file():
                    rel_path = str(file_path.relative_to(taxonomy_path))
                    checksum = self._calculate_file_checksum(str(file_path))
                    version = self._extract_version_from_file(str(file_path))
                    
                    files[rel_path] = FileVersion(
                        file_path=rel_path,
                        version=version,
                        checksum=checksum,
                        last_modified=datetime.fromtimestamp(file_path.stat().st_mtime),
                        size=file_path.stat().st_size
                    )
        
        # Create version snapshot
        taxonomy_version = TaxonomyVersion(
            version_id=version_id,
            taxonomy_name=taxonomy_name,
            created_at=timestamp,
            files=files,
            concept_count=len(concepts),
            relationship_count=len(relationships),
            description=description
        )
        
        # Store version
        self.versions[version_id] = taxonomy_version
        self.current_versions[taxonomy_name] = version_id
        
        # Save to disk
        self._save_versions()
        self._save_current_versions()
        
        # Create backup of taxonomy files
        self._backup_taxonomy_files(taxonomy_path, version_id)
        
        self.logger.info(f"Created version snapshot: {version_id}")
        return version_id
    
    def _backup_taxonomy_files(self, taxonomy_path: str, version_id: str) -> None:
        """Create backup of taxonomy files for a version."""
        backup_path = self.storage_path / "backups" / version_id
        backup_path.mkdir(parents=True, exist_ok=True)
        
        try:
            # Copy taxonomy files to backup location
            for ext in ['*.xml', '*.xsd']:
                for file_path in Path(taxonomy_path).rglob(ext):
                    if file_path.is_file():
                        rel_path = file_path.relative_to(taxonomy_path)
                        backup_file = backup_path / rel_path
                        backup_file.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(file_path, backup_file)
            
            self.logger.info(f"Backed up taxonomy files for version {version_id}")
        except Exception as e:
            self.logger.error(f"Failed to backup files for version {version_id}: {e}")
    
    def get_version_info(self, version_id: str) -> Optional[TaxonomyVersion]:
        """Get information about a specific version."""
        return self.versions.get(version_id)
    
    def get_current_version(self, taxonomy_name: str) -> Optional[TaxonomyVersion]:
        """Get current version for a taxonomy."""
        current_id = self.current_versions.get(taxonomy_name)
        if current_id:
            return self.versions.get(current_id)
        return None
    
    def list_versions(self, taxonomy_name: Optional[str] = None) -> List[TaxonomyVersion]:
        """
        List all versions, optionally filtered by taxonomy name.
        
        Args:
            taxonomy_name: Optional taxonomy name to filter by
            
        Returns:
            List of taxonomy versions, sorted by creation date (newest first)
        """
        versions = list(self.versions.values())
        
        if taxonomy_name:
            versions = [v for v in versions if v.taxonomy_name == taxonomy_name]
        
        return sorted(versions, key=lambda v: v.created_at, reverse=True)
    
    def compare_versions(
        self, 
        from_version_id: str, 
        to_version_id: str,
        concepts_from: List[Concept],
        concepts_to: List[Concept],
        relationships_from: List[Relationship],
        relationships_to: List[Relationship]
    ) -> VersionComparison:
        """
        Compare two versions and return differences.
        
        Args:
            from_version_id: Source version ID
            to_version_id: Target version ID
            concepts_from: Concepts in source version
            concepts_to: Concepts in target version
            relationships_from: Relationships in source version
            relationships_to: Relationships in target version
            
        Returns:
            Version comparison results
        """
        changes = []
        
        # Compare concepts
        concepts_from_dict = {c.id: c for c in concepts_from}
        concepts_to_dict = {c.id: c for c in concepts_to}
        
        # Find added concepts
        for concept_id, concept in concepts_to_dict.items():
            if concept_id not in concepts_from_dict:
                changes.append(VersionChange(
                    change_type=ChangeType.ADDED,
                    entity_type='concept',
                    entity_id=concept_id,
                    new_value=asdict(concept)
                ))
        
        # Find removed concepts
        for concept_id, concept in concepts_from_dict.items():
            if concept_id not in concepts_to_dict:
                changes.append(VersionChange(
                    change_type=ChangeType.REMOVED,
                    entity_type='concept',
                    entity_id=concept_id,
                    old_value=asdict(concept)
                ))
        
        # Find modified concepts
        for concept_id in concepts_from_dict:
            if concept_id in concepts_to_dict:
                old_concept = concepts_from_dict[concept_id]
                new_concept = concepts_to_dict[concept_id]
                
                if asdict(old_concept) != asdict(new_concept):
                    changes.append(VersionChange(
                        change_type=ChangeType.MODIFIED,
                        entity_type='concept',
                        entity_id=concept_id,
                        old_value=asdict(old_concept),
                        new_value=asdict(new_concept)
                    ))
        
        # Compare relationships
        relationships_from_set = {(r.from_concept, r.to_concept, r.relationship_type, r.role) for r in relationships_from}
        relationships_to_set = {(r.from_concept, r.to_concept, r.relationship_type, r.role) for r in relationships_to}
        
        relationships_from_dict = {(r.from_concept, r.to_concept, r.relationship_type, r.role): r for r in relationships_from}
        relationships_to_dict = {(r.from_concept, r.to_concept, r.relationship_type, r.role): r for r in relationships_to}
        
        # Find added relationships
        for rel_key in relationships_to_set - relationships_from_set:
            relationship = relationships_to_dict[rel_key]
            changes.append(VersionChange(
                change_type=ChangeType.ADDED,
                entity_type='relationship',
                entity_id=f"{rel_key[0]}->{rel_key[1]}",
                new_value=asdict(relationship)
            ))
        
        # Find removed relationships
        for rel_key in relationships_from_set - relationships_to_set:
            relationship = relationships_from_dict[rel_key]
            changes.append(VersionChange(
                change_type=ChangeType.REMOVED,
                entity_type='relationship',
                entity_id=f"{rel_key[0]}->{rel_key[1]}",
                old_value=asdict(relationship)
            ))
        
        # Find modified relationships
        for rel_key in relationships_from_set & relationships_to_set:
            old_rel = relationships_from_dict[rel_key]
            new_rel = relationships_to_dict[rel_key]
            
            if asdict(old_rel) != asdict(new_rel):
                changes.append(VersionChange(
                    change_type=ChangeType.MODIFIED,
                    entity_type='relationship',
                    entity_id=f"{rel_key[0]}->{rel_key[1]}",
                    old_value=asdict(old_rel),
                    new_value=asdict(new_rel)
                ))
        
        # Create summary
        summary = {
            'added_concepts': len([c for c in changes if c.change_type == ChangeType.ADDED and c.entity_type == 'concept']),
            'modified_concepts': len([c for c in changes if c.change_type == ChangeType.MODIFIED and c.entity_type == 'concept']),
            'removed_concepts': len([c for c in changes if c.change_type == ChangeType.REMOVED and c.entity_type == 'concept']),
            'added_relationships': len([c for c in changes if c.change_type == ChangeType.ADDED and c.entity_type == 'relationship']),
            'modified_relationships': len([c for c in changes if c.change_type == ChangeType.MODIFIED and c.entity_type == 'relationship']),
            'removed_relationships': len([c for c in changes if c.change_type == ChangeType.REMOVED and c.entity_type == 'relationship']),
            'total_changes': len(changes)
        }
        
        return VersionComparison(
            from_version=from_version_id,
            to_version=to_version_id,
            changes=changes,
            summary=summary
        )
    
    def rollback_to_version(self, taxonomy_name: str, version_id: str, target_path: str) -> bool:
        """
        Rollback taxonomy to a specific version.
        
        Args:
            taxonomy_name: Name of taxonomy to rollback
            version_id: Version ID to rollback to
            target_path: Path where to restore the taxonomy files
            
        Returns:
            True if rollback successful, False otherwise
        """
        if version_id not in self.versions:
            self.logger.error(f"Version {version_id} not found")
            return False
        
        version = self.versions[version_id]
        if version.taxonomy_name != taxonomy_name:
            self.logger.error(f"Version {version_id} is not for taxonomy {taxonomy_name}")
            return False
        
        backup_path = self.storage_path / "backups" / version_id
        if not backup_path.exists():
            self.logger.error(f"Backup files for version {version_id} not found")
            return False
        
        try:
            # Clear target directory
            target = Path(target_path)
            if target.exists():
                shutil.rmtree(target)
            target.mkdir(parents=True, exist_ok=True)
            
            # Restore files from backup
            for item in backup_path.rglob('*'):
                if item.is_file():
                    rel_path = item.relative_to(backup_path)
                    target_file = target / rel_path
                    target_file.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, target_file)
            
            # Update current version
            self.current_versions[taxonomy_name] = version_id
            self._save_current_versions()
            
            self.logger.info(f"Successfully rolled back {taxonomy_name} to version {version_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to rollback to version {version_id}: {e}")
            return False
    
    def get_version_changes_summary(self, taxonomy_name: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get summary of recent version changes.
        
        Args:
            taxonomy_name: Name of taxonomy
            limit: Maximum number of versions to include
            
        Returns:
            List of version summaries
        """
        versions = self.list_versions(taxonomy_name)[:limit]
        summaries = []
        
        for i, version in enumerate(versions):
            summary = {
                'version_id': version.version_id,
                'created_at': version.created_at.isoformat(),
                'concept_count': version.concept_count,
                'relationship_count': version.relationship_count,
                'file_count': len(version.files),
                'description': version.description
            }
            
            # Add change summary compared to previous version
            if i < len(versions) - 1:
                # This would require loading the actual concepts/relationships
                # For now, just indicate that changes exist
                summary['has_changes'] = True
            else:
                summary['has_changes'] = False
            
            summaries.append(summary)
        
        return summaries


class UpdateNotificationSystem:
    """System for notifying agents about taxonomy updates."""
    
    def __init__(self, storage_path: str = "notifications"):
        """Initialize notification system."""
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(exist_ok=True)
        
        self.subscribers_file = self.storage_path / "subscribers.json"
        self.notifications_file = self.storage_path / "notifications.json"
        
        self.logger = logging.getLogger(__name__)
        
        # Load existing data
        self.subscribers: Dict[str, Dict[str, Any]] = self._load_subscribers()
        self.notifications: List[Dict[str, Any]] = self._load_notifications()
    
    def _load_subscribers(self) -> Dict[str, Dict[str, Any]]:
        """Load subscriber information."""
        if not self.subscribers_file.exists():
            return {}
        
        try:
            with open(self.subscribers_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"Failed to load subscribers: {e}")
            return {}
    
    def _save_subscribers(self) -> None:
        """Save subscriber information."""
        try:
            with open(self.subscribers_file, 'w', encoding='utf-8') as f:
                json.dump(self.subscribers, f, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to save subscribers: {e}")
    
    def _load_notifications(self) -> List[Dict[str, Any]]:
        """Load notification history."""
        if not self.notifications_file.exists():
            return []
        
        try:
            with open(self.notifications_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"Failed to load notifications: {e}")
            return []
    
    def _save_notifications(self) -> None:
        """Save notification history."""
        try:
            with open(self.notifications_file, 'w', encoding='utf-8') as f:
                json.dump(self.notifications, f, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to save notifications: {e}")
    
    def subscribe_agent(
        self, 
        agent_id: str, 
        callback_url: Optional[str] = None,
        taxonomies: Optional[List[str]] = None,
        notification_types: Optional[List[str]] = None
    ) -> bool:
        """
        Subscribe an agent to update notifications.
        
        Args:
            agent_id: Unique identifier for the agent
            callback_url: Optional webhook URL for notifications
            taxonomies: List of taxonomies to monitor (default: all)
            notification_types: Types of notifications to receive
            
        Returns:
            True if subscription successful
        """
        try:
            self.subscribers[agent_id] = {
                'callback_url': callback_url,
                'taxonomies': taxonomies or ['GAAP', 'SRT'],
                'notification_types': notification_types or ['version_update', 'file_change'],
                'subscribed_at': datetime.now().isoformat(),
                'active': True
            }
            
            self._save_subscribers()
            self.logger.info(f"Agent {agent_id} subscribed to notifications")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to subscribe agent {agent_id}: {e}")
            return False
    
    def unsubscribe_agent(self, agent_id: str) -> bool:
        """Unsubscribe an agent from notifications."""
        try:
            if agent_id in self.subscribers:
                self.subscribers[agent_id]['active'] = False
                self._save_subscribers()
                self.logger.info(f"Agent {agent_id} unsubscribed from notifications")
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to unsubscribe agent {agent_id}: {e}")
            return False
    
    def notify_version_update(
        self, 
        taxonomy_name: str, 
        version_id: str, 
        changes_summary: Dict[str, int]
    ) -> None:
        """
        Notify subscribers about a version update.
        
        Args:
            taxonomy_name: Name of updated taxonomy
            version_id: New version ID
            changes_summary: Summary of changes
        """
        notification = {
            'id': f"update_{version_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            'type': 'version_update',
            'taxonomy_name': taxonomy_name,
            'version_id': version_id,
            'changes_summary': changes_summary,
            'timestamp': datetime.now().isoformat(),
            'delivered_to': []
        }
        
        # Send to subscribers
        for agent_id, config in self.subscribers.items():
            if (config['active'] and 
                taxonomy_name in config['taxonomies'] and 
                'version_update' in config['notification_types']):
                
                if self._deliver_notification(agent_id, notification):
                    notification['delivered_to'].append(agent_id)
        
        # Store notification
        self.notifications.append(notification)
        self._save_notifications()
        
        self.logger.info(f"Sent version update notification for {taxonomy_name} v{version_id} to {len(notification['delivered_to'])} agents")
    
    def notify_file_changes(self, taxonomy_name: str, changed_files: List[str]) -> None:
        """
        Notify subscribers about file changes.
        
        Args:
            taxonomy_name: Name of taxonomy with changes
            changed_files: List of changed file paths
        """
        notification = {
            'id': f"files_{taxonomy_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            'type': 'file_change',
            'taxonomy_name': taxonomy_name,
            'changed_files': changed_files,
            'timestamp': datetime.now().isoformat(),
            'delivered_to': []
        }
        
        # Send to subscribers
        for agent_id, config in self.subscribers.items():
            if (config['active'] and 
                taxonomy_name in config['taxonomies'] and 
                'file_change' in config['notification_types']):
                
                if self._deliver_notification(agent_id, notification):
                    notification['delivered_to'].append(agent_id)
        
        # Store notification
        self.notifications.append(notification)
        self._save_notifications()
        
        self.logger.info(f"Sent file change notification for {taxonomy_name} to {len(notification['delivered_to'])} agents")
    
    def _deliver_notification(self, agent_id: str, notification: Dict[str, Any]) -> bool:
        """
        Deliver notification to a specific agent.
        
        Args:
            agent_id: Agent identifier
            notification: Notification data
            
        Returns:
            True if delivery successful
        """
        config = self.subscribers.get(agent_id)
        if not config:
            return False
        
        try:
            # If callback URL is provided, send HTTP notification
            if config.get('callback_url'):
                import requests
                response = requests.post(
                    config['callback_url'],
                    json=notification,
                    timeout=10
                )
                return response.status_code == 200
            else:
                # For now, just log the notification
                # In a real system, this could use message queues, websockets, etc.
                self.logger.info(f"Notification for agent {agent_id}: {notification['type']} - {notification.get('taxonomy_name')}")
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to deliver notification to agent {agent_id}: {e}")
            return False
    
    def get_agent_notifications(self, agent_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get notifications for a specific agent.
        
        Args:
            agent_id: Agent identifier
            limit: Maximum number of notifications to return
            
        Returns:
            List of notifications for the agent
        """
        agent_notifications = [
            n for n in self.notifications 
            if agent_id in n.get('delivered_to', [])
        ]
        
        # Sort by timestamp (newest first) and limit
        agent_notifications.sort(key=lambda x: x['timestamp'], reverse=True)
        return agent_notifications[:limit]
    
    def mark_notification_read(self, agent_id: str, notification_id: str) -> bool:
        """Mark a notification as read by an agent."""
        for notification in self.notifications:
            if notification['id'] == notification_id and agent_id in notification.get('delivered_to', []):
                if 'read_by' not in notification:
                    notification['read_by'] = {}
                notification['read_by'][agent_id] = datetime.now().isoformat()
                self._save_notifications()
                return True
        return False