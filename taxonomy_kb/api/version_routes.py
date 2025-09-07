"""
API routes for taxonomy version management.
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
import time
from datetime import datetime

from .models import ErrorResponse
from ..core.version_integration import TaxonomyVersionController, IncrementalUpdateProcessor
from ..core.logging_config import get_logger

logger = get_logger('version_api')

# Global instances (will be injected by dependency injection)
version_controller: Optional[TaxonomyVersionController] = None

def get_version_controller() -> TaxonomyVersionController:
    """Dependency to get version controller instance."""
    if version_controller is None:
        raise HTTPException(status_code=503, detail="Version controller not initialized")
    return version_controller

# Create router
version_router = APIRouter(prefix="/versions", tags=["versions"])


# Version management endpoints
@version_router.get("/taxonomies/{taxonomy_name}/current")
async def get_current_version(
    taxonomy_name: str,
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Get current version information for a taxonomy."""
    try:
        current_version = controller.version_manager.get_current_version(taxonomy_name)
        
        if not current_version:
            raise HTTPException(
                status_code=404, 
                detail=f"No versions found for taxonomy '{taxonomy_name}'"
            )
        
        return {
            "version_id": current_version.version_id,
            "taxonomy_name": current_version.taxonomy_name,
            "created_at": current_version.created_at.isoformat(),
            "concept_count": current_version.concept_count,
            "relationship_count": current_version.relationship_count,
            "file_count": len(current_version.files),
            "description": current_version.description,
            "files": {
                path: {
                    "version": file_info.version,
                    "checksum": file_info.checksum,
                    "last_modified": file_info.last_modified.isoformat(),
                    "size": file_info.size
                }
                for path, file_info in current_version.files.items()
            }
        }
    except Exception as e:
        logger.error(f"Error getting current version for {taxonomy_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.get("/taxonomies/{taxonomy_name}")
async def list_taxonomy_versions(
    taxonomy_name: str,
    limit: int = Query(20, ge=1, le=100),
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """List all versions for a taxonomy."""
    try:
        versions = controller.version_manager.list_versions(taxonomy_name)
        
        # Apply limit
        versions = versions[:limit]
        
        return {
            "taxonomy_name": taxonomy_name,
            "total_versions": len(versions),
            "versions": [
                {
                    "version_id": version.version_id,
                    "created_at": version.created_at.isoformat(),
                    "concept_count": version.concept_count,
                    "relationship_count": version.relationship_count,
                    "file_count": len(version.files),
                    "description": version.description
                }
                for version in versions
            ]
        }
    except Exception as e:
        logger.error(f"Error listing versions for {taxonomy_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.get("/taxonomies/{taxonomy_name}/versions/{version_id}")
async def get_version_details(
    taxonomy_name: str,
    version_id: str,
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Get detailed information about a specific version."""
    try:
        version = controller.version_manager.get_version_info(version_id)
        
        if not version:
            raise HTTPException(
                status_code=404, 
                detail=f"Version '{version_id}' not found"
            )
        
        if version.taxonomy_name != taxonomy_name:
            raise HTTPException(
                status_code=400,
                detail=f"Version '{version_id}' does not belong to taxonomy '{taxonomy_name}'"
            )
        
        return {
            "version_id": version.version_id,
            "taxonomy_name": version.taxonomy_name,
            "created_at": version.created_at.isoformat(),
            "concept_count": version.concept_count,
            "relationship_count": version.relationship_count,
            "description": version.description,
            "files": {
                path: {
                    "version": file_info.version,
                    "checksum": file_info.checksum,
                    "last_modified": file_info.last_modified.isoformat(),
                    "size": file_info.size
                }
                for path, file_info in version.files.items()
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting version details: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.post("/taxonomies/{taxonomy_name}/update")
async def trigger_taxonomy_update(
    taxonomy_name: str,
    background_tasks: BackgroundTasks,
    taxonomy_path: str = Query(..., description="Path to taxonomy files"),
    force_update: bool = Query(False, description="Force update even if no changes"),
    description: Optional[str] = Query(None, description="Description for the new version"),
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Trigger a taxonomy update process."""
    try:
        def process_update():
            try:
                version_id = controller.process_taxonomy_update(
                    taxonomy_path, taxonomy_name, force_update, description
                )
                if version_id:
                    logger.info(f"Successfully processed update for {taxonomy_name}, version: {version_id}")
                else:
                    logger.info(f"No changes detected for {taxonomy_name}")
            except Exception as e:
                logger.error(f"Background update failed for {taxonomy_name}: {e}")
        
        background_tasks.add_task(process_update)
        
        return {
            "message": f"Update process initiated for taxonomy '{taxonomy_name}'",
            "taxonomy_name": taxonomy_name,
            "taxonomy_path": taxonomy_path,
            "force_update": force_update,
            "description": description
        }
    except Exception as e:
        logger.error(f"Error triggering update for {taxonomy_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.get("/taxonomies/{taxonomy_name}/detect-changes")
async def detect_taxonomy_changes(
    taxonomy_name: str,
    taxonomy_path: str = Query(..., description="Path to taxonomy files"),
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Detect changes in taxonomy files without creating a new version."""
    try:
        changed_files = controller.version_manager.detect_changes(taxonomy_path, taxonomy_name)
        
        return {
            "taxonomy_name": taxonomy_name,
            "taxonomy_path": taxonomy_path,
            "has_changes": changed_files is not None,
            "changed_files": changed_files or [],
            "change_count": len(changed_files) if changed_files else 0
        }
    except Exception as e:
        logger.error(f"Error detecting changes for {taxonomy_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.post("/taxonomies/{taxonomy_name}/compare")
async def compare_versions(
    taxonomy_name: str,
    from_version: str = Query(..., description="Source version ID"),
    to_version: str = Query(..., description="Target version ID"),
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Compare two versions of a taxonomy."""
    try:
        comparison = controller.compare_taxonomy_versions(
            taxonomy_name, from_version, to_version
        )
        
        if not comparison:
            raise HTTPException(
                status_code=404,
                detail="One or both versions not found or do not belong to the specified taxonomy"
            )
        
        return {
            "taxonomy_name": taxonomy_name,
            "from_version": comparison.from_version,
            "to_version": comparison.to_version,
            "summary": comparison.summary,
            "changes": [
                {
                    "change_type": change.change_type.value,
                    "entity_type": change.entity_type,
                    "entity_id": change.entity_id,
                    "old_value": change.old_value,
                    "new_value": change.new_value,
                    "file_path": change.file_path
                }
                for change in comparison.changes
            ]
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error comparing versions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.post("/taxonomies/{taxonomy_name}/rollback")
async def rollback_taxonomy(
    taxonomy_name: str,
    background_tasks: BackgroundTasks,
    version_id: str = Query(..., description="Version ID to rollback to"),
    target_path: str = Query(..., description="Path where to restore taxonomy files"),
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Rollback taxonomy to a specific version."""
    try:
        def perform_rollback():
            try:
                success = controller.rollback_taxonomy(taxonomy_name, version_id, target_path)
                if success:
                    logger.info(f"Successfully rolled back {taxonomy_name} to version {version_id}")
                else:
                    logger.error(f"Failed to rollback {taxonomy_name} to version {version_id}")
            except Exception as e:
                logger.error(f"Background rollback failed: {e}")
        
        background_tasks.add_task(perform_rollback)
        
        return {
            "message": f"Rollback initiated for taxonomy '{taxonomy_name}' to version '{version_id}'",
            "taxonomy_name": taxonomy_name,
            "version_id": version_id,
            "target_path": target_path
        }
    except Exception as e:
        logger.error(f"Error initiating rollback: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.get("/taxonomies/{taxonomy_name}/status")
async def get_taxonomy_status(
    taxonomy_name: str,
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Get current status and version information for a taxonomy."""
    try:
        status = controller.get_taxonomy_status(taxonomy_name)
        return status
    except Exception as e:
        logger.error(f"Error getting taxonomy status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Notification management endpoints
@version_router.post("/notifications/subscribe")
async def subscribe_to_notifications(
    agent_id: str = Query(..., description="Unique agent identifier"),
    callback_url: Optional[str] = Query(None, description="Webhook URL for notifications"),
    taxonomies: Optional[List[str]] = Query(None, description="Taxonomies to monitor"),
    notification_types: Optional[List[str]] = Query(None, description="Types of notifications"),
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Subscribe an agent to taxonomy update notifications."""
    try:
        success = controller.subscribe_to_updates(
            agent_id, callback_url, taxonomies, notification_types
        )
        
        if success:
            return {
                "message": f"Agent '{agent_id}' successfully subscribed to notifications",
                "agent_id": agent_id,
                "callback_url": callback_url,
                "taxonomies": taxonomies or ["GAAP", "SRT"],
                "notification_types": notification_types or ["version_update", "file_change"]
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to subscribe agent")
    except Exception as e:
        logger.error(f"Error subscribing agent {agent_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.delete("/notifications/subscribe/{agent_id}")
async def unsubscribe_from_notifications(
    agent_id: str,
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Unsubscribe an agent from notifications."""
    try:
        success = controller.unsubscribe_from_updates(agent_id)
        
        if success:
            return {
                "message": f"Agent '{agent_id}' successfully unsubscribed from notifications",
                "agent_id": agent_id
            }
        else:
            raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")
    except Exception as e:
        logger.error(f"Error unsubscribing agent {agent_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.get("/notifications/{agent_id}")
async def get_agent_notifications(
    agent_id: str,
    limit: int = Query(50, ge=1, le=200),
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Get notifications for a specific agent."""
    try:
        notifications = controller.get_agent_notifications(agent_id, limit)
        
        return {
            "agent_id": agent_id,
            "notification_count": len(notifications),
            "notifications": notifications
        }
    except Exception as e:
        logger.error(f"Error getting notifications for agent {agent_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.post("/notifications/{agent_id}/{notification_id}/read")
async def mark_notification_read(
    agent_id: str,
    notification_id: str,
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Mark a notification as read by an agent."""
    try:
        success = controller.mark_notification_read(agent_id, notification_id)
        
        if success:
            return {
                "message": f"Notification '{notification_id}' marked as read for agent '{agent_id}'",
                "agent_id": agent_id,
                "notification_id": notification_id
            }
        else:
            raise HTTPException(
                status_code=404, 
                detail=f"Notification '{notification_id}' not found for agent '{agent_id}'"
            )
    except Exception as e:
        logger.error(f"Error marking notification as read: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Incremental update endpoints
@version_router.post("/taxonomies/{taxonomy_name}/incremental-update")
async def trigger_incremental_update(
    taxonomy_name: str,
    background_tasks: BackgroundTasks,
    taxonomy_path: str = Query(..., description="Path to taxonomy files"),
    changed_files: List[str] = Query(..., description="List of changed file paths"),
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Trigger an incremental update for specific changed files."""
    try:
        def process_incremental_update():
            try:
                processor = IncrementalUpdateProcessor(controller)
                version_id = processor.process_incremental_update(
                    taxonomy_path, taxonomy_name, changed_files
                )
                if version_id:
                    logger.info(f"Successfully processed incremental update for {taxonomy_name}, version: {version_id}")
                else:
                    logger.info(f"No changes processed for incremental update of {taxonomy_name}")
            except Exception as e:
                logger.error(f"Background incremental update failed for {taxonomy_name}: {e}")
        
        background_tasks.add_task(process_incremental_update)
        
        return {
            "message": f"Incremental update process initiated for taxonomy '{taxonomy_name}'",
            "taxonomy_name": taxonomy_name,
            "taxonomy_path": taxonomy_path,
            "changed_files": changed_files,
            "change_count": len(changed_files)
        }
    except Exception as e:
        logger.error(f"Error triggering incremental update for {taxonomy_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Version statistics endpoints
@version_router.get("/statistics")
async def get_version_statistics(
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Get overall version management statistics."""
    try:
        all_versions = controller.version_manager.list_versions()
        
        # Group by taxonomy
        taxonomy_stats = {}
        for version in all_versions:
            if version.taxonomy_name not in taxonomy_stats:
                taxonomy_stats[version.taxonomy_name] = {
                    "version_count": 0,
                    "latest_version": None,
                    "total_concepts": 0,
                    "total_relationships": 0
                }
            
            stats = taxonomy_stats[version.taxonomy_name]
            stats["version_count"] += 1
            
            if stats["latest_version"] is None or version.created_at > stats["latest_version"]["created_at"]:
                stats["latest_version"] = {
                    "version_id": version.version_id,
                    "created_at": version.created_at.isoformat(),
                    "concept_count": version.concept_count,
                    "relationship_count": version.relationship_count
                }
            
            stats["total_concepts"] = max(stats["total_concepts"], version.concept_count)
            stats["total_relationships"] = max(stats["total_relationships"], version.relationship_count)
        
        return {
            "total_versions": len(all_versions),
            "taxonomies": list(taxonomy_stats.keys()),
            "taxonomy_statistics": taxonomy_stats
        }
    except Exception as e:
        logger.error(f"Error getting version statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@version_router.get("/taxonomies/{taxonomy_name}/changes-summary")
async def get_changes_summary(
    taxonomy_name: str,
    limit: int = Query(10, ge=1, le=50),
    controller: TaxonomyVersionController = Depends(get_version_controller)
):
    """Get summary of recent changes for a taxonomy."""
    try:
        summary = controller.version_manager.get_version_changes_summary(taxonomy_name, limit)
        
        return {
            "taxonomy_name": taxonomy_name,
            "summary_count": len(summary),
            "changes_summary": summary
        }
    except Exception as e:
        logger.error(f"Error getting changes summary for {taxonomy_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))