"""API routes for data export and integration functionality."""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks, Query
from fastapi.responses import FileResponse
import asyncio
from datetime import datetime, timedelta

from .models import (
    ExportRequest, ExportTaskResponse, ExportResultResponse,
    IntegrityValidationResponse, BulkExportRequest, BulkExportResponse,
    DataTransformRequest, DataTransformResponse, ExportFormatEnum
)
from ..core.export_manager import ExportManager, ExportStatus
from ..storage.knowledge_graph_db import KnowledgeGraphDB
from ..core.exceptions import ExportError
from ..core.logging_config import get_logger

logger = get_logger('export_api')

# Global instances (will be injected by dependency injection)
export_manager: Optional[ExportManager] = None


def get_export_manager() -> ExportManager:
    """Dependency to get export manager instance."""
    if export_manager is None:
        raise HTTPException(status_code=503, detail="Export manager not initialized")
    return export_manager


# Create router
export_router = APIRouter(prefix="/export", tags=["export"])


@export_router.post("/", response_model=ExportTaskResponse)
async def create_export_task(
    request: ExportRequest,
    manager: ExportManager = Depends(get_export_manager)
):
    """Create a new export task."""
    try:
        # Convert Pydantic model to dataclass
        from ..core.export_manager import ExportRequest as ExportRequestDC, ExportFormat
        
        export_request = ExportRequestDC(
            format=ExportFormat(request.format.value),
            include_concepts=request.include_concepts,
            include_relationships=request.include_relationships,
            include_calculations=request.include_calculations,
            include_hierarchies=request.include_hierarchies,
            concept_filters=request.concept_filters,
            relationship_filters=request.relationship_filters,
            taxonomy_sources=request.taxonomy_sources,
            compress=request.compress,
            chunk_size=request.chunk_size,
            include_metadata=request.include_metadata
        )
        
        task_id = await manager.create_export_task(export_request)
        task = await manager.get_task_status(task_id)
        
        if not task:
            raise HTTPException(status_code=500, detail="Failed to create export task")
        
        return ExportTaskResponse(
            task_id=task.task_id,
            status=task.status.value,
            created_at=task.created_at,
            started_at=task.started_at,
            completed_at=task.completed_at,
            progress=task.progress,
            total_items=task.total_items,
            processed_items=task.processed_items,
            error_message=task.error_message,
            file_path=task.file_path,
            file_size=task.file_size,
            checksum=task.checksum
        )
    except Exception as e:
        logger.error(f"Error creating export task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@export_router.get("/tasks/{task_id}", response_model=ExportTaskResponse)
async def get_export_task_status(
    task_id: str,
    manager: ExportManager = Depends(get_export_manager)
):
    """Get the status of an export task."""
    try:
        task = await manager.get_task_status(task_id)
        
        if not task:
            raise HTTPException(status_code=404, detail=f"Export task '{task_id}' not found")
        
        return ExportTaskResponse(
            task_id=task.task_id,
            status=task.status.value,
            created_at=task.created_at,
            started_at=task.started_at,
            completed_at=task.completed_at,
            progress=task.progress,
            total_items=task.total_items,
            processed_items=task.processed_items,
            error_message=task.error_message,
            file_path=task.file_path,
            file_size=task.file_size,
            checksum=task.checksum
        )
    except Exception as e:
        logger.error(f"Error getting export task status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@export_router.delete("/tasks/{task_id}")
async def cancel_export_task(
    task_id: str,
    manager: ExportManager = Depends(get_export_manager)
):
    """Cancel an export task."""
    try:
        success = await manager.cancel_task(task_id)
        
        if not success:
            raise HTTPException(
                status_code=400, 
                detail=f"Cannot cancel task '{task_id}' - task not found or not cancellable"
            )
        
        return {"message": f"Export task '{task_id}' cancelled successfully"}
    except Exception as e:
        logger.error(f"Error cancelling export task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@export_router.get("/tasks/{task_id}/download")
async def download_export_file(
    task_id: str,
    manager: ExportManager = Depends(get_export_manager)
):
    """Download the exported file."""
    try:
        task = await manager.get_task_status(task_id)
        
        if not task:
            raise HTTPException(status_code=404, detail=f"Export task '{task_id}' not found")
        
        if task.status != ExportStatus.COMPLETED:
            raise HTTPException(
                status_code=400, 
                detail=f"Export task is not completed. Current status: {task.status.value}"
            )
        
        if not task.file_path:
            raise HTTPException(status_code=404, detail="Export file not found")
        
        # Extract filename from path
        from pathlib import Path
        filename = Path(task.file_path).name
        
        return FileResponse(
            path=task.file_path,
            filename=filename,
            media_type='application/octet-stream'
        )
    except Exception as e:
        logger.error(f"Error downloading export file: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@export_router.get("/tasks/{task_id}/validate", response_model=IntegrityValidationResponse)
async def validate_export_integrity(
    task_id: str,
    manager: ExportManager = Depends(get_export_manager)
):
    """Validate the integrity of an exported file."""
    try:
        validation_result = await manager.validate_export_integrity(task_id)
        
        return IntegrityValidationResponse(**validation_result)
    except Exception as e:
        logger.error(f"Error validating export integrity: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@export_router.post("/bulk", response_model=BulkExportResponse)
async def create_bulk_export(
    request: BulkExportRequest,
    manager: ExportManager = Depends(get_export_manager)
):
    """Create multiple export tasks."""
    try:
        from ..core.export_manager import ExportRequest as ExportRequestDC, ExportFormat
        
        task_ids = []
        
        # Create tasks sequentially or in parallel based on request
        if request.parallel_execution:
            # Create all tasks concurrently
            tasks = []
            for export_req in request.exports:
                export_request = ExportRequestDC(
                    format=ExportFormat(export_req.format.value),
                    include_concepts=export_req.include_concepts,
                    include_relationships=export_req.include_relationships,
                    include_calculations=export_req.include_calculations,
                    include_hierarchies=export_req.include_hierarchies,
                    concept_filters=export_req.concept_filters,
                    relationship_filters=export_req.relationship_filters,
                    taxonomy_sources=export_req.taxonomy_sources,
                    compress=export_req.compress,
                    chunk_size=export_req.chunk_size,
                    include_metadata=export_req.include_metadata
                )
                tasks.append(manager.create_export_task(export_request))
            
            # Wait for all task creation to complete
            task_ids = await asyncio.gather(*tasks)
        else:
            # Create tasks sequentially
            for export_req in request.exports:
                export_request = ExportRequestDC(
                    format=ExportFormat(export_req.format.value),
                    include_concepts=export_req.include_concepts,
                    include_relationships=export_req.include_relationships,
                    include_calculations=export_req.include_calculations,
                    include_hierarchies=export_req.include_hierarchies,
                    concept_filters=export_req.concept_filters,
                    relationship_filters=export_req.relationship_filters,
                    taxonomy_sources=export_req.taxonomy_sources,
                    compress=export_req.compress,
                    chunk_size=export_req.chunk_size,
                    include_metadata=export_req.include_metadata
                )
                task_id = await manager.create_export_task(export_request)
                task_ids.append(task_id)
        
        # Estimate completion time (rough estimate based on typical processing time)
        estimated_completion = datetime.utcnow() + timedelta(minutes=len(task_ids) * 2)
        
        return BulkExportResponse(
            task_ids=task_ids,
            total_tasks=len(task_ids),
            estimated_completion_time=estimated_completion
        )
    except Exception as e:
        logger.error(f"Error creating bulk export: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@export_router.get("/tasks", response_model=List[ExportTaskResponse])
async def list_export_tasks(
    status: Optional[str] = Query(None, description="Filter by task status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    manager: ExportManager = Depends(get_export_manager)
):
    """List export tasks with optional filtering."""
    try:
        # Get all tasks from manager
        all_tasks = list(manager.tasks.values())
        
        # Filter by status if provided
        if status:
            try:
                status_enum = ExportStatus(status)
                all_tasks = [task for task in all_tasks if task.status == status_enum]
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid status: {status}")
        
        # Sort by creation time (newest first)
        all_tasks.sort(key=lambda x: x.created_at, reverse=True)
        
        # Apply pagination
        paginated_tasks = all_tasks[offset:offset + limit]
        
        return [
            ExportTaskResponse(
                task_id=task.task_id,
                status=task.status.value,
                created_at=task.created_at,
                started_at=task.started_at,
                completed_at=task.completed_at,
                progress=task.progress,
                total_items=task.total_items,
                processed_items=task.processed_items,
                error_message=task.error_message,
                file_path=task.file_path,
                file_size=task.file_size,
                checksum=task.checksum
            )
            for task in paginated_tasks
        ]
    except Exception as e:
        logger.error(f"Error listing export tasks: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@export_router.post("/transform", response_model=DataTransformResponse)
async def transform_data_format(
    request: DataTransformRequest,
    background_tasks: BackgroundTasks,
    manager: ExportManager = Depends(get_export_manager)
):
    """Transform data from one format to another."""
    try:
        # This would be implemented as a separate transformation service
        # For now, return a placeholder response
        
        def perform_transformation():
            # Placeholder for actual transformation logic
            logger.info(f"Transforming {request.source_file_path} from {request.source_format} to {request.target_format}")
        
        background_tasks.add_task(perform_transformation)
        
        return DataTransformResponse(
            success=True,
            source_file=request.source_file_path,
            target_file=request.source_file_path.replace(
                f".{request.source_format.value}", 
                f".{request.target_format.value}"
            ),
            transformation_time_ms=0  # Will be updated when transformation completes
        )
    except Exception as e:
        logger.error(f"Error transforming data format: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@export_router.delete("/cleanup")
async def cleanup_old_exports(
    max_age_days: int = Query(7, ge=1, le=30, description="Maximum age in days for files to keep"),
    manager: ExportManager = Depends(get_export_manager)
):
    """Clean up old export files and task records."""
    try:
        cleaned_count = manager.cleanup_old_exports(max_age_days)
        
        return {
            "message": f"Cleaned up {cleaned_count} old export files",
            "max_age_days": max_age_days
        }
    except Exception as e:
        logger.error(f"Error cleaning up old exports: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@export_router.get("/formats", response_model=List[str])
async def get_supported_formats():
    """Get list of supported export formats."""
    return [format.value for format in ExportFormatEnum]


@export_router.get("/statistics")
async def get_export_statistics(
    manager: ExportManager = Depends(get_export_manager)
):
    """Get export system statistics."""
    try:
        all_tasks = list(manager.tasks.values())
        
        # Calculate statistics
        total_tasks = len(all_tasks)
        completed_tasks = len([t for t in all_tasks if t.status == ExportStatus.COMPLETED])
        failed_tasks = len([t for t in all_tasks if t.status == ExportStatus.FAILED])
        running_tasks = len([t for t in all_tasks if t.status == ExportStatus.RUNNING])
        pending_tasks = len([t for t in all_tasks if t.status == ExportStatus.PENDING])
        
        # Calculate total exported data size
        total_size = sum(t.file_size or 0 for t in all_tasks if t.file_size)
        
        # Calculate average processing time for completed tasks
        completed_with_times = [
            t for t in all_tasks 
            if t.status == ExportStatus.COMPLETED and t.started_at and t.completed_at
        ]
        
        avg_processing_time = 0
        if completed_with_times:
            total_time = sum(
                (t.completed_at - t.started_at).total_seconds() 
                for t in completed_with_times
            )
            avg_processing_time = total_time / len(completed_with_times)
        
        return {
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "failed_tasks": failed_tasks,
            "running_tasks": running_tasks,
            "pending_tasks": pending_tasks,
            "success_rate": (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0,
            "total_exported_size_bytes": total_size,
            "average_processing_time_seconds": avg_processing_time,
            "active_tasks": running_tasks + pending_tasks
        }
    except Exception as e:
        logger.error(f"Error getting export statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))