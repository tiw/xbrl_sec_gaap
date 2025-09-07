"""
Integration module for version management with existing taxonomy processing components.

This module provides high-level interfaces that integrate version management
with the taxonomy parsing, concept extraction, and knowledge graph storage.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

from .version_manager import VersionManager, UpdateNotificationSystem, VersionComparison
from .concept_extractor import ConceptExtractor
from .relationship_builder import RelationshipBuilder
from ..parsers.xml_parser import XMLParser
from ..storage.knowledge_graph_db import KnowledgeGraphDB
from ..models.base import Concept, Relationship


class TaxonomyVersionController:
    """
    High-level controller for managing taxonomy versions and updates.
    
    This class orchestrates the interaction between version management,
    taxonomy parsing, and knowledge graph storage.
    """
    
    def __init__(
        self,
        storage_path: str = "versions",
        knowledge_graph_db: Optional[KnowledgeGraphDB] = None
    ):
        """
        Initialize the taxonomy version controller.
        
        Args:
            storage_path: Path for version storage
            knowledge_graph_db: Optional knowledge graph database instance
        """
        self.version_manager = VersionManager(storage_path)
        self.notification_system = UpdateNotificationSystem(f"{storage_path}/notifications")
        self.knowledge_graph_db = knowledge_graph_db
        
        # Initialize processing components
        self.xml_parser = XMLParser()
        self.concept_extractor = ConceptExtractor()
        self.relationship_builder = RelationshipBuilder()
        
        self.logger = logging.getLogger(__name__)
    
    def process_taxonomy_update(
        self, 
        taxonomy_path: str, 
        taxonomy_name: str,
        force_update: bool = False,
        description: Optional[str] = None
    ) -> Optional[str]:
        """
        Process a taxonomy update, including change detection and version creation.
        
        Args:
            taxonomy_path: Path to taxonomy files
            taxonomy_name: Name of taxonomy (GAAP or SRT)
            force_update: Force update even if no changes detected
            description: Optional description for the new version
            
        Returns:
            Version ID if update was processed, None if no changes
        """
        self.logger.info(f"Processing taxonomy update for {taxonomy_name} at {taxonomy_path}")
        
        # Detect changes
        changed_files = self.version_manager.detect_changes(taxonomy_path, taxonomy_name)
        
        if not changed_files and not force_update:
            self.logger.info(f"No changes detected for {taxonomy_name}")
            return None
        
        if changed_files:
            self.logger.info(f"Detected changes in {len(changed_files)} files for {taxonomy_name}")
            # Notify about file changes
            self.notification_system.notify_file_changes(taxonomy_name, changed_files)
        
        try:
            # Parse and extract taxonomy data
            concepts, relationships = self._parse_taxonomy(taxonomy_path)
            
            # Create version snapshot
            version_id = self.version_manager.create_version_snapshot(
                taxonomy_path, taxonomy_name, concepts, relationships, description
            )
            
            # Update knowledge graph if available
            if self.knowledge_graph_db:
                self._update_knowledge_graph(taxonomy_name, concepts, relationships)
            
            # Calculate changes summary for notification
            changes_summary = self._calculate_changes_summary(
                taxonomy_name, concepts, relationships
            )
            
            # Notify about version update
            self.notification_system.notify_version_update(
                taxonomy_name, version_id, changes_summary
            )
            
            self.logger.info(f"Successfully processed update for {taxonomy_name}, version: {version_id}")
            return version_id
            
        except Exception as e:
            self.logger.error(f"Failed to process taxonomy update for {taxonomy_name}: {e}")
            raise
    
    def _parse_taxonomy(self, taxonomy_path: str) -> Tuple[List[Concept], List[Relationship]]:
        """
        Parse taxonomy files and extract concepts and relationships.
        
        Args:
            taxonomy_path: Path to taxonomy files
            
        Returns:
            Tuple of (concepts, relationships)
        """
        concepts = []
        relationships = []
        
        taxonomy_dir = Path(taxonomy_path)
        
        # Parse XSD files for concepts
        for xsd_file in taxonomy_dir.rglob("*.xsd"):
            try:
                schema_data = self.xml_parser.parse_schema(str(xsd_file))
                file_concepts = self.concept_extractor.extract_concepts(schema_data)
                concepts.extend(file_concepts)
            except Exception as e:
                self.logger.warning(f"Failed to parse XSD file {xsd_file}: {e}")
        
        # Parse linkbase files for relationships
        for xml_file in taxonomy_dir.rglob("*.xml"):
            try:
                linkbase_data = self.xml_parser.parse_linkbase(str(xml_file))
                file_relationships = self.relationship_builder.extract_relationships(linkbase_data)
                relationships.extend(file_relationships)
            except Exception as e:
                self.logger.warning(f"Failed to parse linkbase file {xml_file}: {e}")
        
        # Remove duplicates
        concepts = self._deduplicate_concepts(concepts)
        relationships = self._deduplicate_relationships(relationships)
        
        self.logger.info(f"Extracted {len(concepts)} concepts and {len(relationships)} relationships")
        return concepts, relationships
    
    def _deduplicate_concepts(self, concepts: List[Concept]) -> List[Concept]:
        """Remove duplicate concepts based on ID."""
        seen = set()
        unique_concepts = []
        
        for concept in concepts:
            if concept.id not in seen:
                seen.add(concept.id)
                unique_concepts.append(concept)
        
        return unique_concepts
    
    def _deduplicate_relationships(self, relationships: List[Relationship]) -> List[Relationship]:
        """Remove duplicate relationships."""
        seen = set()
        unique_relationships = []
        
        for rel in relationships:
            key = (rel.from_concept, rel.to_concept, rel.relationship_type, rel.role)
            if key not in seen:
                seen.add(key)
                unique_relationships.append(rel)
        
        return unique_relationships
    
    def _update_knowledge_graph(
        self, 
        taxonomy_name: str, 
        concepts: List[Concept], 
        relationships: List[Relationship]
    ) -> None:
        """Update the knowledge graph with new taxonomy data."""
        try:
            # Store concepts
            for concept in concepts:
                self.knowledge_graph_db.store_concept(concept)
            
            # Store relationships
            for relationship in relationships:
                self.knowledge_graph_db.store_relationship(relationship)
            
            self.logger.info(f"Updated knowledge graph for {taxonomy_name}")
            
        except Exception as e:
            self.logger.error(f"Failed to update knowledge graph for {taxonomy_name}: {e}")
            raise
    
    def _calculate_changes_summary(
        self, 
        taxonomy_name: str, 
        concepts: List[Concept], 
        relationships: List[Relationship]
    ) -> Dict[str, int]:
        """Calculate summary of changes compared to previous version."""
        current_version = self.version_manager.get_current_version(taxonomy_name)
        
        if not current_version:
            # First version - all items are "added"
            return {
                'added_concepts': len(concepts),
                'modified_concepts': 0,
                'removed_concepts': 0,
                'added_relationships': len(relationships),
                'modified_relationships': 0,
                'removed_relationships': 0,
                'total_changes': len(concepts) + len(relationships)
            }
        
        # For now, return basic counts
        # In a full implementation, we would compare with previous version
        return {
            'added_concepts': 0,
            'modified_concepts': 0,
            'removed_concepts': 0,
            'added_relationships': 0,
            'modified_relationships': 0,
            'removed_relationships': 0,
            'total_changes': 0
        }
    
    def compare_taxonomy_versions(
        self, 
        taxonomy_name: str, 
        from_version_id: str, 
        to_version_id: str
    ) -> Optional[VersionComparison]:
        """
        Compare two versions of a taxonomy.
        
        Args:
            taxonomy_name: Name of taxonomy
            from_version_id: Source version ID
            to_version_id: Target version ID
            
        Returns:
            Version comparison results, or None if versions not found
        """
        from_version = self.version_manager.get_version_info(from_version_id)
        to_version = self.version_manager.get_version_info(to_version_id)
        
        if not from_version or not to_version:
            self.logger.error(f"Version not found: {from_version_id} or {to_version_id}")
            return None
        
        if from_version.taxonomy_name != taxonomy_name or to_version.taxonomy_name != taxonomy_name:
            self.logger.error(f"Version taxonomy mismatch for {taxonomy_name}")
            return None
        
        try:
            # Load concepts and relationships for both versions
            # This would require storing/loading the actual data
            # For now, return empty comparison
            from_concepts, from_relationships = [], []
            to_concepts, to_relationships = [], []
            
            return self.version_manager.compare_versions(
                from_version_id, to_version_id,
                from_concepts, to_concepts,
                from_relationships, to_relationships
            )
            
        except Exception as e:
            self.logger.error(f"Failed to compare versions {from_version_id} and {to_version_id}: {e}")
            return None
    
    def rollback_taxonomy(
        self, 
        taxonomy_name: str, 
        version_id: str, 
        target_path: str
    ) -> bool:
        """
        Rollback taxonomy to a specific version.
        
        Args:
            taxonomy_name: Name of taxonomy
            version_id: Version ID to rollback to
            target_path: Path where to restore files
            
        Returns:
            True if rollback successful
        """
        self.logger.info(f"Rolling back {taxonomy_name} to version {version_id}")
        
        success = self.version_manager.rollback_to_version(
            taxonomy_name, version_id, target_path
        )
        
        if success:
            # Reprocess the rolled-back taxonomy
            try:
                self.process_taxonomy_update(
                    target_path, taxonomy_name, force_update=True,
                    description=f"Rollback to version {version_id}"
                )
                self.logger.info(f"Successfully rolled back {taxonomy_name} to version {version_id}")
            except Exception as e:
                self.logger.error(f"Failed to reprocess after rollback: {e}")
                return False
        
        return success
    
    def get_taxonomy_status(self, taxonomy_name: str) -> Dict[str, Any]:
        """
        Get current status and version information for a taxonomy.
        
        Args:
            taxonomy_name: Name of taxonomy
            
        Returns:
            Dictionary with status information
        """
        current_version = self.version_manager.get_current_version(taxonomy_name)
        all_versions = self.version_manager.list_versions(taxonomy_name)
        
        status = {
            'taxonomy_name': taxonomy_name,
            'current_version': current_version.version_id if current_version else None,
            'total_versions': len(all_versions),
            'current_concept_count': current_version.concept_count if current_version else 0,
            'current_relationship_count': current_version.relationship_count if current_version else 0,
            'last_updated': current_version.created_at.isoformat() if current_version else None
        }
        
        # Add recent changes summary
        if len(all_versions) > 1:
            status['recent_changes'] = self.version_manager.get_version_changes_summary(
                taxonomy_name, limit=5
            )
        
        return status
    
    def subscribe_to_updates(
        self, 
        agent_id: str, 
        callback_url: Optional[str] = None,
        taxonomies: Optional[List[str]] = None,
        notification_types: Optional[List[str]] = None
    ) -> bool:
        """
        Subscribe an agent to taxonomy update notifications.
        
        Args:
            agent_id: Unique identifier for the agent
            callback_url: Optional webhook URL for notifications
            taxonomies: List of taxonomies to monitor
            notification_types: Types of notifications to receive
            
        Returns:
            True if subscription successful
        """
        return self.notification_system.subscribe_agent(
            agent_id, callback_url, taxonomies, notification_types
        )
    
    def unsubscribe_from_updates(self, agent_id: str) -> bool:
        """
        Unsubscribe an agent from update notifications.
        
        Args:
            agent_id: Agent identifier
            
        Returns:
            True if unsubscription successful
        """
        return self.notification_system.unsubscribe_agent(agent_id)
    
    def get_agent_notifications(self, agent_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get notifications for a specific agent.
        
        Args:
            agent_id: Agent identifier
            limit: Maximum number of notifications
            
        Returns:
            List of notifications
        """
        return self.notification_system.get_agent_notifications(agent_id, limit)
    
    def mark_notification_read(self, agent_id: str, notification_id: str) -> bool:
        """
        Mark a notification as read by an agent.
        
        Args:
            agent_id: Agent identifier
            notification_id: Notification ID
            
        Returns:
            True if successfully marked as read
        """
        return self.notification_system.mark_notification_read(agent_id, notification_id)


class IncrementalUpdateProcessor:
    """
    Processor for handling incremental taxonomy updates efficiently.
    
    This class optimizes update processing by only processing changed files
    and updating affected concepts and relationships.
    """
    
    def __init__(self, version_controller: TaxonomyVersionController):
        """Initialize with a version controller."""
        self.version_controller = version_controller
        self.logger = logging.getLogger(__name__)
    
    def process_incremental_update(
        self, 
        taxonomy_path: str, 
        taxonomy_name: str,
        changed_files: List[str]
    ) -> Optional[str]:
        """
        Process an incremental update for specific changed files.
        
        Args:
            taxonomy_path: Path to taxonomy files
            taxonomy_name: Name of taxonomy
            changed_files: List of changed file paths
            
        Returns:
            Version ID if update processed, None otherwise
        """
        self.logger.info(f"Processing incremental update for {taxonomy_name}: {len(changed_files)} files")
        
        try:
            # Parse only changed files
            concepts, relationships = self._parse_changed_files(taxonomy_path, changed_files)
            
            if not concepts and not relationships:
                self.logger.info("No concepts or relationships found in changed files")
                return None
            
            # Get current version data
            current_version = self.version_controller.version_manager.get_current_version(taxonomy_name)
            if not current_version:
                # No current version - process as full update
                return self.version_controller.process_taxonomy_update(
                    taxonomy_path, taxonomy_name, force_update=True,
                    description="Initial version from incremental update"
                )
            
            # Merge with existing data (simplified - in practice would need full merge logic)
            all_concepts, all_relationships = self._merge_with_existing(
                taxonomy_name, concepts, relationships
            )
            
            # Create new version
            version_id = self.version_controller.version_manager.create_version_snapshot(
                taxonomy_path, taxonomy_name, all_concepts, all_relationships,
                f"Incremental update: {len(changed_files)} files changed"
            )
            
            # Update knowledge graph
            if self.version_controller.knowledge_graph_db:
                self._update_knowledge_graph_incremental(concepts, relationships)
            
            # Notify about changes
            changes_summary = {
                'modified_files': len(changed_files),
                'affected_concepts': len(concepts),
                'affected_relationships': len(relationships)
            }
            
            self.version_controller.notification_system.notify_version_update(
                taxonomy_name, version_id, changes_summary
            )
            
            self.logger.info(f"Completed incremental update for {taxonomy_name}, version: {version_id}")
            return version_id
            
        except Exception as e:
            self.logger.error(f"Failed to process incremental update for {taxonomy_name}: {e}")
            raise
    
    def _parse_changed_files(
        self, 
        taxonomy_path: str, 
        changed_files: List[str]
    ) -> Tuple[List[Concept], List[Relationship]]:
        """Parse only the changed files to extract concepts and relationships."""
        concepts = []
        relationships = []
        
        taxonomy_dir = Path(taxonomy_path)
        
        for file_path in changed_files:
            full_path = taxonomy_dir / file_path
            
            if not full_path.exists():
                self.logger.warning(f"Changed file not found: {full_path}")
                continue
            
            try:
                if file_path.endswith('.xsd'):
                    # Parse XSD for concepts
                    schema_data = self.version_controller.xml_parser.parse_schema(str(full_path))
                    file_concepts = self.version_controller.concept_extractor.extract_concepts(schema_data)
                    concepts.extend(file_concepts)
                    
                elif file_path.endswith('.xml'):
                    # Parse XML linkbase for relationships
                    linkbase_data = self.version_controller.xml_parser.parse_linkbase(str(full_path))
                    file_relationships = self.version_controller.relationship_builder.extract_relationships(linkbase_data)
                    relationships.extend(file_relationships)
                    
            except Exception as e:
                self.logger.warning(f"Failed to parse changed file {file_path}: {e}")
        
        return concepts, relationships
    
    def _merge_with_existing(
        self, 
        taxonomy_name: str, 
        new_concepts: List[Concept], 
        new_relationships: List[Relationship]
    ) -> Tuple[List[Concept], List[Relationship]]:
        """
        Merge new concepts and relationships with existing data.
        
        This is a simplified implementation. A full implementation would:
        1. Load existing concepts and relationships from storage
        2. Merge/update based on IDs
        3. Handle deletions and modifications properly
        """
        # For now, just return the new data
        # In practice, this would merge with existing data from the knowledge graph
        return new_concepts, new_relationships
    
    def _update_knowledge_graph_incremental(
        self, 
        concepts: List[Concept], 
        relationships: List[Relationship]
    ) -> None:
        """Update knowledge graph with incremental changes."""
        try:
            # Update concepts
            for concept in concepts:
                self.version_controller.knowledge_graph_db.store_concept(concept)
            
            # Update relationships
            for relationship in relationships:
                self.version_controller.knowledge_graph_db.store_relationship(relationship)
            
            self.logger.info(f"Updated knowledge graph with {len(concepts)} concepts and {len(relationships)} relationships")
            
        except Exception as e:
            self.logger.error(f"Failed to update knowledge graph incrementally: {e}")
            raise